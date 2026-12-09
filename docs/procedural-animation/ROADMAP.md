# Roadmap

Phase 1 is implemented and verified. Phases 2-10 are plans: nothing below them exists yet unless the
text says "already in v1".

Legend: complexity S/M/L/XL; priority P0 (next) .. P3 (later). "Depends on" lists earlier phases.

---

## Phase 1 - Foundation (done)

| | |
|---|---|
| **Objectives** | A working local pipeline: narration + timestamps -> storyboard -> MP4, with persistent stickman characters, a validated DSL, procedural objects/environments, camera, transitions, a deterministic director, an LLM-director hook, parallel cached rendering and the optional YoutubeBot mode. |
| **Components** | `contracts/`, `core/`, `characters/`, `animations/`, `assets/`, `styles/`, `director/`, `renderers/`, `pipeline.py`, `tools/ytbot/procedural_visual.py`, tests, demo, benchmarks, docs. |
| **Dependencies** | skia-python, FFmpeg, pydantic, numpy (all but skia already in the project). |
| **Decisions** | Declarative DSL (no generated code); frames are pure functions of time; display lists decouple content from Skia; chunk cache keyed by content hash; stage coordinates + body units + per-aspect composition; planner and LLM share one validator; Skia picture replay for static content. |
| **Risks** | Skia-python memory-safety quirks (one found and fixed); stickman identity is generic; Python overhead for many characters. |
| **Complexity / priority** | L / done |
| **Acceptance** | Valid DSL documented; characters walk/run/sit/point/wave/carry; MP4 rendered locally in 9:16 and 16:9; Shorts run with the optional mode; documented benchmarks; full test gate green. Met. |
| **Tests** | Contract, core, director, render, integration suites (see [TESTING](TESTING.md)). |
| **Bottlenecks** | Per-frame Python drawing of characters; FFmpeg pipe at 1080p; NVENC session limits. |
| **Depends on** | - |

## Phase 2 - Character Engine

| | |
|---|---|
| **Objectives** | Advanced skeletal animation: IK for hands and feet (reach, lean on objects, touch the floor), richer gait variety (limp, tired, sneak), full-body gestures, multi-character interactions (hand-over, follow, face-to-face), proportion presets and custom characters (stick, bean, chunky), lip-flap tied to word timestamps. |
| **Components** | `characters/ik.py`, pose library with named clips and blend trees, `interactions` actions (`hand_over`, `look_at`, `face`, `hug`), character definitions as data (`characters/*.json`), word-timestamp ingestion for lip sync and beat-synced gestures. |
| **Dependencies** | Phase 1; word-level timestamps from faster-whisper (`word_timestamps=True`). |
| **Decisions** | Keep poses as angle vectors so blends stay linear; make rigs data-driven so a new character needs no code; interactions are *actions with two targets*, resolved in the fold (compile time). |
| **Risks** | Combinatorial pose blending artefacts; IK instability near full extension; two-character foot/occlusion ordering. |
| **Complexity / priority** | L / P1 |
| **Acceptance** | Two characters hand an object to each other with no interpenetration; 5 gait variants with measured foot slide below the Phase 1 threshold; a custom rig loaded from JSON renders in all styles; captions' words align with mouth/gesture beats within one frame. |
| **Tests** | Property tests (bone length, joint limits), slide metric per gait, golden contact sheets compared by SSIM, validation of interaction state machines. |
| **Bottlenecks** | Python drawing cost per character: add a native pose-to-path batch or draw characters through cached pictures per pose bucket. |
| **Depends on** | 1 |

## Phase 3 - Procedural Worlds

| | |
|---|---|
| **Objectives** | Generated environments with depth: dynamic skies and weather, particles (dust, rain, snow, embers), light and shadow direction, 2.5D layers with true parallax and depth-of-field feel, scene composition helpers (rule of thirds, leading lines), props placed by constraint rather than by hand. |
| **Components** | `assets/worlds/` generators, particle system (seeded, time-indexed so frames stay pure), light model feeding shadows, layer depth in `EnvLayer`, `style.effects.intensity`, a composer that proposes entity positions from the layout. |
| **Dependencies** | Phase 1 display lists; style `effects`. |
| **Decisions** | Particles are *functions of time and seed*, never simulated; environment layers become depth-sorted with entities; effects are style-intensity scaled, off for authenticity-sensitive channels. |
| **Risks** | Visual noise that hurts caption legibility; render-time growth from alpha-heavy layers. |
| **Complexity / priority** | L / P2 |
| **Acceptance** | Five worlds with parallax and weather at <= 1.3x the Phase 1 per-frame cost; captions stay legible (contrast check on the subtitle area); identical output for identical seeds. |
| **Tests** | Purity/determinism of particle frames, subtitle-area contrast metric, benchmark regression gate. |
| **Bottlenecks** | Full-frame alpha compositing; many small shapes. Cache static layers as pictures; draw particles in one batch (`drawPoints`/atlas). |
| **Depends on** | 1 (2 for characters interacting with weather) |

## Phase 4 - AI Cinematic Director

| | |
|---|---|
| **Objectives** | Higher-quality, consistent direction: semantic scene splitting from meaning (not just punctuation), long-range continuity memory, metaphor selection from a catalogue, automatic storyboard review (a second pass critiques pacing, repetition, framing), shot selection (wide/medium/close) driven by emotion and caption length, A/B variants scored by rules. |
| **Components** | `director/review.py` (rule-based critic + optional model critic), `director/memory.py` (motifs, per-channel visual bible persistence), shot library with camera recipes, metaphor catalogue per channel (English/Portuguese), scoring of storyboards (variety, rhythm, readability). |
| **Dependencies** | Phase 1 director and validator; a local or hosted model provided by the owner (never mandatory). |
| **Decisions** | The model remains a *data producer*; the critic returns validator-style issues so the repair loop is reused; every automatic edit is logged in the storyboard `meta`. |
| **Risks** | Model cost/latency for long videos; repetitive metaphors; language drift (Zaflas must stay pt-BR). |
| **Complexity / priority** | L / P1 |
| **Acceptance** | On 20 reference narrations the reviewed storyboards have no repeated beat more than twice in a row, a camera change at least every 6 s, valid on first or second repair, with the deterministic fallback never needed by the owner's default model. |
| **Tests** | Rule-critic unit tests, fake-model repair simulations, language-lock tests, golden storyboards for reference narrations. |
| **Bottlenecks** | LLM latency per chapter; mitigate with chapter parallelism (bounded) and caching by narration hash. |
| **Depends on** | 1 (benefits from 2 and 3) |

## Phase 5 - Generative Assets

| | |
|---|---|
| **Objectives** | AI-generated vector objects and safe SVG import with deduplication and reuse across videos. |
| **Components** | `assets/svg_import.py` (strict parser -> display lists), asset hashing and a persistent library under `.local/`, a generation prompt that yields SVG or display-list JSON, similarity-based deduplication, per-asset provenance and licence fields. |
| **Dependencies** | Phase 1 registry; Phase 4 for model access. |
| **Decisions** | Only `path`, basic shapes and text survive import; scripts, `<use>`, external references, filters, huge coordinates and point-count bombs are rejected; imported assets are frozen by content hash; AI assets are drawings, never evidence. |
| **Risks** | Malicious or malformed SVG; style inconsistency; licensing of imported art. |
| **Complexity / priority** | M / P2 |
| **Acceptance** | A corpus of hostile SVGs (script, external image, XXE, deep nesting, 10^6 points) is rejected with clear errors; 50 generated objects render in both styles; duplicates collapse by hash. |
| **Tests** | Fuzz/hostile corpus, round-trip display-list equality, registry determinism. |
| **Bottlenecks** | Parsing large paths; cap and simplify. |
| **Depends on** | 1 (4 for generation) |

## Phase 6 - Visual Styles

Implemented for sacred illustration: three material treatments, a data catalog of original components, time-based motion presets, validated recipes and an automatically generated gallery. See [SACRED-LIBRARY](SACRED-LIBRARY.md). Broader character systems, native renderer parity and independent small-model evaluation remain open.

| | |
|---|---|
| **Objectives** | More looks and character systems: whiteboard (progressive hand-drawn reveal with a marker), doodle, flat vector cartoons, cinematic silhouettes, biblical illustrative styles for the faith channels, educational diagrams (labels, arrows, charts). |
| **Components** | New style JSONs, `draw_on` upgraded with a hand/marker follower, text-reveal and arrow primitives, silhouette fill mode, a style test harness (contact sheets). |
| **Dependencies** | Phases 1-2 (characters), Phase 3 for lighting-heavy styles. |
| **Decisions** | Styles stay data; anything needing new drawing ops extends the display-list vocabulary behind a version flag. |
| **Risks** | Channel identity conflicts (never reuse another channel's identity or documentary aesthetics); legibility. |
| **Complexity / priority** | M / P2 |
| **Acceptance** | 4 new styles pass the composition and caption-contrast checks in 9:16 and 16:9 and are chosen per channel by configuration only. |
| **Tests** | Style schema tests, contrast checks, golden frames. |
| **Bottlenecks** | Whiteboard hand compositing; solve with per-stroke clip masks. |
| **Depends on** | 1 (2, 3 optional) |

## Phase 7 - Native Rendering

| | |
|---|---|
| **Objectives** | A Rust renderer (tiny-skia first, Vello/wgpu evaluated) consuming `compiled_timeline.json` and the same display lists, multithreaded, optionally GPU-accelerated, with frames piped straight to FFmpeg or NVENC. |
| **Components** | `native/` crate: timeline loader, scene evaluator port (fold stays in Python), path rasteriser, encoder pipe, parity harness against the Skia renderer. |
| **Dependencies** | Stable display-list and timeline formats (Phase 1 provides both); benchmarks as the decision basis. |
| **Decisions** | Port only evaluation of resolved channels (no DSL parsing in Rust); keep Python as the compiler; ship the native renderer behind `Renderer` so it is a drop-in. Go only if the profile says Python/Skia is the bottleneck. |
| **Risks** | Parity drift; duplicated animation semantics; build/distribution burden. |
| **Complexity / priority** | XL / P3 (revisit when 30-minute renders exceed targets or CPU cost matters) |
| **Acceptance** | Pixel parity within a tolerance on the golden set; >= 3x frames/s per core in the profile; identical chunk keys semantics. |
| **Tests** | Golden-frame parity (per-pixel and SSIM), property tests on interpolation, benchmark gate. |
| **Bottlenecks** | Text shaping/fonts, anti-aliasing differences, GPU readback. |
| **Depends on** | 1 (benefits from 3, 6) |

## Phase 8 - Production Scale

| | |
|---|---|
| **Objectives** | A render queue with workers, shared cache and recovery for bulk production (many videos per day across channels). |
| **Components** | Job queue (SQLite or the existing service jobs), worker pool with leases and heartbeats, a content-addressed shared chunk cache (local disk first, object storage later), priority and concurrency limits aware of NVENC sessions, metrics. |
| **Dependencies** | `tools/ytbot/service_jobs.py` fences and resource units; chunk keys from Phase 1. |
| **Decisions** | Chunks are the unit of distribution (already idempotent and hash-named); never touch accounts or uploads from workers; keep operations fenced as the service contract requires. |
| **Risks** | Duplicated work, orphaned chunks, disk growth. |
| **Complexity / priority** | M / P2 |
| **Acceptance** | 20 Shorts rendered across 4 workers with no duplicated chunk, kill -9 of a worker mid-render recovers without re-rendering finished chunks, cache hit rate reported. |
| **Tests** | Fault injection (kill, disk full), concurrency tests with leases, idempotency of repeated submissions. |
| **Bottlenecks** | Disk throughput for chunk files; NVENC concurrency. |
| **Depends on** | 1 (7 optional) |

## Phase 9 - Independent Framework

| | |
|---|---|
| **Objectives** | Ship `procedural_animation` as a standalone open-source project with a public CLI, Python API, docs and a plugin system. |
| **Components** | Own repository and `pyproject`, semantic versioning with schema compatibility policy, entry-point plugins (assets, styles, rigs, directors), API reference, example gallery, CI matrix (with and without skia/ffmpeg), licence review. |
| **Dependencies** | Stabilised DSL after Phases 2-6; YoutubeBot consumes it as a dependency. |
| **Decisions** | The framework already imports nothing from the bot; plugins are registered through entry points, never auto-executed from storyboards. |
| **Risks** | API churn; maintenance load; safety of third-party plugins. |
| **Complexity / priority** | M / P3 |
| **Acceptance** | `pip install` works from a clean environment; the bot's tests pass against the published package; a sample plugin adds an object and a style without touching core. |
| **Tests** | Packaging tests, plugin loading tests, compatibility tests per schema version. |
| **Bottlenecks** | None technical; documentation quality. |
| **Depends on** | 1-6 stable |

## Phase 10 - Visual Studio

| | |
|---|---|
| **Objectives** | An editor: storyboard editing, real-time preview, timeline and keyframe views, character editor, manual correction of AI scenes. |
| **Components** | A desktop app (the existing Rust + Slint manager is a candidate host) or a Qt panel; a preview server rendering single frames (`frame` is already a primitive) with a local frame cache; timeline widget over `CompiledTimeline`; diff-based storyboard edits with validation live. |
| **Dependencies** | Random-access frames (Phase 1), native renderer for responsiveness (Phase 7), stable schema (Phase 9). |
| **Decisions** | The editor edits the DSL, never a private format; manual edits are patches on the AI's storyboard so regeneration can preserve them. |
| **Risks** | UI scope; keeping validation latency under 50 ms; preview/export parity. |
| **Complexity / priority** | XL / P3 |
| **Acceptance** | Scrubbing the timeline shows frames at >= 15 fps for a 60 s Short; a manual fix survives re-planning of other scenes; export equals preview. |
| **Tests** | UI-less model tests for patch/diff/validate, screenshot tests for the widgets, parity test preview vs export. |
| **Bottlenecks** | Python frame latency (solved by Phase 7), undo history size. |
| **Depends on** | 1, 7, 9 |

---

## Suggested order

P0 now: broaden the lexicon/templates and put the LLM director behind a channel-level opt-in (Phase 4 core),
and the word-timestamp work for Phase 2. Then Phase 2 (characters people care about), Phase 8 when volume
requires it, Phases 3/5/6 for variety, Phase 7 only if profiling demands it, 9 and 10 once the DSL settles.

## Pending in Phase 1 (honest list)

- The LLM director is implemented and tested with doubles, but no live model is wired by default.
- No lip sync or word-level gestures yet (segment-level only).
- One rig (stickman); environments are flat vector, no particles or lighting.
- Long videos reuse the same procedural beats, which can look repetitive beyond ~10 minutes.
- Windows/macOS are untested; the project targets Linux.
