import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from procedural_animation import pipeline
from procedural_animation.director.compiler import compile_storyboard
from procedural_animation.core.timeline import CompiledCamera
from procedural_animation.pipeline import RenderError, RenderOptions, plan_chunks, render_timeline
from procedural_animation.renderers import ffmpeg_encoder as enc

from tests.procedural_support import CAN_RENDER, board, make_tone, probe

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

SMALL = dict(width=270, height=480)


class ChunkPlanning(unittest.TestCase):
    def setUp(self):
        self.timeline = compile_storyboard(board(), audio_duration=12.8)

    def test_chunks_cover_every_frame_exactly_once_on_aligned_boundaries(self):
        for fps, internal in ((30, 15), (30, 12), (30, 30), (24, 12)):
            ranges = plan_chunks(self.timeline, fps, internal, 4.0)
            total = pipeline.output_frames(self.timeline.duration, fps)
            self.assertEqual(ranges[0][0], 0)
            self.assertEqual(ranges[-1][1], total)
            align = enc.alignment(fps, internal)
            for (a, b), (c, d) in zip(ranges, ranges[1:]):
                self.assertEqual(b, c)
                self.assertEqual(c % align, 0, (fps, internal, c))

    def test_scene_boundaries_become_cut_points(self):
        ranges = plan_chunks(self.timeline, 30, 15, 30.0)
        self.assertIn(int(self.timeline.scenes[1].t0 * 30), [a for a, _ in ranges])

    def test_short_scenes_merge_to_the_minimum_chunk_size(self):
        from procedural_animation.benchmarks.run import planned
        timeline, _ = planned(60, True)
        timeline = compile_storyboard(timeline, audio_duration=60)
        ranges = plan_chunks(timeline, 30, 15, 12.0, 6.0)
        self.assertLess(len(ranges), len(timeline.scenes))
        self.assertTrue(all(b - a >= 6 * 30 for a, b in ranges[:-1]))
        self.assertEqual(ranges[-1][1], pipeline.output_frames(60, 30))

    def test_chunk_key_changes_only_with_relevant_inputs(self):
        opts = RenderOptions(**SMALL)
        a = pipeline.chunk_key(self.timeline, opts, "libx264", 0, 60)
        self.assertEqual(a, pipeline.chunk_key(self.timeline, opts, "libx264", 0, 60))
        self.assertNotEqual(a, pipeline.chunk_key(self.timeline, opts, "h264_nvenc", 0, 60))
        self.assertNotEqual(a, pipeline.chunk_key(self.timeline, RenderOptions(width=540, height=960), "libx264", 0, 60))
        data = board()
        data["scenes"][1]["camera"] = [{"type": "pan_right", "amount": 0.3}]
        other = compile_storyboard(data, audio_duration=12.8)
        self.assertEqual(a, pipeline.chunk_key(other, opts, "libx264", 0, 60))          # scene 0 only
        self.assertNotEqual(pipeline.chunk_key(self.timeline, opts, "libx264", 300, 360),
                            pipeline.chunk_key(other, opts, "libx264", 300, 360))

    def test_subtitle_edits_only_invalidate_their_own_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            ass = Path(tmp) / "a.ass"
            head = "[Script Info]\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            ass.write_text(head + "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,hello\nDialogue: 0,0:00:09.00,0:00:10.00,Default,,0,0,0,,bye\n")
            opts = RenderOptions(subtitles=ass, **SMALL)
            early = pipeline.chunk_key(self.timeline, opts, "libx264", 0, 60)
            late = pipeline.chunk_key(self.timeline, opts, "libx264", 270, 330)
            ass.write_text(ass.read_text().replace("bye", "goodbye"))
            self.assertEqual(early, pipeline.chunk_key(self.timeline, opts, "libx264", 0, 60))
            self.assertNotEqual(late, pipeline.chunk_key(self.timeline, opts, "libx264", 270, 330))

    def test_options_are_validated(self):
        with self.assertRaises(ValueError):
            RenderOptions(internal_fps=13).validate()
        with self.assertRaises(ValueError):
            RenderOptions(fps=24, internal_fps=30).validate()


@unittest.skipUnless(CAN_RENDER, "skia-python and ffmpeg are required")
class Frames(unittest.TestCase):
    def renderer(self, w=270, h=480, **kw):
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        return SkiaRenderer(compile_storyboard(board(**kw), audio_duration=12.0), w, h)

    def test_a_frame_is_a_pure_function_of_time(self):
        a, b = self.renderer(), self.renderer()
        first = bytes(a.render_frame(3.4))
        for t in (11.0, 0.2, 7.7, 5.1):      # b renders other frames first, in any order
            b.render_frame(t)
        self.assertEqual(first, bytes(b.render_frame(3.4)))
        self.assertEqual(first, bytes(a.render_frame(3.4)))

    def test_frames_animate(self):
        r = self.renderer()
        self.assertNotEqual(bytes(r.render_frame(0.5)), bytes(r.render_frame(1.5)))

    def test_every_aspect_ratio_renders_its_own_composition(self):
        shapes = {}
        for size in ((480, 270), (270, 480), (360, 360)):
            r = self.renderer(*size)
            frame = np.frombuffer(bytes(r.render_frame(4.0)), np.uint8).reshape(size[1], size[0], 4)
            self.assertGreater(len(np.unique(frame.reshape(-1, 4), axis=0)), 8)
            shapes[size] = r.layout.aspect
        self.assertEqual(set(shapes.values()), {"landscape", "portrait", "square"})

    def test_frames_stay_correct_while_other_memory_is_alive(self):
        """Regression: a freed overlay buffer once tinted whole frames with swapped channels."""
        r = self.renderer(360, 640)
        keep = []
        for t in (0.5, 3.0, 6.5, 8.0, 9.5, 11.5):
            raw = bytes(r.render_frame(t))
            keep.append(raw)
            keep.append(bytearray(8 * 1024 * 1024))
            frame = np.frombuffer(raw, np.uint8).reshape(640, 360, 4)
            self.assertEqual(int((frame[..., 0] > frame[..., 2]).sum()), 0, f"t={t}")  # paper is warm: R >= B

    def test_dark_style_is_dark(self):
        r = self.renderer(style="dark_ink")
        frame = np.frombuffer(bytes(r.render_frame(1.0)), np.uint8).reshape(480, 270, 4)
        self.assertLess(float(frame[..., :3].mean()), 80)

    def test_persistent_character_is_drawn_once_during_fade(self):
        data = {"characters": {"h": {}}, "scenes": [
            {"id": "a", "start": 0, "end": 2, "environment": "minimal",
             "entities": [{"id": "hero", "character": "h", "position": [0.45, 0.76]}]},
            {"id": "b", "start": 2, "end": 4, "environment": "minimal",
             "transition": {"type": "fade", "duration": 0.8},
             "entities": [{"id": "hero", "character": "h", "from_previous": True}]}]}
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        renderer = SkiaRenderer(compile_storyboard(data, audio_duration=4), 270, 480)
        original = renderer._draw_node
        for t in (1.8, 2.0, 2.2):
            drawn = []
            def counted(node):
                if node.kind == "character":
                    drawn.append(node.entity_id)
                return original(node)
            renderer._draw_node = counted
            renderer.draw(t)
            self.assertEqual(drawn, ["hero"], f"t={t}")
        renderer._draw_node = original

    def test_new_transition_types_render(self):
        for kind in ("push_left", "push_right", "iris", "match_cut", "wipe_left", "wipe_right"):
            data = {"characters": {"h": {}}, "scenes": [
                {"id": "a", "start": 0, "end": 2, "environment": "room",
                 "entities": [{"id": "hero", "character": "h", "position": [0.3, 0.76]}]},
                {"id": "b", "start": 2, "end": 4, "environment": "office",
                 "transition": {"type": kind, "duration": 0.8, "at": "hero"},
                 "entities": [{"id": "hero", "character": "h", "from_previous": True}]}]}
            from procedural_animation.renderers.skia_renderer import SkiaRenderer
            renderer = SkiaRenderer(compile_storyboard(data, audio_duration=4), 270, 480)
            self.assertEqual(len(bytes(renderer.render_frame(2.0))), 270 * 480 * 4, kind)

    def test_adaptive_rate_redraws_camera_motion_but_reuses_static_poses(self):
        data = {"characters": {"h": {}}, "scenes": [{"id": "still", "start": 0, "end": 6, "environment": "minimal",
            "entities": [{"id": "h", "character": "h", "position": [0.4, 0.76]}], "camera": [{"type": "static"}]}]}
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        static = SkiaRenderer(compile_storyboard(data, audio_duration=6), 270, 480)
        self.assertFalse(static.full_rate(2.5, 30))
        moving = SkiaRenderer(compile_storyboard(data, audio_duration=6), 270, 480)
        moving.timeline.scenes[0].camera = [CompiledCamera("pan_right", 0, 6, "linear", {"amount": 0.2})]
        self.assertTrue(moving.full_rate(2.5, 30))

    def test_camera_frames_reuse_the_internal_rate_pose_graph(self):
        data = {"characters": {"h": {}}, "scenes": [{"id": "a", "start": 0, "end": 6, "environment": "minimal",
            "entities": [{"id": "h", "character": "h", "position": [0.4, 0.76]}],
            "camera": [{"type": "pan_right", "amount": 0.2}]}]}
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        renderer = SkiaRenderer(compile_storyboard(data, audio_duration=6), 270, 480)
        original = renderer.graphs[0].build
        calls = []
        def counted(*args, **kwargs):
            calls.append(args[0])
            return original(*args, **kwargs)
        renderer.graphs[0].build = counted
        first = bytes(renderer.render_frame(2.0, 2.0))
        second = bytes(renderer.render_frame(2.0 + 1 / 30, 2.0))
        self.assertNotEqual(first, second)  # the camera still advances at 30 fps
        self.assertEqual(calls, [2.0])    # the character pose is built once at 15 fps

    def test_static_frame_hashes_match_the_v1_baseline(self):
        import hashlib
        data = {"seed": 991, "style": "dark_ink", "characters": {"hero": {}}, "scenes": [
            {"id": "still", "start": 0, "end": 5, "environment": "minimal",
             "entities": [{"id": "hero", "character": "hero", "position": [0.5, 0.76], "emotion": "neutral"},
                          {"id": "door", "asset": "door", "position": [0.78, 0.76], "params": {"open": 0.4}}],
             "actions": [{"target": "hero", "type": "idle", "start": 0.0, "duration": 4.0}],
             "camera": [{"type": "static"}]}]}
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        timeline = compile_storyboard(data, audio_duration=5)
        expected = {("9x16", 360, 640): "9d3b4f5fa77aa1bf77c3df467c7168af55dd31bd695ce3f30bbe44b661b9ff0e",
                    ("16x9", 640, 360): "b10174a5c3971d1fd9b6704f36aa2bfe80c4459c4edbff8e5d53c74cf4d2aac0"}
        for (label, width, height), digest in expected.items():
            renderer = SkiaRenderer(timeline, width, height)
            self.assertEqual(hashlib.sha256(bytes(renderer.render_frame(2.5))).hexdigest(), digest, label)

    def test_transition_metrics_have_no_large_frame_spikes_or_duplicate_hero(self):
        data = {"characters": {"h": {}}, "scenes": [
            {"id": "a", "start": 0, "end": 3, "environment": "room",
             "entities": [{"id": "hero", "character": "h", "position": [0.35, 0.76]}]},
            {"id": "b", "start": 3, "end": 6, "environment": "office",
             "transition": {"type": "fade", "duration": 0.8},
             "entities": [{"id": "hero", "character": "h", "from_previous": True}]}]}
        from procedural_animation.renderers.skia_renderer import SkiaRenderer
        renderer = SkiaRenderer(compile_storyboard(data, audio_duration=6), 270, 480)
        frames = [np.frombuffer(bytes(renderer.render_frame(2.6 + i / 30)), np.uint8).reshape(480, 270, 4)[..., :3].astype(np.int16)
                  for i in range(25)]
        differences = [float(np.abs(frames[i + 1] - frames[i]).mean()) for i in range(len(frames) - 1)]
        self.assertGreater(sum(differences) / len(differences), 0.05)
        self.assertLess(max(differences), 20.0)
        original = renderer._draw_node
        drawn = []
        def counted(node):
            if node.kind == "character":
                drawn.append(node.entity_id)
            return original(node)
        renderer._draw_node = counted
        renderer.draw(3.0)
        renderer._draw_node = original
        self.assertEqual(drawn, ["hero"])

    def test_transitions_blend_both_scenes(self):
        r = self.renderer()
        boundary = r.timeline.scenes[1].t0
        mid = np.frombuffer(bytes(r.render_frame(boundary)), np.uint8).astype(int)
        before = np.frombuffer(bytes(r.render_frame(boundary - 0.3)), np.uint8).astype(int)
        self.assertGreater(np.abs(mid - before).sum(), 0)


@unittest.skipUnless(CAN_RENDER, "skia-python and ffmpeg are required")
class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.audio = make_tone(self.dir / "narration.aac", 12.8)
        self.timeline = compile_storyboard(board(), audio_duration=12.8)

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, name="out", workers=1, **kw):
        opts = RenderOptions(audio=self.audio, workers=workers, chunk_seconds=4.0, encoder="libx264", **SMALL, **kw)
        return render_timeline(self.timeline, self.dir / f"{name}.mp4", opts, run_dir=self.dir / name)

    def test_mp4_matches_the_narration_length_and_frame_grid(self):
        result = self.render()
        out = result.output
        self.assertAlmostEqual(float(probe(out, "format=duration")), 12.8, delta=0.06)
        self.assertEqual(int(probe(out, "stream=nb_frames", "v:0")), math.ceil(12.8 * 30))
        self.assertEqual(probe(out, "stream=r_frame_rate", "v:0"), "30/1")
        self.assertEqual(probe(out, "stream=width,height", "v:0").split(), ["270", "480"])
        self.assertAlmostEqual(float(probe(out, "stream=duration", "a:0")), 12.8, delta=0.06)

    def test_audio_is_copied_untouched_at_unity_gain(self):
        out = self.render().output
        self.assertEqual(probe(out, "stream=codec_name", "a:0"), "aac")

        def adts(path):
            return subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-c:a", "copy",
                                   "-f", "adts", "-"], capture_output=True, check=True).stdout

        source, copied = adts(self.audio), adts(out)
        n = int(len(source) * 0.9)
        self.assertEqual(source[:n], copied[:n])     # same AAC packets: not re-encoded, not sped up

    def test_no_intermediate_image_files(self):
        self.render()
        self.assertEqual(list((self.dir / "out").rglob("*.png")), [])
        self.assertEqual(list((self.dir / "out").rglob("*.part.mp4")), [])

    def test_parallel_workers_produce_the_same_chunks(self):
        serial = self.render("serial", workers=1)
        parallel = self.render("parallel", workers=2)
        self.assertEqual([c["key"] for c in serial.chunks], [c["key"] for c in parallel.chunks])
        self.assertEqual(int(probe(parallel.output, "stream=nb_frames", "v:0")), int(probe(serial.output, "stream=nb_frames", "v:0")))

    def test_internal_twelve_fps_keeps_exact_duration(self):
        result = self.render("twelve", internal_fps=12)
        self.assertEqual(int(probe(result.output, "stream=nb_frames", "v:0")), math.ceil(12.8 * 30))

    def test_second_run_reuses_every_chunk_and_an_edit_only_redoes_its_own(self):
        first = self.render()
        self.assertEqual(first.cached_chunks, 0)
        again = self.render()
        self.assertEqual(again.rendered_chunks, 0)
        self.assertEqual(again.cached_chunks, len(first.chunks))
        data = board()
        data["scenes"][1]["camera"] = [{"type": "pan_right", "amount": 0.3}]
        self.timeline = compile_storyboard(data, audio_duration=12.8)
        edited = self.render()
        self.assertGreater(edited.cached_chunks, 0)
        self.assertGreater(edited.rendered_chunks, 0)
        self.assertLess(edited.rendered_chunks, len(first.chunks))

    def test_failed_chunk_is_reported_and_a_rerun_only_redoes_it(self):
        real = pipeline.render_chunk

        def flaky(task):
            return {"ok": False, "index": task["index"], "error": "boom"} if task["index"] == 1 else real(task)

        with mock.patch.object(pipeline, "render_chunk", flaky):
            with self.assertRaises(RenderError) as ctx:
                self.render()
        self.assertEqual([f["index"] for f in ctx.exception.failed], [1])
        manifest = json.loads((self.dir / "out" / "render_manifest.json").read_text())
        self.assertEqual(manifest["status"], "failed")
        self.assertFalse((self.dir / "out.mp4").exists())
        done = [c for c in manifest["chunks"] if c.get("ok")]
        self.assertEqual(len(done), len(manifest["chunks"]) - 1)
        redo = self.render()
        self.assertEqual(redo.rendered_chunks, 1)
        self.assertTrue(redo.output.exists())

    def test_a_planned_story_renders_end_to_end(self):
        """Regression: a character still seated in a later scene crashed the renderer when its bench was not declared."""
        from procedural_animation.benchmarks.run import synthetic_transcript
        from procedural_animation.director.planner import DeterministicPlanner
        plan = DeterministicPlanner(seed=4).plan("Planned", synthetic_transcript(60))
        self.timeline = compile_storyboard(plan, audio_duration=60.0)
        opts = RenderOptions(workers=1, chunk_seconds=15.0, encoder="libx264", width=180, height=320)
        result = render_timeline(self.timeline, self.dir / "planned.mp4", opts, run_dir=self.dir / "planned")
        self.assertEqual(int(probe(result.output, "stream=nb_frames", "v:0")), 1800)

    def test_manifest_records_hashes_and_versions(self):
        result = self.render()
        manifest = json.loads(result.manifest.read_text())
        for key in ("renderer_version", "schema_version", "timeline_fingerprint", "audio_hash", "encoder", "timings"):
            self.assertTrue(manifest[key], key)
        self.assertEqual(manifest["status"], "complete")

    def test_subtitles_are_burned_through_the_existing_ass_format(self):
        from src.engine.subtitle_generator import generate_ass_content
        ass = self.dir / "s.ass"
        ass.write_text(generate_ass_content([{"start": 1.0, "end": 5.0, "text": "Hello world"}], width=270, height=480,
                                            font_size=28, alignment=2, margin_vertical=100), encoding="utf-8")
        plain = self.render("plain")
        withsubs = self.render("withsubs", subtitles=ass)
        a = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", "2", "-i", str(plain.output), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        b = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", "2", "-i", str(withsubs.output), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        self.assertEqual(len(a), len(b))
        self.assertNotEqual(a, b)
        c = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", "9", "-i", str(withsubs.output), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        d = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", "9", "-i", str(plain.output), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        self.assertEqual(c, d)   # no caption at 9 s

    def test_encoder_selection_falls_back_to_cpu(self):
        self.assertEqual(enc.select_encoder("libx264", 270, 480), "libx264")
        self.assertIn(enc.select_encoder("auto", 270, 480), ("libx264", "h264_nvenc"))
        with mock.patch.object(enc, "probe_nvenc", return_value=False):
            self.assertEqual(enc.select_encoder("auto", 270, 480), "libx264")
            with self.assertRaises(enc.EncodeError):
                enc.select_encoder("nvenc", 270, 480)


@unittest.skipUnless(CAN_RENDER, "skia-python and ffmpeg are required")
class Cli(unittest.TestCase):
    def run_cli(self, *args, env=None):
        full = {**os.environ, **(env or {})}
        return subprocess.run([sys.executable, "-m", "procedural_animation", *args], capture_output=True, text=True, env=full)

    def test_validate_exit_codes_and_headless_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            good, bad = tmp / "good.json", tmp / "bad.json"
            good.write_text(json.dumps(board()))
            broken = board()
            broken["scenes"][0]["entities"][0]["character"] = "nobody"
            bad.write_text(json.dumps(broken))
            self.assertEqual(self.run_cli("validate", "--storyboard", str(good)).returncode, 0)
            result = self.run_cli("validate", "--storyboard", str(bad))
            self.assertEqual(result.returncode, 1)
            self.assertIn("unknown_character", result.stdout)
            headless = {"DISPLAY": "", "WAYLAND_DISPLAY": "", "XDG_SESSION_TYPE": ""}
            out = tmp / "x.mp4"
            r = self.run_cli("render", "--storyboard", str(good), "--output", str(out), "--width", "270", "--height", "480",
                             "--encoder", "libx264", "--workers", "1", env=headless)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertAlmostEqual(float(probe(out, "format=duration")), 12.0, delta=0.05)
            png = tmp / "f.png"
            r = self.run_cli("frame", "--storyboard", str(good), "--time", "3.5", "--width", "270", "--height", "480", "--output", str(png))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertGreater(png.stat().st_size, 1000)
            ass = tmp / "preview.ass"
            ass.write_text("[Script Info]\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
                           "Dialogue: 0,0:00:00.00,0:00:05.00,Default,,0,0,0,,Hello\n")
            sheet = tmp / "preview.png"
            r = self.run_cli("preview", "--storyboard", str(good), "--output", str(sheet), "--count", "2",
                             "--columns", "2", "--scale", "0.2", "--subtitles", str(ass), "--safe-area")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertGreater(sheet.stat().st_size, 1000)

    def test_catalog_and_schema_commands(self):
        catalog = json.loads(self.run_cli("catalog").stdout)
        self.assertIn("walk", catalog["actions"])
        self.assertIn("stone", catalog["objects"])
        self.assertIn("scenes", json.loads(self.run_cli("schema").stdout)["properties"])


if __name__ == "__main__":
    unittest.main()
