import json
import unittest

from procedural_animation.contracts import validate_storyboard
from procedural_animation.core.timeline import number_segments
from procedural_animation.director import prompts
from procedural_animation.director.compiler import compile_storyboard
from procedural_animation.director.llm import LLMDirector, build_visual_bible, split_chapters
from procedural_animation.director.planner import DeterministicPlanner
from procedural_animation.director.validator import check_director_output, extract_json, looks_english

from tests.procedural_support import demo_segments


def types(board):
    return [a["type"] for s in board["scenes"] for a in s["actions"]]


class Planner(unittest.TestCase):
    def setUp(self):
        self.board = DeterministicPlanner(seed=3).plan("The Weight", demo_segments(with_ids=False))

    def test_plan_is_a_valid_storyboard_that_compiles(self):
        loaded, report = validate_storyboard(self.board)
        self.assertIsNotNone(loaded, report.format())
        timeline = compile_storyboard(self.board)
        self.assertAlmostEqual(timeline.duration, 46.02)

    def test_scene_times_come_from_real_segments_not_invented_durations(self):
        timeline = compile_storyboard(self.board)
        starts = {s["id"]: s["start"] for s in self.board["narration"]["segments"]}
        for scene_json, scene in zip(self.board["scenes"], timeline.scenes):
            first = scene_json["narration"]["segments"][0]
            self.assertAlmostEqual(scene.t0, starts[first] if scene is not timeline.scenes[0] else 0.0)
            self.assertNotIn("start", scene_json)

    def test_story_beats_follow_the_narration(self):
        kinds = types(self.board)
        for needed in ("walk", "receive", "look_down", "sit", "put_down", "stand"):
            self.assertIn(needed, kinds)
        self.assertEqual(kinds.count("receive"), 3)
        order = [k for k in kinds if k in ("receive", "sit", "put_down", "stand")]
        self.assertLess(order.index("receive"), order.index("sit"))
        self.assertLess(order.index("sit"), order.index("put_down"))
        self.assertLess(order.index("put_down"), order.index("stand"))

    def test_stone_labels_come_from_the_text(self):
        labels = [e["label"] for s in self.board["scenes"] for e in s["entities"] if e.get("label") and "position" in e]
        self.assertEqual(labels[:3], ["successful", "responsible", "perfect"])

    def test_one_persistent_protagonist(self):
        self.assertEqual(list(self.board["characters"]), ["protagonist"])
        heroes = [e for s in self.board["scenes"] for e in s["entities"] if e["id"] == "hero"]
        self.assertEqual(sum(1 for e in heroes if "position" in e), 1)
        self.assertTrue(all(e["character"] == "protagonist" for e in heroes))

    def test_new_scenes_continue_the_camera_by_default(self):
        self.assertEqual(self.board["scenes"][0]["camera_start"], "reset")
        self.assertTrue(all(scene["camera_start"] == "continue" for scene in self.board["scenes"][1:]))

    def test_planning_is_deterministic(self):
        again = DeterministicPlanner(seed=3).plan("The Weight", demo_segments(with_ids=False))
        self.assertEqual(json.dumps(self.board, sort_keys=True), json.dumps(again, sort_keys=True))

    def test_hero_stays_inside_the_world_on_long_stories(self):
        long_segments = []
        for i in range(60):
            long_segments.append({"start": i * 4.0, "end": i * 4.0 + 3.5, "text": "He walked on the road. "})
        board = DeterministicPlanner().plan("Long", long_segments)
        loaded, report = validate_storyboard(board)
        self.assertIsNotNone(loaded, report.format())

    def test_synthetic_transcripts_always_terminate_and_cover_the_time(self):
        from procedural_animation.benchmarks.run import synthetic_transcript
        for seconds in (15, 46.5, 60, 61.7, 100):
            segments = synthetic_transcript(seconds)
            self.assertTrue(segments)
            self.assertLessEqual(segments[-1]["end"], seconds)
            self.assertGreater(segments[-1]["end"], seconds - 6)

    def test_a_thirty_minute_story_stays_small_valid_and_fast_to_compile(self):
        from procedural_animation.benchmarks.run import synthetic_transcript
        board = DeterministicPlanner(portrait=False).plan("Long", synthetic_transcript(1800))
        loaded, report = validate_storyboard(board)
        self.assertIsNotNone(loaded, report.format())
        self.assertLessEqual(max(len(s["entities"]) for s in board["scenes"]), 12)   # leftovers are pruned
        timeline = compile_storyboard(board, audio_duration=1800)
        self.assertAlmostEqual(timeline.duration, 1800)
        self.assertGreater(len(timeline.scenes), 200)

    def test_portuguese_planning_uses_portuguese_labels(self):
        segments = [{"start": 0, "end": 4, "text": "Ele caminhava sozinho."},
                    {"start": 4.5, "end": 8, "text": "Alguém lhe entregou uma pedra. Seja bem-sucedido, disseram."}]
        board = DeterministicPlanner(language="pt").plan("O peso", segments)
        labels = [e["label"] for s in board["scenes"] for e in s["entities"] if e.get("label")]
        self.assertEqual(labels, ["bem-sucedido"])
        self.assertIsNotNone(validate_storyboard(board)[0])

    def test_scene_grouping_respects_bounds(self):
        planner = DeterministicPlanner(min_scene=3, max_scene=8)
        groups = planner.group(number_segments(demo_segments(with_ids=False)))
        for group in groups[:-1]:
            self.assertLessEqual(group[-1]["end"] - group[0]["start"], 8.5 + 3.5)
        self.assertEqual(sum(len(g) for g in groups), len(demo_segments()))


class LlmDirector(unittest.TestCase):
    SEGMENTS = [{"id": "seg_001", "start": 0.0, "end": 3.2, "text": "He walked alone."},
                {"id": "seg_002", "start": 3.6, "end": 7.0, "text": "Then he stopped to rest."}]

    def test_valid_model_output_is_used(self):
        calls = []
        director = LLMDirector(lambda s, u: calls.append((s, u)) or "```json\n" + json.dumps(prompts.EXAMPLE) + "\n```")
        board = director.plan("Example", self.SEGMENTS)
        self.assertEqual(board["meta"]["director"], "llm")
        self.assertEqual(len(calls), 1)
        self.assertIn("seg_002", calls[0][1])

    def test_invalid_output_is_repaired_with_the_exact_errors(self):
        bad = json.loads(json.dumps(prompts.EXAMPLE))
        bad["scenes"][0]["actions"][0]["target"] = "nobody"
        replies = [json.dumps(bad), json.dumps(prompts.EXAMPLE)]
        prompts_seen = []
        director = LLMDirector(lambda s, u: prompts_seen.append(u) or replies.pop(0))
        board = director.plan("Example", self.SEGMENTS)
        self.assertEqual(board["meta"]["director"], "llm")
        self.assertIn("nobody", prompts_seen[1])
        self.assertEqual(len(director.log), 2)

    def test_garbage_or_failing_model_falls_back_to_the_planner(self):
        for complete in (lambda s, u: "I cannot do that", lambda s, u: (_ for _ in ()).throw(RuntimeError("offline"))):
            board = LLMDirector(complete, max_repairs=1).plan("Example", self.SEGMENTS)
            self.assertEqual(board["meta"]["director"], "deterministic-fallback")
            self.assertIsNotNone(validate_storyboard(board)[0])

    def test_extract_json_variants(self):
        self.assertEqual(extract_json('prose {"a": {"b": "}"}} trailing'), {"a": {"b": "}"}})
        self.assertEqual(extract_json('```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(ValueError):
            extract_json("nothing here")

    def test_portuguese_channels_reject_english_visible_text(self):
        data = json.loads(json.dumps(prompts.EXAMPLE))
        data["scenes"][1]["entities"][1]["label"] = "the weight of this"
        _, report = check_director_output(json.dumps(data), self.SEGMENTS, language="pt")
        self.assertIn("wrong_language", {i.code for i in report.errors})
        self.assertTrue(looks_english("this is the way"))
        self.assertFalse(looks_english("o peso de tudo"))

    def test_long_videos_plan_by_chapter_under_one_bible(self):
        segments = [{"id": f"seg_{i + 1:03d}", "start": i * 5.0, "end": i * 5.0 + 4.5, "text": "He walked on."} for i in range(80)]
        chapters = split_chapters(segments, 150)
        self.assertGreater(len(chapters), 2)
        self.assertEqual(sum(len(c) for c in chapters), 80)
        seen = []

        def complete(system, user):
            seen.append(user)
            return json.dumps({"schema_version": "1.0", "title": "c", "seed": 1, "style": "minimalist_ink",
                               "characters": {"protagonist": {"type": "stickman"}},
                               "scenes": [{"id": "scene_001", "narration": {"segments": [s["id"] for s in _segments_of(user)]},
                                           "environment": "minimal", "entities": [{"id": "hero", "character": "protagonist", "position": [0.3, 0.78]}]}]})

        board = LLMDirector(complete).plan_chapters("Long", segments, 150)
        ids = [s["id"] for s in board["scenes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all("VISUAL BIBLE" in u for u in seen))
        self.assertTrue(any("END STATE OF THE PREVIOUS CHAPTER" in u for u in seen[1:]))
        self.assertEqual(board["meta"]["chapters"], str(len(chapters)))
        self.assertEqual(build_visual_bible("t", "dark_ink", "en", 2)["style"], "dark_ink")


def _segments_of(user_prompt):
    out = []
    for line in user_prompt.splitlines():
        parts = line.split(" | ")
        if len(parts) == 3 and parts[0].startswith("seg_"):
            a, b = parts[1].split("-")
            out.append({"id": parts[0], "start": float(a), "end": float(b), "text": parts[2]})
    return out


class Prompts(unittest.TestCase):
    def test_prompt_lists_every_capability(self):
        from procedural_animation.assets import registry
        text = prompts.system_prompt()
        for name in list(registry.OBJECTS) + list(registry.ENVIRONMENTS):
            self.assertIn(name, text)
        self.assertIn("NEVER invent timestamps", text)
        self.assertIn("português", prompts.system_prompt("pt"))


if __name__ == "__main__":
    unittest.main()
