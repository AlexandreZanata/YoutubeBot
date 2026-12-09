# Testing

Tests are `unittest` (the repository gate runs `python3 -m unittest discover -s tests/`) and live in
`tests/test_procedural_*.py` with fixtures in `tests/procedural_support.py`. They are offline: no model,
account, browser or network. Rendering tests need `skia-python` and `ffmpeg` and skip cleanly without them.

| File | Covers |
|------|--------|
| `test_procedural_contract.py` | schema, references, time ranges, conflicts, posture/ownership state machines, limits, invalid inputs, the prompt example staying valid |
| `test_procedural_core.py` | easing, keyframes, transforms, layout/aspect composition, camera, skeleton FK and ground contact, **no foot slide**, bone lengths constant (identity), assets, compile determinism, continuity between scenes, random-access evaluation, load/attachment, scene graph order |
| `test_procedural_director.py` | planner beats and timing from real segments, determinism, PT labels, 30-minute stories stay small, LLM director: valid / repaired / garbage / failing, chapters, language check, prompt completeness |
| `test_procedural_render.py` | chunk planning and cache keys, **a frame is a pure function of time**, every aspect ratio, **memory-safety regression**, MP4 duration = narration, frame grid at 12/15/30 internal fps, audio copied untouched, no PNG files, parallel = serial chunks, cache reuse, one-scene edit re-renders only its chunks, **failed chunk recovery**, subtitles burned only where present, encoder fallback, headless CLI |
| `test_procedural_integration.py` | channel policies (documentary, language), metadata disclosure, CLI choices (existing modes unchanged), `faith-shorts` dispatch without touching the ai-video settings, cleanup, a full offline `render_procedural_short` run with every artifact and resume |

## Running

```bash
python3 -m unittest tests.test_procedural_contract tests.test_procedural_core tests.test_procedural_director
python3 -m unittest tests.test_procedural_render tests.test_procedural_integration   # ~25 s, uses ffmpeg
npm run verify                                                                         # the full gate
```

## What is not covered (honestly)

- Live accounts, the real ChatGPT/Gemini narration and uploads: opt-in manual tests only, never CI.
- Visual quality is reviewed by eye on contact sheets (`preview`) and the demo; tests assert structure,
  determinism and timing, not aesthetics.
- Skia/NVENC/GPU specifics: tests use libx264 where determinism of the encoder matters and accept NVENC
  otherwise; the benchmarks record what ran.

## Writing a test for a new feature

1. Validation and fold semantics first (no rendering, milliseconds).
2. Evaluate at several times in a fresh and a warm runtime (purity).
3. One small render (`270x480`, `workers=1`, `encoder="libx264"`) only if pixels or timing matter.
4. Keep fixtures tiny; never commit media.
