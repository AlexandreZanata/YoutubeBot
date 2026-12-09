import json
import unittest

from procedural_animation.contracts import animation, load_storyboard, validate_storyboard
from procedural_animation.contracts.storyboard import json_schema
from procedural_animation.contracts.validation import StoryboardError, plan_scene_times
from procedural_animation.director import prompts
from procedural_animation.styles import load as load_style

from tests.procedural_support import board, demo_segments


def errors(data, **kw):
    _, report = validate_storyboard(data, **kw)
    return {(i.code, i.path) for i in report.errors}, report


class ValidStoryboards(unittest.TestCase):
    def test_reference_board_is_valid(self):
        loaded, report = validate_storyboard(board())
        self.assertIsNotNone(loaded, report.format())

    def test_prompt_example_is_always_valid(self):
        loaded, report = validate_storyboard(prompts.EXAMPLE)
        self.assertIsNotNone(loaded, report.format())

    def test_example_in_the_issue_shape_is_accepted(self):
        data = {"schema_version": "1.0", "title": "The Weight of Expectations", "seed": 42, "style": "minimalist_ink",
                "duration": 12, "characters": {"protagonist": {"type": "stickman", "appearance": {"body_scale": 1.0, "stroke_width": 4}}},
                "scenes": [{"id": "scene_001", "start": 0, "end": 12, "environment": "empty_landscape",
                            "entities": [{"id": "actor_001", "character": "protagonist", "position": [0.25, 0.7], "emotion": "sad"}],
                            "actions": [{"target": "actor_001", "type": "walk", "start": 0, "duration": 6, "to": [0.65, 0.7]},
                                        {"target": "actor_001", "type": "look_down", "start": 6, "duration": 2},
                                        {"target": "actor_001", "type": "sit", "start": 8, "duration": 4}],
                            "camera": {"type": "slow_zoom_in", "start": 0, "duration": 12}}]}
        loaded, report = validate_storyboard(data)
        self.assertIsNotNone(loaded, report.format())

    def test_json_schema_documents_the_contract(self):
        schema = json_schema()
        self.assertIn("scenes", schema["properties"])
        self.assertIn("Scene", schema["$defs"])
        json.dumps(schema)

    def test_segment_references_resolve_through_a_transcript(self):
        data = {"characters": {"h": {}}, "scenes": [
            {"id": "a", "narration": {"segments": ["seg_001", "seg_002"]}, "entities": [{"id": "p", "character": "h", "position": [0.2, 0.7]}],
             "actions": [{"target": "p", "type": "walk", "to": [0.6, 0.7], "start": {"segment": "seg_002", "offset": 0.1}, "duration": 1}]}]}
        loaded, report = validate_storyboard(data, segments=demo_segments())
        self.assertIsNotNone(loaded, report.format())

    def test_load_accepts_json_text_and_raises_a_report(self):
        self.assertTrue(load_storyboard(json.dumps(board())).scenes)
        with self.assertRaises(StoryboardError) as ctx:
            load_storyboard("{not json")
        self.assertIn("json", ctx.exception.report.format())


class InvalidStoryboards(unittest.TestCase):
    def assertRejected(self, data, code, **kw):
        found, report = errors(data, **kw)
        self.assertIn(code, {c for c, _ in found}, report.format())

    def test_unknown_fields_are_rejected(self):
        data = board()
        data["scenes"][0]["entities"][0]["mood_ring"] = 3
        self.assertRejected(data, "extra_forbidden")

    def test_wrong_schema_version(self):
        self.assertRejected(board(schema_version="9.9"), "schema_version")

    def test_unknown_character_and_asset(self):
        data = board()
        data["scenes"][0]["entities"][0]["character"] = "ghost"
        data["scenes"][0]["entities"][1]["asset"] = "dragon"
        found, _ = errors(data)
        self.assertEqual({c for c, _ in found}, {"unknown_character", "unknown_asset"})

    def test_unknown_references(self):
        data = board()
        data["scenes"][0]["actions"].append({"target": "nobody", "type": "walk", "to": [0.1, 0.7]})
        data["scenes"][0]["actions"].append({"target": "p", "type": "point", "at": "ghost_object", "start": 4.5, "duration": 1})
        found, report = errors(data)
        self.assertEqual({c for c, _ in found}, {"unknown_ref"}, report.format())
        self.assertEqual(len(found), 2)

    def test_unknown_action_type_is_a_structural_error(self):
        data = board()
        data["scenes"][0]["actions"].append({"target": "p", "type": "teleport"})
        found, report = errors(data)
        self.assertIn("teleport", report.format())

    def test_action_parameter_checks(self):
        data = board()
        data["scenes"][0]["actions"] = [
            {"target": "p", "type": "walk"},                                   # missing `to`
            {"target": "p", "type": "wave", "to": [0.2, 0.2], "start": 5},      # parameter not accepted
            {"target": "s1", "type": "walk", "to": [0.2, 0.2], "start": 4},     # object cannot walk
            {"target": "p", "type": "emotion", "value": "furious", "start": 4},
        ]
        found, _ = errors(data)
        codes = {c for c, _ in found}
        self.assertTrue({"missing_param", "bad_param", "bad_target", "unknown_emotion"} <= codes, codes)

    def test_time_ranges_must_stay_inside_the_scene(self):
        data = board()
        data["scenes"][0]["actions"][0]["duration"] = 40
        self.assertRejected(data, "outside_scene")

    def test_overlapping_actions_in_one_channel(self):
        data = board()
        data["scenes"][0]["actions"] = [
            {"target": "p", "type": "walk", "to": [0.5, 0.78], "start": 0, "duration": 3},
            {"target": "p", "type": "run", "to": [0.9, 0.78], "start": 2, "duration": 2}]
        self.assertRejected(data, "conflict")

    def test_posture_state_machine(self):
        data = board()
        data["scenes"][1]["actions"] = [
            {"target": "p", "type": "sit", "start": 0.5, "duration": 1},
            {"target": "p", "type": "walk", "to": [0.5, 0.78], "start": 2, "duration": 1}]
        self.assertRejected(data, "bad_state")

    def test_object_ownership(self):
        data = board()
        data["scenes"][0]["actions"].append({"target": "p", "type": "receive", "object": "s1", "start": 4.5, "duration": 0.5})
        self.assertRejected(data, "bad_state")
        data = board()
        data["scenes"][0]["actions"] = [{"target": "p", "type": "put_down", "object": "s1", "start": 1}]
        self.assertRejected(data, "bad_state")

    def test_a_character_cannot_keep_sitting_on_a_seat_that_vanished(self):
        data = board()
        data["scenes"].append({"id": "c", "start": 12, "end": 18, "environment": "empty_landscape",
                               "entities": [{"id": "p", "character": "hero", "from_previous": True}]})
        self.assertRejected(data, "missing_seat")
        data["scenes"][2]["entities"].append({"id": "bench", "asset": "bench", "from_previous": True})
        found, report = errors(data)
        self.assertNotIn("missing_seat", {c for c, _ in found}, report.format())

    def test_sit_on_needs_a_seat(self):
        data = board()
        data["scenes"][1]["actions"][1]["on"] = "s1"
        self.assertRejected(data, "no_seat")

    def test_from_previous_needs_a_previous_entity(self):
        data = board()
        data["scenes"][0]["entities"][0] = {"id": "p", "character": "hero", "from_previous": True}
        self.assertRejected(data, "no_previous_entity")

    def test_unknown_segment_and_ambiguous_time(self):
        data = board()
        data["scenes"][0]["narration"] = {"segments": ["seg_404"]}
        self.assertRejected(data, "scene_time", segments=demo_segments())
        data = board()
        data["scenes"][0]["narration"] = {"segments": ["seg_001"]}
        self.assertRejected(data, "ambiguous_time", segments=demo_segments())

    def test_scene_gaps_overlaps_and_limits(self):
        data = board()
        data["scenes"][1]["start"], data["scenes"][1]["end"] = 20, 26
        self.assertRejected(data, "scene_gap")
        data = board()
        data["scenes"][1]["start"] = 2
        self.assertRejected(data, "scene_overlap")
        data = board()
        data["scenes"][0]["entities"][0]["position"] = [0.2, 99]
        found, _ = errors(data)
        self.assertTrue(found)

    def test_keyframe_validation(self):
        data = board()
        data["scenes"][0]["actions"].append({"target": "s1", "type": "keyframes", "property": "opacity", "start": 4,
                                             "keys": [{"t": 1, "v": 1}, {"t": 0.5, "v": 0}]})
        self.assertRejected(data, "bad_keys")

    def test_parent_cycles_and_character_parents(self):
        data = board()
        data["scenes"][0]["entities"] += [{"id": "g1", "kind": "group", "position": [0.5, 0.5], "parent": "g2"},
                                          {"id": "g2", "kind": "group", "position": [0.5, 0.5], "parent": "g1"}]
        self.assertRejected(data, "cycle")
        data = board()
        data["scenes"][0]["entities"][1]["parent"] = "p"
        self.assertRejected(data, "bad_parent")

    def test_style_and_environment_and_params(self):
        data = board(style="neon")
        self.assertRejected(data, "unknown_style")
        data = board()
        data["scenes"][0]["environment"] = "moon"
        self.assertRejected(data, "unknown_environment")
        data = board()
        data["scenes"][0]["entities"][1]["params"] = {"size": 99}
        self.assertRejected(data, "bad_params")

    def test_every_problem_is_reported_at_once(self):
        data = board(style="neon")
        data["scenes"][0]["entities"][0]["character"] = "ghost"
        data["scenes"][0]["environment"] = "moon"
        _, report = validate_storyboard(data)
        self.assertGreaterEqual(len(report.errors), 3)


class MotionAndTransitions(unittest.TestCase):
    def test_param_action_and_new_transition_contracts_are_additive(self):
        data = board()
        data["scenes"][0]["entities"].append({"id": "door", "asset": "door", "position": [0.8, 0.78],
                                               "params": {"open": 0.8}})
        data["scenes"][0]["actions"].append({"target": "door", "type": "param", "name": "open", "value": 0.0,
                                              "start": 4.0, "duration": 1.0})
        data["scenes"][1]["camera_start"] = "continue"
        data["scenes"][1]["transition"] = {"type": "iris", "duration": 0.5, "ease": "ease_in_out", "at": "p"}
        loaded, report = validate_storyboard(data)
        self.assertIsNotNone(loaded, report.format())
        self.assertIn("param", animation.ACTIONS)
        self.assertIn("frame", animation.CAMERA_TYPES)

    def test_param_rejects_unknown_or_non_numeric_asset_parameters(self):
        data = board()
        data["scenes"][0]["actions"] = [
            {"target": "s1", "type": "param", "name": "missing", "value": 0.0},
            {"target": "s1", "type": "param", "name": "tone", "value": 0.0},
        ]
        found, report = errors(data)
        self.assertGreaterEqual(len([code for code, _ in found if code == "bad_param"]), 2, report.format())

    def test_camera_outside_scene_warns_and_actions_suggest_maximum_duration(self):
        data = board()
        data["scenes"][0]["camera"] = [{"type": "pan_right", "amount": 0.2, "duration": 40}]
        _, report = validate_storyboard(data)
        camera = [issue for issue in report.warnings if issue.path.endswith("camera[0]")]
        self.assertTrue(camera)
        self.assertIn("maximum duration", camera[0].message)
        data = board()
        data["scenes"][0]["actions"][0]["duration"] = 40
        found, report = errors(data)
        self.assertIn(("outside_scene", "scenes[0].actions[0]"), found)
        self.assertIn("maximum duration", report.format())


class Timing(unittest.TestCase):
    def test_small_gaps_snap_shut_and_ends_fit_the_audio(self):
        times = plan_scene_times([(0.4, 3.0), (3.5, 6.0)], 6.8)
        self.assertEqual(times, [(0.0, 3.5), (3.5, 6.8)])

    def test_action_catalog_and_styles_stay_in_sync(self):
        for name in animation.ACTIONS:
            self.assertIn(name, prompts.system_prompt())
        style = load_style("dark_ink")
        self.assertEqual(style.name, "dark_ink")
        with self.assertRaises(Exception):
            load_style({**style.model_dump(), "palette": {"bg": "red"}})


if __name__ == "__main__":
    unittest.main()
