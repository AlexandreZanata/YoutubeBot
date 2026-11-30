"""Narrate a script sentence by sentence with Gemini read-aloud, in parallel tabs.

    python3 scripts/nine_dollar_popcorn/narrate_gemini.py RUN_DIR/narration.json
        [--profiles vocal,google-flow] [--tabs 2] [--pause 10] [--only s03,s07] [--assemble-only]

The engine is `tools/ytbot/sentence_voice.py`, shared with the paper films. Each sentence is sent
to Gemini on its own, with its delivery written into the text
(punctuation, pauses, emphasis), and the audio Gemini produces for "Ouvir" is taken straight
from the page as a file: nothing is recorded from the sound card, so several tabs can work at
once and every sentence is a clean take that can be regenerated alone. The takes are then
laid on one track with the pause each sentence asks for, and `timeline.json` records the exact
start and end of every sentence so the storyboard can be timed to the voice.

The voice is the Gemini read-aloud voice of the owner's signed-in session. It is never
time-stretched or pitch-shifted here: a take is only trimmed and placed.

Gemini runs in the owner's two signed-in Gemini sessions (`--profiles`: the `vocal` bot
profile and the Shorts engine's `google-flow` profile), which share the sentences so neither
carries the whole load. If Google shows its "unusual traffic" robot check on one of them, that
profile stops, its sentence goes to the other one, the takes already made are kept, and one
visible window opens on the stopped profile for the owner to clear by hand. This script never
answers that check and never retries past it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.ytbot.sentence_voice import (  # noqa: E402,F401  (re-exported for the kit and its tests)
    DEFAULT_PROFILES, SR, adopt_existing, assemble, check_voices, clean, fingerprint, generate, log, read_wav,
    same_voice, spoken_text, write_wav)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("script", type=Path, nargs="?", help="narration.json with the sentences")
    parser.add_argument("--tabs", type=int, default=2, help="Gemini tabs per profile (1 to 3)")
    parser.add_argument("--pause", type=float, default=10.0, help="seconds each tab waits between sentences")
    parser.add_argument("--profiles", default=DEFAULT_PROFILES,
                        help="comma-separated Gemini profiles that share the sentences (bot account ids or "
                             "google-flow); both of the owner's by default")
    parser.add_argument("--only", default="", help="comma-separated sentence ids to regenerate")
    parser.add_argument("--assemble-only", action="store_true", help="rebuild narration.wav from existing takes")
    parser.add_argument("--check-voice", action="store_true",
                        help="record one fixed line per profile and compare it with the approved voice, then exit")
    options = parser.parse_args()
    if options.check_voice:
        check_voices([name.strip() for name in options.profiles.split(",") if name.strip()])
        return
    if not options.script:
        parser.error("give the narration.json of the episode")
    script = json.loads(options.script.read_text(encoding="utf-8"))
    out_dir = options.script.parent
    folder = out_dir / "voice"
    folder.mkdir(exist_ok=True)
    wanted = {item for item in options.only.split(",") if item}
    adopt_existing(script, folder)
    for name in wanted:
        (folder / f"{name}.wav").unlink(missing_ok=True)
    todo = [s for s in script["sentences"]
            if (s["id"] in wanted) or (not wanted and not (folder / f"{s['id']}.wav").is_file())]
    if todo and not options.assemble_only:
        log(f"{len(todo)} sentence(s) in {min(options.tabs, len(todo))} tab(s)")
        profiles = [name.strip() for name in options.profiles.split(",") if name.strip()]
        failures, blocked = generate(todo, folder, max(1, min(3, options.tabs)), profiles, max(0.0, options.pause))
        left = [s["id"] for s in todo if not (folder / f"{s['id']}.wav").is_file()]
        if blocked:
            note = (f"Google's robot check stopped: {', '.join(sorted(blocked))}. A visible window is open on each "
                    "for the owner to clear by hand. ")
            if left:
                raise SystemExit(note + f"{len(left)} sentence(s) still have no audio; run the same command again "
                                        "after the owner closes the window(s).")
            log(note + "The other profile finished every sentence.")
        if failures:
            raise SystemExit(f"these sentences have no audio, run again with --only: {','.join(failures)}")
    result = assemble(script, folder, out_dir)
    log(f"narration.wav {result['duration']}s, {len(result['sentences'])} sentences -> {out_dir}")


if __name__ == "__main__":
    main()
