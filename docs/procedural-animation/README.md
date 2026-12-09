# Procedural animation

A local framework that turns **narration + timestamps** into an animated 2D video:

```
story + narration + timestamps -> storyboard (JSON DSL) -> validated -> compiled timeline -> frames -> MP4
```

The AI is the *director*: it writes a declarative storyboard, never code. The DSL is the
*cinematic language*, the framework is the *studio*, the renderer draws the frames, and YoutubeBot
produces and distributes the videos. No video-generation model is involved: every frame is drawn
locally from vector primitives, so it is fast, deterministic, free to run and resumable.

First version: stickman characters, minimalist/dark ink styles, metaphor objects, 7 environments,
camera moves, transitions, deterministic planner, LLM-director hooks, chunked parallel rendering.

The optional [sacred component library](SACRED-LIBRARY.md) adds leaded-glass, engraving and cut-paper looks with reusable scene recipes.

## Quick start

```bash
pip install skia-python==144.1     # the only new dependency; validate/plan/compile work without it
python3 -m procedural_animation render \
  --storyboard procedural_animation/examples/the_weight_of_expectations.json \
  --audio narration.aac --subtitles narration.ass \
  --output demo.mp4 --width 1080 --height 1920 --fps 30
```

| Command | Purpose |
|---------|---------|
| `validate --storyboard X [--transcript T --audio A]` | check a storyboard, print every problem with its JSON path |
| `compile --storyboard X --output timeline.json` | absolute-time timeline (what the renderer reads) |
| `render --storyboard X --output out.mp4` | full render (parallel, cached, resumable) |
| `frame --storyboard X --time 12.5 --output f.png` | one frame, without rendering any other |
| `preview --storyboard X --output sheet.png [--subtitles captions.ass] [--safe-area]` | contact sheet; optionally burn captions and draw safe areas |
| `plan --transcript T --output board.json` | deterministic baseline director |
| `schema` / `catalog` | JSON Schema; actions, assets, styles, camera, easings |
| `benchmark [--quick]` | real rendering benchmarks |

Inside YoutubeBot the mode is `--visual-mode procedural --animation-style minimalist_ink` on
`faith-shorts`, `shorts` and `distribute-shorts`; see [INTEGRATION](INTEGRATION.md).

## Read next

| Document | For |
|----------|-----|
| [ARCHITECTURE](ARCHITECTURE.md) | modules, data flow, invariants |
| [DSL-SPECIFICATION](DSL-SPECIFICATION.md) | everything an AI needs to write a valid storyboard, with valid/invalid examples |
| [CHARACTER-SYSTEM](CHARACTER-SYSTEM.md), [ANIMATION-SYSTEM](ANIMATION-SYSTEM.md) | rig, gait, gestures, emotions, camera, transitions |
| [ASSET-REGISTRY](ASSET-REGISTRY.md), [STYLE-SYSTEM](STYLE-SYSTEM.md) | add objects/environments/styles without touching the engine |
| [RENDERING](RENDERING.md) | chunks, cache, resume, encoders, sync with the narration |
| [AI-DIRECTOR](AI-DIRECTOR.md) | planner, prompts, repair loop, chapters |
| [INTEGRATION](INTEGRATION.md) | YoutubeBot wiring, artifacts, policies |
| [BENCHMARKS](BENCHMARKS.md), [TESTING](TESTING.md) | measured numbers; how the behavior is verified |
| [ROADMAP](ROADMAP.md), [CONTRIBUTING](CONTRIBUTING.md) | ten phases; how to extend safely |

## Layout

```
procedural_animation/
  contracts/   Storyboard models (pydantic), action catalog, validation
  core/        keyframes, transforms, layout, scene (fold + evaluate), scene_graph, camera, timeline
  characters/  skeleton (FK), poses, expressions, stickman rig
  animations/  easing, locomotion (IK gait), gestures
  assets/      registry + objects + environments (renderer-neutral display lists)
  styles/      minimalist_ink.json, dark_ink.json (+ loader)
  director/    planner, prompts, llm, validator, compiler
  renderers/   skia_renderer, ffmpeg_encoder, base (Renderer protocol)
  pipeline.py  chunking, hashing, workers, resume, concat + mux
  examples/    the_weight_of_expectations.json
  benchmarks/  run.py
tests/test_procedural_*.py    (the repository gate discovers tests/)
```

The package has no import of `src/` or `tools/`: it can become an independent project (Phase 9).
