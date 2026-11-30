"""Paper Diorama film maker: the parts that run without Blender, ffmpeg or a GPU."""

import math
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tools.paper_film import direction, docs, finish, mixer, moments, narration, sound
from tools.paper_film.direction import A, E, P, Project, Timeline, act, shot

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "tools" / "paper_film" / "examples"
CATALOG = direction.load_catalog()


def fake_timing(paragraphs, word_seconds=0.4, gap=0.5):
    """A narration timing table as the 'voice' step writes it, with every word evenly spaced."""
    rows, words, clock = [], [], 0.0
    for p, text in enumerate(paragraphs):
        tokens = [t for t in (narration.norm(t) for t in text.split()) if t]
        start = clock
        for token in tokens:
            words.append([p, token, round(clock, 3)])
            clock += word_seconds
        rows.append({"p": p, "text": text, "start": round(start, 3), "end": round(clock, 3), "cut_after": round(clock + gap / 2, 3),
                     "gap_after": gap})
        clock += gap
    return {"duration": clock, "paragraphs": rows, "sentences": [], "words": words}


def project_from(film, timing=None):
    """A Project built from a FILM dict (written to a temporary file), optionally with a narration timing."""
    folder = Path(tempfile.mkdtemp(prefix="paper-film-test-"))
    path = folder / "film.py"
    path.write_text("FILM = " + repr(film) + "\n", encoding="utf-8")
    project = Project(path, folder / "work")
    if timing:
        project.timing = timing
        project.line = Timeline(timing, film.get("pauses"), film.get("duration"))
    return project


def example(name):
    project = Project(EXAMPLES / name / "film.py", Path(tempfile.mkdtemp(prefix="paper-film-test-")))
    paragraphs = narration.paragraphs_of((EXAMPLES / name / "script.txt").read_text(encoding="utf-8"))
    project.timing = fake_timing(paragraphs)
    project.line = Timeline(project.timing, project.film.get("pauses"), project.film.get("duration"))
    return project


class CatalogTest(unittest.TestCase):
    def test_catalog_is_committed_and_large(self):
        self.assertGreaterEqual(len(CATALOG["assets"]), 150)
        self.assertGreaterEqual(len(CATALOG["sets"]), 20)
        self.assertGreaterEqual(len(CATALOG["actions"]), 25)
        self.assertGreaterEqual(len(CATALOG["kinds"]), 30)

    def test_every_asset_says_what_it_is_and_how_it_was_made(self):
        for name, entry in CATALOG["assets"].items():
            self.assertGreaterEqual(len(entry["summary"]), 10, name)
            self.assertGreater(len(entry["recipe"]), 20, name)
            self.assertTrue(entry["call"].startswith(name + "("), name)

    def test_every_verb_lists_bible_uses(self):
        for name, entry in CATALOG["actions"].items():
            self.assertGreaterEqual(len(entry["uses"]), 4, name)

    def test_preview_images_exist(self):
        for sheet in CATALOG["sheets"]:
            self.assertTrue((docs.IMAGES / sheet["file"]).is_file(), sheet["file"])
        for page in CATALOG["moment_pages"]:
            self.assertTrue((docs.IMAGES / page["file"]).is_file(), page["file"])


class MomentsTest(unittest.TestCase):
    def test_the_bible_is_covered_from_genesis_to_revelation(self):
        self.assertGreaterEqual(len(moments.MOMENTS), 170)
        groups = {entry["group"] for entry in moments.MOMENTS.values()}
        self.assertEqual(groups, set(moments.GROUPS))
        for needed in ("animals_enter_ark", "red_sea_parts", "passover_blood", "manna_falls", "loaves_multiply", "water_to_wine",
                       "crucifixion", "stone_rolled_away", "ascension", "pentecost", "new_jerusalem"):
            self.assertTrue(needed in moments.MOMENTS, needed)

    def test_every_moment_uses_only_things_that_exist(self):
        for name, entry in moments.MOMENTS.items():
            arguments = entry["set"][1]
            self.assertIn(entry["set"][0], CATALOG["sets"], name)
            for kind, options in arguments.get("extras") or []:
                self.assertIn(kind, CATALOG["assets"], f"{name}: {kind}")
                self.assertTrue({"x", "z", "depth"} <= set(options), f"{name}: {kind}")
            for member, spec in (arguments.get("cast") or {}).items():
                self.assertIn(spec.get("kind", member), CATALOG["kinds"], f"{name}: {member}")
                self.assertIn(spec.get("pose", "stand"), CATALOG["poses"], f"{name}: {member}")
            for done in entry["actions"]:
                self.assertIn(done["do"], CATALOG["actions"], name)
            heard = entry["sound"]
            self.assertIn(heard["bed"], sound.BEDS, name)
            self.assertIn(heard["mood"], sound.MOODS, name)
            for label, second in heard["sfx"]:
                self.assertIn(label, sound.EFFECTS, name)
                self.assertLess(second, entry["seconds"], name)
            self.assertRegex(entry["ref"], r"\d", name)

    def test_all_moments_make_one_valid_film_in_both_formats(self):
        for layout in ("tall", "wide"):
            shots, clock = [], 0.0
            for name, entry in moments.MOMENTS.items():
                shots.append(moments.moment(name, f"m_{name}", clock, layout=layout))
                clock += entry["seconds"]
            project = project_from({"slug": "all", "title": "All", "format": layout, "duration": clock, "shots": shots})
            self.assertEqual(project.validate(CATALOG) + mixer.problems(project), [], layout)

    def test_actions_finish_inside_the_moment(self):
        for name, entry in moments.MOMENTS.items():
            for done in entry["actions"]:
                if "over" in done and done.get("at", 0.0) >= 0:
                    self.assertLessEqual(done.get("at", 0.0), entry["seconds"], name)

    def test_pace_stretches_actions_and_sound(self):
        slow = moments.moment("loaves_multiply", "s", 0.0, pace=2.0)
        plain = moments.moment("loaves_multiply", "s", 0.0)
        self.assertEqual(slow["native"]["actions"][0]["at"], plain["native"]["actions"][0]["at"] * 2)
        self.assertEqual(slow["sound"]["sfx"][0][1], plain["sound"]["sfx"][0][1] * 2)
        self.assertEqual(moments.MOMENTS["loaves_multiply"]["actions"][0]["at"], plain["native"]["actions"][0]["at"])

    def test_unknown_moment_suggests_names(self):
        with self.assertRaises(KeyError) as raised:
            moments.moment("red_sea", "s", 0.0)
        self.assertIn("red_sea_parts", str(raised.exception))

    def test_tall_moments_keep_the_camera_inside_limits(self):
        for name, entry in moments.MOMENTS.items():
            for layout in ("tall", "wide"):
                for _x, _z, distance in entry["cam"][layout]:
                    self.assertTrue(2.0 <= distance <= 26.0, f"{name} {layout} {distance}")


class TimelineTest(unittest.TestCase):
    def setUp(self):
        self.timing = fake_timing(["In the beginning God created", "And God said let there be light", "And there was light"])

    def test_silence_is_added_only_between_paragraphs_and_the_voice_keeps_its_length(self):
        line = Timeline(self.timing, {"default": 1.0, "pre_roll": 2.0, "tail": 3.0})
        spoken = sum(end - start for start, end, _ in line.segments)
        self.assertAlmostEqual(spoken, self.timing["duration"], places=6)
        self.assertAlmostEqual(line.duration, 2.0 + self.timing["duration"] + 2 * 1.0 + 3.0, places=6)
        self.assertEqual([round(cut, 3) for cut, _ in line.cuts], [row["cut_after"] for row in self.timing["paragraphs"][:-1]])

    def test_no_cut_where_the_narrator_does_not_pause(self):
        self.timing["paragraphs"][0]["gap_after"] = 0.05
        line = Timeline(self.timing, {"default": 1.0, "pre_roll": 0.0, "tail": 0.0})
        self.assertEqual(len(line.cuts), 1)

    def test_anchors_follow_the_words(self):
        line = Timeline(self.timing, {"default": 1.0, "pre_roll": 2.0, "tail": 3.0})
        self.assertAlmostEqual(line.resolve(P(0, 0.0)), 2.0)
        said = line.resolve(A(1, "let there be light", 0.0))
        self.assertGreater(said, line.resolve(P(1, 0.0)))
        self.assertLess(said, line.resolve(E(1, 0.0)))
        self.assertAlmostEqual(line.resolve(7.5), 7.5)
        with self.assertRaises(KeyError):
            line.resolve(A(1, "words never spoken"))

    def test_anchor_without_timing_is_explained(self):
        with self.assertRaises(ValueError):
            Timeline().resolve(P(0))


class ValidationTest(unittest.TestCase):
    def film(self, *shots, **extra):
        return project_from(dict({"slug": "t", "title": "T", "format": "tall", "duration": 12.0, "shots": list(shots)}, **extra))

    def problems(self, *shots, **extra):
        return self.film(*shots, **extra).validate(CATALOG)

    def test_valid_plain_shot(self):
        self.assertEqual(self.problems(shot("a", 0.0, ["desert", {"time": "day"}], [[0, 4, 14], [0, 4, 12]])), [])

    def test_unknown_set_asset_kind_and_pose_are_named(self):
        found = "\n".join(self.problems(
            shot("a", 0.0, ["moon_base", {}], [[0, 4, 14], [0, 4, 12]]),
            shot("b", 4.0, ["desert", {"extras": [["spaceship", {"x": 0, "z": 2, "depth": 1}]],
                                       "cast": {"x": {"kind": "astronaut", "pose": "dab", "x": 0}}}], [[0, 4, 14], [0, 4, 12]])))
        for word in ("moon_base", "spaceship", "astronaut", "dab"):
            self.assertIn(word, found)

    def test_camera_rules(self):
        found = "\n".join(self.problems(shot("a", 0.0, ["desert", {}], [[0, 4, 30], [0, 4, 5]]),
                                        {"id": "b", "at": 5.0, "set": ["desert", {}], "cam": [[0, 4, 10]]}))
        self.assertIn("outside 2..26", found)
        self.assertIn("factor of 1.8", found)
        self.assertIn("cam must be", found)

    def test_action_script_is_checked(self):
        scene = ["field", {"extras": [["bread", {"x": 0, "z": 2.3, "depth": 1, "name": "bread 0"}]], "cast": {"jesus": {"kind": "jesus", "x": 1}}}]
        good = shot("a", 0.0, scene, [[0, 3, 8], [0, 3, 7]], native=act({"do": "appear", "who": "bread", "at": 1.0},
                                                                        {"do": "gesture", "who": "jesus", "arm": 1.5},
                                                                        {"do": "light", "key": "exposure", "from": 0, "to": -1}))
        self.assertEqual(self.problems(good), [])
        bad = shot("a", 0.0, scene, [[0, 3, 8], [0, 3, 7]], native=act({"do": "explode", "who": "bread"}, {"do": "appear", "who": "fishes"},
                                                                       {"do": "light", "key": "disco"}, {"do": "gesture", "who": "bread"},
                                                                       {"do": "swap", "from": "jesus"}))
        found = "\n".join(self.problems(bad))
        for word in ("explode", "fishes", "disco", "cast members only", "needs 'to'"):
            self.assertIn(word, found)

    def test_short_shots_duplicate_ids_and_bad_overlay(self):
        found = "\n".join(self.problems(shot("a", 0.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]]),
                                        shot("a", 0.2, ["desert", {}], [[0, 4, 14], [0, 4, 12]], overlay="confetti")))
        self.assertIn("used twice", found)
        self.assertIn("confetti", found)
        found = "\n".join(self.problems(shot("a", 0.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]]), shot("b", 0.3, ["desert", {}], [[0, 4, 14], [0, 4, 12]])))
        self.assertIn("lasts only", found)

    def test_sound_names_are_checked(self):
        project = self.film(shot("a", 0.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]], sound={"bed": "disco", "mood": "techno", "sfx": [["laser", 1]]}),
                            score=[{"mood": "polka", "at": 0}], sfx=[{"name": "honk", "at": 1}])
        found = "\n".join(mixer.problems(project))
        for word in ("disco", "techno", "laser", "polka", "honk"):
            self.assertIn(word, found)

    def test_shots_are_ordered_and_fill_the_film(self):
        project = self.film(shot("b", 6.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]], trans=["dissolve", 1.0]),
                            shot("a", 0.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]]))
        first, second = project.shots()
        self.assertEqual((first["id"], second["id"]), ("a", "b"))
        self.assertAlmostEqual(first["length"] + second["length"], 12.0)
        self.assertEqual(first["frames"], int(round((6.0 + 1.0) * 30)) + 3)      # it keeps running under the dissolve


class SharedLayersTest(unittest.TestCase):
    """Shots of the same scene are rendered once, but only when no layer would have to be enlarged."""

    SCENE = ["desert", {"time": "day"}]

    def shots(self, *cams, **extra):
        film = {"slug": "s", "title": "S", "format": "wide", "duration": 6.0 * len(cams),
                "shots": [shot(f"s{i}", 6.0 * i, self.SCENE, cam, **extra) for i, cam in enumerate(cams)]}
        return project_from(film).shots()

    def test_nearby_cameras_share_one_render_that_covers_them_all(self):
        first, second, third = self.shots([[0, 3.4, 10], [0, 3.4, 9]], [[0.4, 3.4, 10], [0.6, 3.4, 9.3]], [[-0.4, 3.5, 10.4], [-0.4, 3.5, 9.6]])
        self.assertNotIn("plates", first)
        self.assertEqual((second["plates"], third["plates"]), ("s0", "s0"))
        self.assertEqual(len(first["plate_cams"]), 6)
        cover = direction.coverage(first["plate_cams"], "wide")
        self.assertLessEqual(cover["margin"], direction.SHARE_LIMIT)
        self.assertEqual(cover["dist"], 9)                       # rendered from the closest position: nothing is enlarged

    def test_a_close_up_and_a_wide_view_are_rendered_apart(self):
        close, wide = self.shots([[0, 3.2, 5], [0, 3.2, 4.5]], [[0, 4.4, 18], [0, 4.4, 16]])
        self.assertNotIn("plates", close)
        self.assertNotIn("plates", wide)
        self.assertEqual(len(close["plate_cams"]), 2)

    def test_different_light_or_scene_never_shares(self):
        film = {"slug": "s", "title": "S", "format": "wide", "duration": 18.0, "shots": [
            shot("a", 0.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]], state={"fire": 1.0}),
            shot("b", 6.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]], state={"fire": 0.2}),
            shot("c", 12.0, ["desert", {"time": "night"}], [[0, 3.4, 10], [0, 3.4, 9]], state={"fire": 1.0})]}
        self.assertEqual([spec.get("plates") for spec in project_from(film).shots()], [None, None, None])

    def test_camera_only_options_do_not_prevent_sharing(self):
        film = {"slug": "s", "title": "S", "format": "wide", "duration": 12.0, "shots": [
            shot("a", 0.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]], dof=[1.5, 0.3]),
            shot("b", 6.0, self.SCENE, [[0.5, 3.4, 10], [0.5, 3.4, 9]], trans=["dissolve", 1.0], ease="smooth", sound={"bed": "wind"})]}
        self.assertEqual(project_from(film).shots()[1]["plates"], "a")

    def test_native_shots_are_left_alone_and_hand_written_plates_widen_the_owner(self):
        film = {"slug": "s", "title": "S", "format": "wide", "duration": 18.0, "shots": [
            shot("a", 0.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]]),
            shot("n", 6.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]], native={"name": "hold"}),
            shot("b", 12.0, self.SCENE, [[3, 3.4, 14], [3, 3.4, 13]], plates="a")]}
        first, native, borrowed = project_from(film).shots()
        self.assertNotIn("plate_cams", native)
        self.assertEqual(borrowed["plates"], "a")
        self.assertIn([3.0, 3.4, 14.0], first["plate_cams"])

    def test_a_sheet_behind_the_lens_needs_no_render(self):
        self.assertIsNone(direction.coverage([[0, 3, 4.0], [0, 3, 3.6]], "wide", depth=-5.0))
        near = direction.coverage([[0, 3, 12.0], [0, 3, 4.0]], "wide", depth=-5.0)
        self.assertEqual(near["dist"], 12.0)                     # only the far position ever sees that sheet

    def test_stale_layers_are_noticed(self):
        project = project_from({"slug": "s", "title": "S", "format": "wide", "duration": 6.0,
                                "shots": [shot("a", 0.0, self.SCENE, [[0, 3.4, 10], [0, 3.4, 9]])]})
        owner = project.shots()[0]
        self.assertFalse(project.plates_current(owner))
        folder = project.work / "plates" / "a"
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(direction.json.dumps({"key": direction.plate_key(owner), "cams": owner["plate_cams"]}))
        self.assertTrue(project.plates_current(owner))
        before = project.cut_signature()
        changed = dict(owner, set=["desert", {"time": "night"}])
        self.assertFalse(project.plates_current(changed))
        self.assertFalse(project.plates_current(dict(owner, plate_cams=owner["plate_cams"] + [[2, 3.4, 10]])))
        self.assertEqual(before, project.cut_signature())


class ExamplesTest(unittest.TestCase):
    def test_example_short_is_valid_and_short(self):
        project = example("do_not_be_afraid_short")
        self.assertEqual(project.validate(CATALOG) + mixer.problems(project), [])
        self.assertEqual(project.size, (1080, 1920))
        self.assertEqual(len(project.shots()), 9)

    def test_shepherds_film_is_valid_and_every_phrase_is_in_its_script(self):
        project = example("shepherds_of_bethlehem")
        self.assertEqual(project.validate(CATALOG) + mixer.problems(project), [])
        ordered = project.shots()
        self.assertEqual(len(ordered), 149)
        self.assertEqual(sum(1 for spec in ordered if spec.get("native")), 7)
        self.assertEqual(project.size, (1920, 1080))

    def test_mix_plan_merges_neighbours_and_keeps_effects_inside_their_shot(self):
        project = project_from({"slug": "p", "title": "P", "format": "tall", "duration": 20.0, "shots": [
            shot("a", 0.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]], sound={"bed": "night", "mood": "peace", "sfx": [["bell", 1.0], ["bell", 99.0]]}),
            shot("b", 5.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]], sound={"bed": "night", "mood": "peace"}),
            shot("c", 10.0, ["desert", {}], [[0, 4, 14], [0, 4, 12]], sound={"bed": "wind", "mood": "glory"})]})
        heard = mixer.plan(project)
        self.assertEqual([(cue["mood"], cue["start"], cue["end"]) for cue in heard["cues"]], [("peace", 0.0, 10.0), ("glory", 10.0, 20.0)])
        self.assertEqual([(entry["bed"], entry["end"]) for entry in heard["beds"]], [("night", 10.0), ("wind", 20.0)])
        self.assertEqual([entry["at"] for entry in heard["effects"]], [1.0])


class NarrationTest(unittest.TestCase):
    def test_script_is_aligned_to_heard_words_and_pauses_are_measured(self):
        paragraphs = ["Peace be still.", "And the wind ceased."]
        heard, clock = [], 0.5
        for text in paragraphs:
            for word in text.split():
                heard.append({"w": word, "start": clock, "end": clock + 0.3})
                clock += 0.35
            clock += 1.0                                          # the narrator pauses for a second
        duration = clock
        rms = np.full(int(duration * 100), 0.0005)
        for item in heard:
            rms[int(item["start"] * 100):int(item["end"] * 100)] = 0.2
        heard[1]["w"] = "bee"                                     # one word misheard: still placed between its neighbours
        table = narration.align(paragraphs, heard, rms, duration)
        self.assertEqual(table["script_words"], 7)
        self.assertEqual(table["matched"], 6)
        first, second = table["paragraphs"]
        self.assertAlmostEqual(first["start"], 0.5, places=2)
        self.assertGreater(first["gap_after"], 0.8)
        self.assertTrue(first["end"] < first["cut_after"] < second["start"])
        starts = [start for _, _, start in table["words"]]
        self.assertEqual(starts, sorted(starts))

    def test_paragraphs_ignore_blank_lines(self):
        self.assertEqual(narration.paragraphs_of("One.\n\n  Two.  \n\n"), ["One.", "Two."])

    def test_sentences_keep_their_quotes_and_their_inner_pauses(self):
        self.assertEqual(narration.sentences_of('He said, "Do not be afraid." And they went with haste.'),
                         ['He said, "Do not be afraid."', "And they went with haste."])
        self.assertEqual(narration.sentences_of("And suddenly... the sky was full of light. Glory to God!"),
                         ["And suddenly... the sky was full of light.", "Glory to God!"])
        script = narration.narration_script(["One. Two.", "Three."], sentence_gap=0.3, paragraph_gap=0.7)
        self.assertEqual([(entry["id"], entry["pause_after"]) for entry in script["sentences"]],
                         [("p000s00", 0.3), ("p000s01", 0.7), ("p001s00", 0.7)])

    def test_quoted_speech_matches_however_gemini_writes_its_quotation_marks(self):
        from tools.ytbot import sentence_voice

        sentence = "Jesus said to the sea, \u201cPeace, be still.\u201d"
        for reply in ('Jesus said to the sea, "Peace, be still."',            # straightened
                      "Jesus said to the sea, Peace, be still.",              # dropped, as it is asked to
                      "Gemini said\n\u201cJesus said to the sea, \u201cPeace, be still.\u201d\u201d"):    # wrapped again
            self.assertEqual(sentence_voice.comparable(reply), sentence_voice.comparable(sentence), reply)
        self.assertNotEqual(sentence_voice.comparable("Jesus spoke to the sea."), sentence_voice.comparable(sentence))

    def recording_gemini(self, recorded, blocked=frozenset()):
        """Stands in for the two Gemini sessions: half a second of tone per sentence it is asked for."""
        from tools.ytbot import sentence_voice

        def generate(sentences, folder, tabs, profiles, pause):
            for sentence in ([] if blocked else sentences):
                recorded.append(sentence["id"])
                tone = np.sin(2 * np.pi * 140 * np.arange(sentence_voice.SR // 2) / sentence_voice.SR)
                sentence_voice.write_wav(folder / f"{sentence['id']}.wav", sentence_voice.SR, (tone * 9000).astype("<i2"))
                (folder / f"{sentence['id']}.txt").write_text(sentence["text"] + "\n", encoding="utf-8")
            return [], set(blocked)
        return generate

    def test_the_voice_is_recorded_sentence_by_sentence_and_only_what_is_new(self):
        from unittest.mock import patch

        from tools.ytbot import sentence_voice

        project = project_from({"slug": "voice-test", "title": "Voice", "format": "tall", "shots": []})
        script = project.path.with_name("script.txt")
        script.write_text("Peace. Be still.\nAnd the wind ceased.\n", encoding="utf-8")
        recorded = []
        with patch.object(sentence_voice, "generate", side_effect=self.recording_gemini(recorded)):
            audio = narration.read_aloud(project, script, log=lambda *_: None)
            self.assertEqual(recorded, ["p000s00", "p000s01", "p001s00"])
            rate, samples = sentence_voice.read_wav(audio)
            # 0.1 lead + three half-second takes + 0.32 + 0.6 + 0.6 of breath + 0.25 tail
            self.assertAlmostEqual(len(samples) / rate, 3.37, places=2)
            recorded.clear()
            script.write_text("In the boat, they woke him.\nPeace. Be still.\nAnd the wind ceased.\n", encoding="utf-8")
            narration.read_aloud(project, script, log=lambda *_: None)
        self.assertEqual(recorded, ["p000s00"])            # the three earlier takes moved with their words
        takes = sorted(path.stem for path in (project.work / "narration" / "voice").glob("*.wav"))
        self.assertEqual(takes, ["p000s00", "p001s00", "p001s01", "p002s00"])

    def test_a_robot_check_that_leaves_sentences_unrecorded_stops_before_timing(self):
        from unittest.mock import patch

        from tools.ytbot import sentence_voice

        project = project_from({"slug": "voice-blocked", "title": "Voice", "format": "wide", "shots": []})
        script = project.path.with_name("script.txt")
        script.write_text("Peace. Be still.\n", encoding="utf-8")
        with patch.object(sentence_voice, "generate", side_effect=self.recording_gemini([], blocked={"vocal"})):
            with self.assertRaisesRegex(RuntimeError, "robot check stopped vocal"):
                narration.read_aloud(project, script, log=lambda *_: None)
        self.assertFalse((project.work / "narration" / "narration.wav").exists())


class SoundTest(unittest.TestCase):
    def test_every_named_sound_is_finite_bounded_and_repeatable(self):
        for name in sound.EFFECTS:
            first, again = sound.effect(name, seed=2), sound.effect(name, seed=2)
            self.assertTrue(np.isfinite(first).all(), name)
            self.assertTrue(np.array_equal(first, again), name)
            self.assertAlmostEqual(float(np.abs(first).max()), sound.EFFECTS[name][1], places=3)
        for name in sound.BEDS:                                  # every bed has a generator (one short second of it)
            layer = sound._bed_layers(name, 1.0, 1)
            self.assertTrue(np.isfinite(layer).all(), name)
            self.assertTrue(0.0 < float(np.abs(layer).max()) < 0.9, name)
        loop = sound.bed("night", 1.5)
        self.assertEqual(loop.shape, (int(1.5 * sound.RATE), 2))
        with self.assertRaises(KeyError):
            sound.bed("disco", 1.0)

    def test_moods_have_the_asked_length_and_end_in_silence(self):
        for name in ("peace", "glory", "tension"):
            cue = sound.mood(name, 6.0, seed=1)
            self.assertEqual(cue.shape, (6 * sound.RATE, 2))
            self.assertTrue(np.isfinite(cue).all())
            self.assertLess(float(np.abs(cue[-200:]).max()), 0.01)
            self.assertGreater(float(np.abs(cue).max()), 0.05)
            self.assertTrue(np.array_equal(cue, sound.mood(name, 6.0, seed=1)))
        with self.assertRaises(KeyError):
            sound.mood("polka", 3.0)

    def test_noise_stays_in_its_band_and_loops(self):
        band = sound.noise(1.0, 400.0, 800.0, seed=3)
        spectrum = np.abs(np.fft.rfft(band))
        freqs = np.fft.rfftfreq(len(band), 1 / sound.RATE)
        inside = spectrum[(freqs > 350) & (freqs < 900)].sum()
        self.assertGreater(inside / spectrum.sum(), 0.9)
        jump = abs(float(band[0] - band[-1]))
        self.assertLess(jump, 4 * float(np.abs(np.diff(band)).max()))

    def test_music_ducks_under_the_voice(self):
        voice = np.zeros(4 * sound.RATE, dtype=np.float32)
        voice[sound.RATE:2 * sound.RATE] = 0.3 * np.sin(np.arange(sound.RATE) * 0.05)
        curve = sound.duck(voice)
        self.assertLess(float(curve[int(1.5 * sound.RATE)]), 0.4)
        self.assertAlmostEqual(float(curve[-1]), 1.0, places=2)

    def test_reverb_keeps_length_and_wav_round_trip(self):
        bus = np.zeros((sound.RATE, 2), dtype=np.float32)
        bus[100] = 0.5
        wet = sound.reverb(bus)
        self.assertEqual(wet.shape, bus.shape)
        self.assertGreater(float(np.abs(wet[2000:]).max()), 0.0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.wav"
            sound.write_wav(path, bus)
            self.assertEqual(sound.read_wav(path).shape, bus.shape)

    def test_the_library_ships_no_audio_files(self):
        found = [path.name for path in (ROOT / "tools" / "paper_film").rglob("*") if path.suffix.lower() in (".wav", ".mp3", ".ogg", ".flac", ".aac", ".m4a")]
        self.assertEqual(found, [])


class FinishTest(unittest.TestCase):
    def test_crop_is_forced_to_16_9(self):
        frame = np.zeros((1920, 1080, 3), dtype=np.uint8)
        cut = finish.crop_16_9(frame, (0.0, 0.2, 1.0, 0.8))
        self.assertAlmostEqual(cut.shape[1] / cut.shape[0], 16 / 9, places=1)
        wide = finish.crop_16_9(np.zeros((1080, 1920, 3), dtype=np.uint8), (0.1, 0.1, 0.9, 0.5))
        self.assertAlmostEqual(wide.shape[1] / wide.shape[0], 16 / 9, places=1)

    def test_grade_keeps_size_and_never_inverts_light(self):
        generator = np.random.default_rng(1)
        image = (generator.random((72, 128, 3)) * 255).astype(np.uint8)
        image[:36] //= 4
        for look in finish.LOOKS:
            out = finish.grade(image, look)
            self.assertEqual(out.shape, image.shape)
            self.assertLess(out[:36].mean(), out[36:].mean(), look)


class DocsTest(unittest.TestCase):
    def test_generated_guides_are_up_to_date(self):
        for name, text in docs.guides().items():
            on_disk = (docs.DOCS / name).read_text(encoding="utf-8")
            self.assertEqual(on_disk, text.rstrip() + "\n", f"docs/paper-film/{name} is stale: run python3 -m tools.paper_film docs")

    def test_hand_written_guides_point_at_real_things(self):
        text = "".join((docs.DOCS / name).read_text(encoding="utf-8") for name in ("README.md", "ART-DIRECTION.md", "THUMBNAILS.md", "NEW-ASSETS.md"))
        for name in re.findall(r"moment\(\"([a-z_0-9]+)\"", text):
            if name != "name":                       # the generic form shown in the guide
                self.assertTrue(name in moments.MOMENTS, f"the guides mention an unknown moment: {name}")
        for link in re.findall(r"\]\(([A-Z-]+\.md)\)", text):
            self.assertTrue((docs.DOCS / link).is_file(), link)

    def test_story_guide_lists_every_moment(self):
        guide = (docs.DOCS / "STORIES.md").read_text(encoding="utf-8")
        for name in moments.MOMENTS:
            self.assertIn(f"`{name}`", guide)


class MultiplaneTest(unittest.TestCase):
    def test_camera_at_the_plate_position_shows_the_plate_unchanged(self):
        try:
            import torch  # noqa: F401
        except ImportError:
            self.skipTest("torch is not installed")
        from types import SimpleNamespace

        from tools.paper_film import compose

        seen = compose.Shot.__new__(compose.Shot)
        seen.width, seen.height = 1080, 1920
        camera = {"x": 0.5, "z": 4.0, "dist": 12.0, "margin": 1.0, "width": 1080, "height": 1920}
        layer = SimpleNamespace(depth=3.0, phases=None, a=compose.torch.zeros((4, 1920, 1080)), camera=camera)
        theta, scale = seen._theta(layer, (0.5, 4.0, 12.0))
        self.assertAlmostEqual(scale, 1.0, places=6)
        self.assertTrue(np.allclose(theta[0].cpu().numpy(), [[1, 0, 0], [0, 1, 0]], atol=1e-5))
        _, closer = seen._theta(layer, (0.5, 4.0, 6.0))
        far_layer = SimpleNamespace(depth=30.0, phases=None, a=layer.a, camera=camera)
        _, far_closer = seen._theta(far_layer, (0.5, 4.0, 6.0))
        self.assertGreater(closer, far_closer)          # near sheets grow faster than far ones: that is the parallax
        self.assertGreater(far_closer, 1.0)
        self.assertAlmostEqual(compose.span({"ramp": [0.2, 0.6]}, 0.4, 0.0), 0.5)
        self.assertEqual(compose.span([2.0, 4.0], 0.5, 0.0), 3.0)
        self.assertEqual(compose.span(None, 0.5, 7.0), 7.0)
        self.assertTrue(math.isclose(compose.smooth(2.0), 1.0))


if __name__ == "__main__":
    unittest.main()
