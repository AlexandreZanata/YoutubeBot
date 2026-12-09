# YoutubeBot integration

The framework is an **optional visual mode**. The default (`static`) and `ai-video` modes are untouched;
`ai-video` keeps its own contract and never sees `procedural`.

## Commands

```bash
# dry run: shows the plan, touches no browser, account or model
python3 -m tools.ytbot faith-shorts --channel vocal-pages --count 1 --visual-mode procedural --dry-run

python3 -m tools.ytbot faith-shorts --channel fallem-prince --count 2 --visual-mode procedural --animation-style dark_ink
python3 -m tools.ytbot shorts --channel vocal-pages --count 1 --visual-mode procedural --animation-style minimalist_ink
python3 -m tools.ytbot shorts --channel zaflas --count 1 --visual-mode procedural        # Brazilian Portuguese
python3 -m tools.ytbot distribute-shorts --count 6 --visual-mode procedural --animation-style minimalist_ink
```

- `faith-shorts` is the Shorts command of every English channel. `shorts --channel <non-Zaflas>` with
  `--visual-mode procedural` delegates to it, so the documented one-liner works; `shorts` without the
  procedural mode behaves exactly as before.
- `--animation-style` defaults to `dark_ink` for Fallem Prince, `sacred_engraving` for Whispers From
  Heaven and `minimalist_ink` for other channels. `--allow-illustrative` applies to documentary channels.
- Scheduling, upload, related-video linking, slots and end screens are unchanged and still need the real
  accounts. Nothing here uploads by itself; tests and the demo never do.

## What the mode replaces

Only the *visual* part of a Short. Script and narration still come from the existing engine (ChatGPT or
Gemini, per `--engine`). The generated background image is skipped (the animation is drawn locally); the
render step calls `tools/ytbot/procedural_visual.py::render_procedural_short`.

## Reused, not duplicated

| Need | Existing piece |
|------|----------------|
| audio length | `src.engine.audio_mixer.get_audio_duration` (correct for ADTS AAC) |
| transcript | `tools.ytbot.render.transcribe_narration` (cached faster-whisper, channel language) |
| captions | `src.engine.subtitle_generator.generate_ass_content` (gained a defaulted `margin_vertical`; callers unchanged) |
| loudness | `config.NARRATION_VOLUME` passed as `audio_volume` |
| encoding | the same NVENC-first, libx264 CRF 18 fallback policy |
| run directory, events | `logic.record_event`, per-topic run dir, `.local/` privacy |
| channel identity | `channels.get(slug)`: language, documentary list |
| cleanup | `cleanup.prune_run` also drops `procedural/chunks/` of scheduled runs |

## Run directory

```
<run>/
  narration.aac           existing (from the generation engine)
  transcript.json         Whisper segments with ids (cached per audio hash)
  visual_bible.json       style, characters, motifs
  storyboard.json         the director's output
  procedural.json         input key (audio, transcript, style, director, versions) for reuse
  compiled_timeline.json  absolute-time timeline
  narration.ass           captions in the style's subtitle area
  procedural/chunks/      chunk-NNNN-<hash>.mp4 (cache; pruned after scheduling)
  render_manifest.json    hashes, versions, encoder, timings, per-chunk status/errors
  video.mp4               final (pruned after scheduling, like every video)
  thumbnail.png           frame at 40% (only if absent; Zaflas Shorts upload a custom thumbnail)
```

A re-run with unchanged inputs reuses the storyboard and every chunk (no transcription, no drawing).
A failed chunk is recorded and the next run redoes only it. Never retry an uncertain upload because of a
render problem: the render is local and idempotent, the upload keeps its own fences.

## Reviewed sacred Shorts

Use one exact `--start-index` from the named channel's queue for each Short. New Whispers From Heaven
Shorts use `sacred_engraving` or `paper_dawn`. Their story palette is stored in the storyboard and
compiled timeline with the original look. Existing reviewed glass runs keep their original style
for recovery. Keep the same index and look in each command. Set `SHORT_INDEX` to an available,
approved queue item before running the staged commands.

```bash
python3 -m tools.ytbot faith-shorts --channel whispers-from-heaven --count 1 --engine gemini \
  --visual-mode procedural --animation-style sacred_engraving --start-index "$SHORT_INDEX" --prepare-only --export-dir "$HOME/Downloads"

python3 -m tools.ytbot faith-shorts --channel whispers-from-heaven --count 1 \
  --visual-mode procedural --animation-style sacred_engraving --start-index "$SHORT_INDEX" --schedule-prepared
```

`--capture-only` can run first to save the script and AAC with the existing engine. A reservation keeps
the exact topic out of ordinary batch selection while the staged commands can resume it. Preparation
checks speech against the script with the same transcript it uses for captions and rejects clear
mismatches. It checks the media locally and exports it alongside a labeled contact sheet sampled
inside the transitions. Exports use the first available filename suffix. Review the final copies and
check the spoken passage before starting scheduling.

`--schedule-prepared` checks the hashes of the same exported files, verifies the Studio channel ID,
and reads occupied Shorts slots. It reserves a distinct published long video, saves the drafted metadata
through the Studio wizard, and verifies the scheduled slot before applying the related video in the edit page.
The slot must be in the channel's Shorts grid at least 12 hours ahead. `procedural-submission.json` keeps
the submission state and target. A known draft can be scheduled without another upload. A confirmed schedule
can resume details and related-video work. An unconfirmed upload stays fenced, and an unconfirmed schedule
only gets a read-only check against its recorded slot. Incidents go to `.local/ytbot/incidents.log`.

## Policies enforced in code

- **Language**: Zaflas is Brazilian Portuguese. An English transcript raises before audio-dependent work
  continues (`chat.is_brazilian_portuguese`); planner labels use the `pt` lexicon. Every other channel is
  English. The operator's interface language never changes content language.
- **Authenticity**: `sepia-atlas` and `bathylora` are refused unless `--allow-illustrative`; then
  `metadata.json` gets `illustrative_reconstruction: true`, the description an "illustrative animation"
  line and the storyboard `meta.illustrative`. `distribute-shorts` never sends them to the procedural mode.
  Never reuse Sepia Atlas or Bathylora aesthetics for other channels.
- **Narration**: never sped up or altered in length; copied untouched at unity gain, otherwise only the
  existing volume gain is applied.
- **Duration is a target, not a gate**: the video is exactly as long as the narration; nothing is remade
  because of length.
- **Privacy**: no credentials, cookies or account data are read; the optional LLM callable is injected by the
  caller and receives only the narration text and the visual bible.

## Optional LLM director

`render_procedural_short(..., complete=callable)` uses `LLMDirector` (validated, repaired, with the planner as
fallback). The default is the deterministic planner: no network, no cost. Wiring a browser-based or local
model is the caller's choice; see [AI-DIRECTOR](AI-DIRECTOR.md).

## Demo

`python3 scripts/procedural_demo.py` renders "The Weight of Other People's Expectations" in 9:16 and 16:9
into `.local/procedural-animation/demo/` using only local resources: an `espeak-ng` fixture voice,
faster-whisper timestamps from the existing path (fallback: the storyboard's embedded timestamps) and the
existing caption generator. The espeak voice is a robotic stand-in; production Shorts use the channels' real
narration.

## Dependencies

`skia-python==144.1` (in `requirements-desktop.txt`; wheel for CPython 3.12 manylinux). Everything else
(numpy, Pillow, pydantic, psutil, ffmpeg) is already required by the project. The framework imports Skia
only in the renderer; tests that draw skip cleanly without it.

## Religion channels (owner decision 2026-12-09)

The religion channels — the word of reflection, Whispers From Heaven and Story & Prayer —
**interleave** formats: animated biblical-story Shorts from this sacred library
(`illuminated_glass` for reflection/Story & Prayer, `sacred_engraving`/`paper_dawn` for
Whispers) alternate with static-image Shorts with burned-in subtitles. `faith-shorts`
applies this by default for those channels (`_topic_mode`); an explicit
`--visual-mode static|all-procedural` overrides it. The reflection publishes four Shorts
per day (08:00, 12:00, 17:00, 21:00 America/Cuiaba).
