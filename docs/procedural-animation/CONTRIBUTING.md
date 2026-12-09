# Contributing

## Ground rules

- English in code, comments and docs; user-facing strings may be Portuguese.
- Keep the framework independent: no imports from `src/` or `tools/` inside `procedural_animation/`.
  YoutubeBot glue lives in `tools/ytbot/procedural_visual.py`.
- No generative models for rendering, no paid or networked dependency by default, no uploads in tests.
- Pixels must be deterministic: seed every random choice from `stable_hash`, never `hash()` or the global RNG.
- A frame must stay a pure function of `(timeline, t, layout)`. Do not add state that depends on earlier frames.
- Changing pixels? Bump `RENDERER_VERSION`. Changing the DSL? Bump `SCHEMA_VERSION` only for breaking changes
  and keep reading the old version; additions need no bump.
- Performance and reliability changes are documented (here, [RENDERING](RENDERING.md) or
  `docs/UPLOAD-RECOVERY.md`), covered by `npm run verify`, and shipped by branch + PR after CI.

## Recipes

| I want to... | Touch |
|--------------|-------|
| add an object or environment | `assets/objects.py` or `environments.py` ([ASSET-REGISTRY](ASSET-REGISTRY.md)); tests cover it automatically |
| add a sacred component or recipe | `library/art/` or `library/recipes.json`, then regenerate the index and gallery ([SACRED-LIBRARY](SACRED-LIBRARY.md)) |
| add a style | a JSON in `styles/` ([STYLE-SYSTEM](STYLE-SYSTEM.md)) + channel default |
| add an action | `contracts/animation.py`, `core/scene.py`, pose effect, tests, DSL table ([ANIMATION-SYSTEM](ANIMATION-SYSTEM.md)) |
| add an expression | `characters/expressions.py` (+ `EMOTIONS` in the catalog) |
| add a gait | `animations/locomotion.py` (`GAITS`, IK) and a foot-slide test |
| add a camera move | `core/camera.py`, `CAMERA_TYPES`, DSL table |
| add a transition | `TRANSITION_TYPES`, `SkiaRenderer._transition` |
| improve the planner | `director/planner.py` lexicons/templates; keep the 30-minute test green |
| swap the renderer | implement `renderers/base.py::Renderer`, register in `create_renderer` |

## Checklist before a PR

1. `python3 -m unittest tests.test_procedural_contract tests.test_procedural_core tests.test_procedural_director tests.test_procedural_render tests.test_procedural_integration`
2. `npm run verify` (compile gate includes `procedural_animation`).
3. Render the demo (`python3 scripts/procedural_demo.py`) and look at it in 9:16 and 16:9.
4. If speed could change, run `python3 -m procedural_animation benchmark --quick` and update [BENCHMARKS](BENCHMARKS.md) with
   the measured numbers and conditions. Never invent numbers.
5. Update the relevant document and, for new capabilities, `catalog` output is automatic.

## Style of change

Small modules with clear boundaries; behavioural tests rather than implementation tests; no abstraction
without a second user; fail loudly with a path and a reason (validation issues are the user interface of the
DSL).
