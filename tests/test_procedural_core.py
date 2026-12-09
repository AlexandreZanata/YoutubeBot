import json
import math
import unittest
from dataclasses import asdict

from procedural_animation import assets, styles
from procedural_animation.animations import easing, locomotion
from procedural_animation.assets import registry
from procedural_animation.characters import expressions
from procedural_animation.characters.poses import SIT_CHAIR, SIT_GROUND, STAND
from procedural_animation.characters.skeleton import Proportions, solve
from procedural_animation.core import camera as cam
from procedural_animation.core import transforms as T
from procedural_animation.core.keyframes import Channel, Key, Segment, Track
from procedural_animation.core.layout import classify_aspect, make_layout
from procedural_animation.core.scene import SceneRuntime
from procedural_animation.core.scene_graph import GraphBuilder
from procedural_animation.core.timeline import CompiledCamera, CompiledTimeline
from procedural_animation.director.compiler import compile_storyboard

from tests.procedural_support import board

STYLE = styles.load("minimalist_ink")
PROPS = Proportions()


class Easing(unittest.TestCase):
    def test_endpoints_and_monotonicity(self):
        for name in ("linear", "ease_in", "ease_out", "ease_in_out", "trapezoid"):
            self.assertAlmostEqual(easing.apply(name, 0.0), 0.0)
            self.assertAlmostEqual(easing.apply(name, 1.0), 1.0)
            values = [easing.apply(name, i / 50) for i in range(51)]
            self.assertEqual(values, sorted(values), name)

    def test_out_of_range_progress_is_clamped_and_unknown_names_fail(self):
        self.assertEqual(easing.apply("ease_in", -3), 0.0)
        self.assertEqual(easing.apply("ease_out", 9), 1.0)
        with self.assertRaises(KeyError):
            easing.apply("wobble", 0.5)

    def test_ease_in_starts_slow_and_ease_out_starts_fast(self):
        self.assertLess(easing.apply("ease_in", 0.25), 0.25)
        self.assertGreater(easing.apply("ease_out", 0.25), 0.25)


class Keyframes(unittest.TestCase):
    def test_track_interpolates_numbers_and_vectors(self):
        track = Track([Key(0, 0.0), Key(2, 10.0)])
        self.assertAlmostEqual(track.sample(1.0), 5.0)
        self.assertEqual(track.sample(-5), 0.0)
        self.assertEqual(track.sample(9), 10.0)
        vec = Track([Key(0, (0.0, 0.0), "ease_in_out"), Key(1, (2.0, 4.0))])
        self.assertEqual(vec.sample(0.5), (1.0, 2.0))

    def test_channel_is_random_access(self):
        channel = Channel([Segment(1, 2, 0.0, 1.0), Segment(3, 4, 1.0, 5.0)])
        self.assertEqual(channel.sample(0.5, 0.0), 0.0)
        self.assertAlmostEqual(channel.sample(1.5, 0.0), 0.5)
        self.assertEqual(channel.sample(2.5, 0.0), 1.0)   # holds the last value
        self.assertAlmostEqual(channel.sample(3.5, 0.0), 3.0)
        self.assertEqual(channel.sample(99, 0.0), 5.0)


class Transforms(unittest.TestCase):
    def test_compose_order_and_rotation(self):
        m = T.chain(T.translate(10, 0), T.rotate(90), T.scale(2))
        x, y = T.apply(m, 1, 0)
        self.assertAlmostEqual(x, 10.0)
        self.assertAlmostEqual(y, 2.0)

    def test_identity(self):
        self.assertEqual(T.apply(T.IDENTITY, 3, 4), (3, 4))


class Layout(unittest.TestCase):
    def test_aspect_classification_and_independent_composition(self):
        self.assertEqual(classify_aspect(1920, 1080), "landscape")
        self.assertEqual(classify_aspect(1080, 1920), "portrait")
        self.assertEqual(classify_aspect(1080, 1080), "square")
        wide, tall = make_layout(1920, 1080, STYLE), make_layout(1080, 1920, STYLE)
        for layout in (wide, tall):
            sx, sy = layout.stage_to_px(0.5, 0.78)
            self.assertTrue(0 < sx < layout.width and 0 < sy < layout.height)
            back = layout.px_to_stage(sx, sy)
            self.assertAlmostEqual(back[0], 0.5)
            self.assertAlmostEqual(back[1], 0.78)
        # a portrait frame is not a crop of the landscape one: the character is sized for its own area
        self.assertNotAlmostEqual(wide.unit / wide.height, tall.unit / tall.height, places=2)

    def test_subtitle_area_never_overlaps_the_action_area(self):
        for size in ((1920, 1080), (1080, 1920), (1080, 1080)):
            layout = make_layout(*size, STYLE)
            self.assertGreaterEqual(layout.subtitle_area[1], layout.area[3] - 1e-9)

    def test_even_dimensions_are_required(self):
        with self.assertRaises(ValueError):
            make_layout(1081, 1920, STYLE)


class CameraTests(unittest.TestCase):
    LAYOUT = make_layout(1080, 1920, STYLE)

    def test_static_zoom_pan_and_follow(self):
        neutral = cam.camera_at([], 1.0, self.LAYOUT, lambda *_: None)
        self.assertEqual(neutral, cam.CameraState())
        zoom = [CompiledCamera("zoom_in", 0, 4, "linear", {"amount": 0.5})]
        self.assertAlmostEqual(cam.camera_at(zoom, 2, self.LAYOUT, lambda *_: None).zoom, 1.25)
        self.assertAlmostEqual(cam.camera_at(zoom, 99, self.LAYOUT, lambda *_: None).zoom, 1.5)
        pan = [CompiledCamera("pan_right", 0, 2, "linear", {"amount": 0.2})]
        self.assertAlmostEqual(cam.camera_at(pan, 2, self.LAYOUT, lambda *_: None).pan_x, 0.2)
        follow = [CompiledCamera("follow", 0, 5, "linear", {"target": "x", "strength": 1.0})]
        state = cam.camera_at(follow, 3, self.LAYOUT, lambda eid, t: (1.5, 0.78))
        self.assertGreater(state.pan_x, 0.8)

    def test_continue_camera_starts_exactly_at_previous_final_state(self):
        previous = [CompiledCamera("pan_right", 0, 2, "linear", {"amount": 0.2}),
                    CompiledCamera("zoom_in", 0, 2, "linear", {"amount": 0.2})]
        final = cam.camera_at(previous, 2, self.LAYOUT, lambda *_: None)
        current = [CompiledCamera("follow", 2, 4, "linear", {"target": "x", "strength": 0.9})]
        started = cam.camera_at(current, 2, self.LAYOUT, lambda *_: (0.3, 0.78), start=final)
        self.assertEqual(started, final)
        later = cam.camera_at(current, 2.2, self.LAYOUT, lambda *_: (0.3, 0.78), start=final)
        self.assertLess(abs(later.pan_x - final.pan_x), 0.05)

    def test_frame_camera_centers_multiple_targets(self):
        move = CompiledCamera("frame", 0, 2, "linear", {"targets": ["a", "b"], "amount": 0.12})
        state = cam.camera_at([move], 2, self.LAYOUT, lambda name, _: (0.2, 0.76) if name == "a" else (0.8, 0.76))
        self.assertGreaterEqual(state.zoom, cam.ZOOM_RANGE[0])
        self.assertAlmostEqual(state.pan_x, 0.0, places=5)

    def test_camera_matrix_is_identity_when_neutral(self):
        m = cam.camera_matrix(cam.CameraState(), self.LAYOUT)
        x, y = T.apply(m, 100, 200)
        self.assertAlmostEqual(x, 100)
        self.assertAlmostEqual(y, 200)

    def test_far_layers_move_less(self):
        state = cam.CameraState(0.5, 0.0, 1.5)
        near = T.apply(cam.camera_matrix(state, self.LAYOUT, 1.0), 0, 0)
        far = T.apply(cam.camera_matrix(state, self.LAYOUT, 0.3), 0, 0)
        self.assertLess(abs(far[0] - 0), abs(near[0] - 0))


class Skeleton(unittest.TestCase):
    def test_standing_height_is_one_body_unit(self):
        fig = solve(STAND, PROPS)
        top = fig.points["head"][1] + PROPS.head_r
        self.assertAlmostEqual(top, 1.0, places=2)
        self.assertAlmostEqual(PROPS.standing_height, 1.0, places=3)

    def test_feet_rest_on_the_floor_in_every_pose(self):
        for pose in (STAND, SIT_CHAIR, SIT_GROUND, locomotion.gait_pose("walk", 0.3), locomotion.gait_pose("run", 0.7)):
            fig = solve(pose, PROPS)
            lowest = min(fig.points[k][1] for k in ("ankle_n", "ankle_f", "toe_n", "toe_f"))
            self.assertAlmostEqual(lowest, PROPS.ankle_h + pose.root_dy, places=6)

    def test_seated_hips_land_on_a_chair_seat(self):
        self.assertAlmostEqual(solve(SIT_CHAIR, PROPS).hip_y, assets.objects.SEAT_HEIGHT, places=3)
        self.assertEqual(assets.OBJECTS["chair"].anchors["seat"][1], assets.OBJECTS["bench"].anchors["seat"][1])

    def test_bone_lengths_never_change(self):
        def lengths(pose):
            p = solve(pose, PROPS).points
            return [round(math.dist(p[a], p[b]), 5) for a, b in
                    (("hip", "knee_n"), ("knee_n", "ankle_n"), ("shoulder", "elbow_n"), ("elbow_n", "hand_n"), ("hip", "chest"))]
        reference = lengths(STAND)
        for pose in (SIT_CHAIR, locomotion.gait_pose("walk", 0.4), locomotion.gait_pose("run", 0.9), STAND.plus(lean=25, neck=10)):
            self.assertEqual(lengths(pose), reference)

    def test_walk_feet_do_not_slide_while_planted(self):
        for name in ("walk", "run", "step"):
            stride = locomotion.stride_length(name, PROPS)
            slides, previous = [], {}
            steps = 600
            for i in range(steps * 2):
                phase = i / steps
                fig = solve(locomotion.gait_pose(name, phase, PROPS), PROPS)
                for side in ("n", "f"):
                    ankle = fig.points[f"ankle_{side}"]
                    world = stride * phase + ankle[0]
                    planted = ankle[1] < PROPS.ankle_h + 0.002
                    if planted and previous.get(side) is not None:
                        slides.append(abs(world - previous[side]))
                    previous[side] = world if planted else None
            slides.sort()
            self.assertLess(slides[len(slides) // 2], 0.0005, name)           # median: planted foot is stationary
            self.assertLess(slides[int(len(slides) * 0.9)], 0.004, name)

    def test_gait_is_defined_for_any_phase(self):
        a, b = locomotion.gait_pose("walk", 0.25), locomotion.gait_pose("walk", 3.25)
        self.assertEqual(asdict(a), asdict(b))

    def test_expressions_blend_smoothly(self):
        mid = expressions.blend("neutral", "sad", 0.5)
        self.assertAlmostEqual(mid.mouth_curve, expressions.EXPRESSIONS["sad"].mouth_curve / 2)
        for name in ("neutral", "happy", "sad", "worried", "surprised"):
            self.assertIn(name, expressions.EXPRESSIONS)


class Assets(unittest.TestCase):
    def test_every_asset_builds_in_both_vocabularies(self):
        for name in registry.OBJECTS:
            display = registry.build_object(name, None, "x", "seed")
            self.assertTrue(display.items, name)
            self.assertEqual(display.space, "body")
        for name in registry.ENVIRONMENTS:
            layers = registry.build_environment(name, None, width=1080, height=1920, unit=500, stroke_scale=1.0,
                                                area=(0.05, 0.06, 0.95, 0.64), seed=3)
            self.assertTrue(layers, name)
            self.assertTrue(all(0.0 < layer.parallax <= 1.0 for layer in layers))

    def test_assets_are_deterministic_and_seeded(self):
        a = registry.build_object("stone", None, None, "s1").fingerprint()
        self.assertEqual(a, registry.build_object("stone", None, None, "s1").fingerprint())
        self.assertNotEqual(a, registry.build_object("stone", None, None, "s2").fingerprint())

    def test_params_are_validated(self):
        with self.assertRaises(ValueError):
            registry.build_object("door", {"open": 3}, None, "x")
        with self.assertRaises(ValueError):
            registry.build_object("door", {"script": "alert(1)"}, None, "x")

    def test_register_a_new_asset_without_touching_the_engine(self):
        @registry.register_object("test_flag", height=0.5, description="test")
        def flag(ctx):
            return registry.Sketch(bounds=(-0.1, 0, 0.1, 0.5)).line(0, 0, 0, 0.5)
        try:
            self.assertEqual(len(registry.build_object("test_flag", None, None, "k").items), 1)
        finally:
            registry.OBJECTS.pop("test_flag")

    def test_display_lists_hold_only_paths_and_text(self):
        for name in registry.OBJECTS:
            for item in registry.build_object(name, None, "a", "s").items:
                self.assertIn(type(item).__name__, ("Shape", "Text"))
                if type(item).__name__ == "Shape":
                    self.assertTrue(all(c[0] in "MLQCZ" for c in item.cmds))


class CompileAndEvaluate(unittest.TestCase):
    def compiled(self, **kw):
        return compile_storyboard(board(**kw))

    def test_compile_is_deterministic_and_round_trips(self):
        a, b = self.compiled(), self.compiled()
        self.assertEqual(a.fingerprint(), b.fingerprint())
        again = CompiledTimeline.from_json(a.to_json())
        self.assertEqual(again.fingerprint(), a.fingerprint())

    def test_changing_the_seed_changes_the_fingerprint(self):
        self.assertNotEqual(self.compiled().fingerprint(), self.compiled(seed=6).fingerprint())

    def test_scene_fingerprints_isolate_changes(self):
        base = self.compiled()
        data = board()
        data["scenes"][1]["camera"] = [{"type": "pan_right", "amount": 0.3}]
        changed = compile_storyboard(data)
        self.assertEqual(base.scenes[0].fingerprint, changed.scenes[0].fingerprint)
        self.assertNotEqual(base.scenes[1].fingerprint, changed.scenes[1].fingerprint)

    def test_continuity_between_scenes(self):
        tl = self.compiled()
        init = {e.id: e.init for e in tl.scenes[1].entities}
        self.assertEqual(init["p"]["position"], [0.55, 0.78])
        self.assertEqual(init["p"]["emotion"], "sad")
        self.assertEqual(init["s1"]["attached"], {"to": "p", "point": "back"})

    def test_audio_length_fits_the_last_scene(self):
        tl = compile_storyboard(board(), audio_duration=12.8)
        self.assertAlmostEqual(tl.duration, 12.8)
        self.assertAlmostEqual(tl.scenes[-1].t1, 12.8)

    def test_segment_references_become_real_seconds(self):
        data = {"characters": {"h": {}}, "narration": {"segments": [
            {"id": "s1", "start": 0.0, "end": 2.5, "text": "a"}, {"id": "s2", "start": 3.0, "end": 7.25, "text": "b"}]},
            "scenes": [{"id": "x", "narration": {"segments": ["s1"]}, "entities": [{"id": "p", "character": "h", "position": [0.3, 0.7]}]},
                       {"id": "y", "narration": {"segments": ["s2"]}, "entities": [{"id": "p", "character": "h", "from_previous": True}],
                        "actions": [{"target": "p", "type": "wave", "start": {"segment": "s2", "offset": 1.0}, "duration": 1}]}]}
        tl = compile_storyboard(data)
        self.assertEqual((tl.scenes[0].t0, tl.scenes[0].t1, tl.scenes[1].t0, tl.scenes[1].t1), (0.0, 3.0, 3.0, 7.25))
        self.assertAlmostEqual(tl.scenes[1].actions[0].t0, 4.0)

    def test_state_at_a_time_never_depends_on_earlier_evaluations(self):
        tl = self.compiled()
        layout = make_layout(1080, 1920, STYLE)
        fresh = SceneRuntime(tl.scenes[0], tl.characters)
        warm = SceneRuntime(tl.scenes[0], tl.characters)
        for t in (0.5, 4.9, 1.2, 3.3):
            warm.evaluate(t, layout)
        for t in (0.0, 1.7, 2.9, 4.4, 5.9):
            a, b = fresh.evaluate(t, layout), warm.evaluate(t, layout)
            for key in a:
                self.assertEqual(a[key].pos, b[key].pos)
                self.assertEqual(asdict(a[key].stick) if a[key].stick else None, asdict(b[key].stick) if b[key].stick else None)

    def test_walk_moves_the_character_to_the_target(self):
        tl = self.compiled()
        layout = make_layout(1080, 1920, STYLE)
        rt = SceneRuntime(tl.scenes[0], tl.characters)
        self.assertEqual(rt.evaluate(0.0, layout)["p"].pos, (0.2, 0.78))
        mid = rt.evaluate(1.25, layout)["p"]
        self.assertTrue(0.2 < mid.pos[0] < 0.55)
        self.assertGreater(mid.stick.gait_amount, 0.5)
        end = rt.evaluate(3.0, layout)["p"]
        self.assertEqual(end.pos, (0.55, 0.78))
        self.assertEqual(end.stick.gait_amount, 0.0)

    def test_received_stone_adds_load_and_attaches(self):
        tl = self.compiled()
        layout = make_layout(1080, 1920, STYLE)
        rt = SceneRuntime(tl.scenes[0], tl.characters)
        before = rt.evaluate(2.0, layout)
        after = rt.evaluate(5.0, layout)
        self.assertEqual(before["p"].stick.load, 0.0)
        self.assertGreater(after["p"].stick.load, 0.9)
        self.assertEqual(before["s1"].attach, None)
        self.assertEqual(after["s1"].attach.mode, "anchored")
        flying = rt.evaluate(3.1, layout)["s1"].attach
        self.assertEqual(flying.mode, "flying")

    def test_object_params_are_quantized_and_continue_across_scenes(self):
        data = {"characters": {}, "scenes": [
            {"id": "a", "start": 0, "end": 3, "environment": "minimal",
             "entities": [{"id": "door", "asset": "door", "position": [0.7, 0.76], "params": {"open": 0.8}},
                          {"id": "lamp", "asset": "lamp", "position": [0.2, 0.76], "params": {"lit": True}}],
             "actions": [{"target": "door", "type": "param", "name": "open", "value": 0.0, "start": 0.2, "duration": 2.0},
                         {"target": "lamp", "type": "param", "name": "lit", "value": 0.0, "start": 0.2, "duration": 2.0}]},
            {"id": "b", "start": 3, "end": 5, "environment": "minimal",
             "entities": [{"id": "door", "asset": "door", "from_previous": True},
                          {"id": "lamp", "asset": "lamp", "from_previous": True}]}]}
        tl = compile_storyboard(data, audio_duration=5)
        layout = make_layout(360, 640, STYLE)
        rt = SceneRuntime(tl.scenes[0], tl.characters)
        values = [rt.evaluate(t, layout)["door"].params["open"] for t in (0.3, 0.5, 0.7, 0.9, 1.1, 2.2)]
        self.assertLessEqual(len(set(values)), 48)
        self.assertEqual(values[0], 0.8)
        self.assertEqual(values[-1], 0.0)
        continued = SceneRuntime(tl.scenes[1], tl.characters).evaluate(3.0, layout)
        self.assertEqual(continued["door"].params["open"], 0.0)
        self.assertEqual(continued["lamp"].params["lit"], 0.0)

    def test_step_and_hesitate_are_short_locomotion_without_final_drift(self):
        data = {"characters": {"h": {}}, "scenes": [{"id": "a", "start": 0, "end": 5, "environment": "minimal",
            "entities": [{"id": "h", "character": "h", "position": [0.3, 0.76]}],
            "actions": [{"target": "h", "type": "hesitate", "start": 0.2, "duration": 1.2},
                        {"target": "h", "type": "step", "to": [0.42, 0.76], "start": 1.8, "duration": 0.9}]}]}
        tl = compile_storyboard(data, audio_duration=5)
        rt = SceneRuntime(tl.scenes[0], tl.characters)
        layout = make_layout(360, 640, STYLE)
        middle = rt.evaluate(0.8, layout)["h"]
        self.assertGreater(middle.pos[0], 0.3)
        self.assertGreater(middle.stick.look_down, 0.0)
        self.assertEqual(rt.evaluate(1.4, layout)["h"].pos, (0.3, 0.76))
        self.assertEqual(rt.evaluate(2.7, layout)["h"].pos, (0.42, 0.76))

    def test_engineer_outfit_and_acting_gestures_are_evaluated(self):
        data = {"characters": {"h": {"type": "stickman", "outfit": "engineer"}},
                "scenes": [{"id": "a", "start": 0, "end": 6, "environment": "minimal",
                            "entities": [{"id": "h", "character": "h", "position": [0.2, 0.76]}],
                            "actions": [{"target": "h", "type": "inspect", "at": [0.7, 0.76], "start": 0.0, "duration": 2.0},
                                        {"target": "h", "type": "operate", "start": 2.1, "duration": 2.0},
                                        {"target": "h", "type": "present", "at": [0.8, 0.76], "start": 4.2, "duration": 1.6}]}]}
        timeline = compile_storyboard(data, audio_duration=6)
        self.assertEqual(timeline.characters["h"]["outfit"], "engineer")
        runtime = SceneRuntime(timeline.scenes[0], timeline.characters)
        layout = make_layout(360, 640, STYLE)
        self.assertGreater(runtime.evaluate(1.0, layout)["h"].stick.inspect, 0.0)
        self.assertGreater(runtime.evaluate(3.0, layout)["h"].stick.operate, 0.0)
        self.assertGreater(runtime.evaluate(5.0, layout)["h"].stick.present, 0.0)
        engineer_nodes = GraphBuilder(runtime, layout, STYLE).build(1.0)
        plain_data = json.loads(json.dumps(data))
        plain_data["characters"]["h"]["outfit"] = "none"
        plain_timeline = compile_storyboard(plain_data, audio_duration=6)
        plain_runtime = SceneRuntime(plain_timeline.scenes[0], plain_timeline.characters)
        plain_nodes = GraphBuilder(plain_runtime, layout, STYLE).build(1.0)
        self.assertGreater(len(engineer_nodes[0].display.items), len(plain_nodes[0].display.items))

    def test_character_identity_is_constant_across_scenes(self):
        tl = self.compiled()
        layout = make_layout(1080, 1920, STYLE)
        sizes = set()
        for scene in tl.scenes:
            rt = SceneRuntime(scene, tl.characters)
            gb = GraphBuilder(rt, layout, STYLE)
            for t in (scene.t0 + 0.1, scene.t0 + 2.5):
                state = rt.evaluate(t, layout)["p"]
                fig, props = gb.figure(state)
                sizes.add((round(props.thigh, 6), round(props.shin, 6), round(props.head_r, 6), state.body_scale))
        self.assertEqual(len(sizes), 1)

    def test_scene_graph_orders_by_depth_and_attaches_back_items_behind(self):
        tl = self.compiled()
        layout = make_layout(1080, 1920, STYLE)
        rt = SceneRuntime(tl.scenes[0], tl.characters)
        nodes = GraphBuilder(rt, layout, STYLE).build(5.0)
        hero = next(n for n in nodes if n.entity_id == "p")
        self.assertEqual([n.entity_id for n in hero.behind], ["s1"])
        self.assertEqual(hero.front, [])
        keys = [n.sort_key for n in nodes]
        self.assertEqual(keys, sorted(keys))


if __name__ == "__main__":
    unittest.main()
