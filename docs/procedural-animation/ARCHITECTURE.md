# Architecture

## Data flow

```
 transcript.json ──┐                       ┌─ style (JSON)
 (Whisper segments)│                       │
                   v                       v
 DeterministicPlanner / LLMDirector ──> storyboard.json ──> validate ──> compile
                                            (DSL v1.0)      (contracts)  (director/compiler)
                                                                              │
                                                                  compiled_timeline.json
                                                                              │
                                  chunk plan (scene cuts, frame-aligned) <────┘
                                                │
                       worker processes: SkiaRenderer ──raw BGRA pipe──> ffmpeg ──> chunk-NNNN-<hash>.mp4
                                                │
                              concat (stream copy) + narration mux ──> video.mp4 + render_manifest.json
```

## Modules and contracts

| Module | Owns | Must not |
|--------|------|----------|
| `contracts/` | the DSL models, the action catalog, every pre-render check | import rendering code |
| `core/scene.py` | action *semantics*: `fold_scene` (compile time) and `SceneRuntime.evaluate` (run time) | know pixels |
| `core/scene_graph.py` | parents, attachments, facing, depth order, shadows -> `RenderNode` list | draw |
| `core/layout.py` | stage coordinates and body units -> pixels, per aspect ratio | depend on a renderer |
| `characters/`, `animations/` | skeleton FK, IK gait, gestures, expressions | import skia |
| `assets/` | objects/environments as display lists of paths and text | import skia |
| `renderers/skia_renderer.py` | the only module that imports skia | contain story logic |
| `pipeline.py` | chunking, hashing, parallelism, resume | change pixels |
| `director/` | turning narration into a storyboard, compiling it | render |

## Invariants (tests enforce them)

1. **A frame is a pure function of `(timeline, t, layout)`.** Any frame renders alone, in any order
   or process. `tests/test_procedural_core.py::test_state_at_a_time_never_depends_on_earlier_evaluations`
   and `test_procedural_render.py::test_a_frame_is_a_pure_function_of_time`.
2. **Determinism.** Same storyboard + seed + versions => same timeline fingerprint and same pixels.
   All randomness is `random.Random(stable_hash(...))`, never the global RNG or `hash()`.
3. **Explicit actions.** After `fold_scene` every action carries explicit `from`/`to`; the runtime
   never replays earlier actions to know where something is.
4. **Identity.** A character's bones come from its definition only; entities cannot change
   proportions. Bone lengths are constant in every pose.
5. **No slide.** Gait phase is `distance / stride`; a planted foot is stationary in the world.
6. **Audio is master.** Video duration = narration duration (+ at most one frame); the audio stream
   is copied untouched at unity gain.
7. **Renderer-neutral content.** Assets and characters emit display lists (`M L Q C Z` paths and
   text, palette *roles*, never colors). A Rust renderer reads the same lists.
8. **Contracts are single-sourced.** `contracts/animation.py::ACTIONS` drives validation, docs, the
   AI prompt and the catalog command.
9. **Persistent transition identity.** An entity id shared by adjacent scenes is evaluated once with
   interpolated state during a transition; only environment/exclusive entities crossfade.

## Coordinates

- **Stage** `[x, y]`: inside the style's *action area* for the output aspect. `x` 0..1 is one
  frame width (entities may travel to -0.4..2.4 with a follow camera), `y` ~0.72-0.9 is the floor.
  The same storyboard is *re-composed* for 16:9, 9:16 and 1:1; each aspect has its own action area,
  subtitle area and character height (see [STYLE-SYSTEM](STYLE-SYSTEM.md)). It is not a crop.
- **Body units**: 1.0 = a standing character; `y` up; origin on the floor under the character.
  Sizes of objects and distances of gaits use body units, so scale is consistent in every aspect.
- **Pixels**: only the renderer and `FrameLayout` see them.

## Time

Scenes reference narration segments by id; the compiler converts ids to seconds. Small gaps and
overlaps (<= 1.5 s) are snapped shut, the first scene starts at 0 and the last ends at the
narration length. Action times are relative to the scene start unless given as a segment reference.
A transition into scene *b* straddles `b.t0` (`[t0 - d/2, t0 + d/2]`), so both scenes are evaluated
slightly outside their own interval and hold their first/last state there.

## Extension points

New action (`contracts/animation.py` + `core/scene.py`), object/environment (`assets/`), style
(JSON), gait (`animations/locomotion.py`), renderer backend (`renderers/base.py`), director
(`director/`). See [CONTRIBUTING](CONTRIBUTING.md).
