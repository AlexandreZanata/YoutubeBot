# Animation system

Animation is **keyframes and interpolation over absolute time**. Nothing is simulated frame to frame.

## Pipeline from action to pixels

1. **Compile** (`director/compiler.py` + `core/scene.py::fold_scene`): actions are sorted by start time
   and made explicit. A running cursor per entity (position, rotation, scale, opacity, facing, sit,
   emotion, attachment) gives each action its `from`, and its `to` becomes the cursor. The final cursor
   is the next scene's `from_previous` state.
2. **Runtime** (`SceneRuntime`): explicit actions become `Channel`s of `Segment(t0, t1, v0, v1, ease)`.
   Sampling is a binary search plus one interpolation, so any `t` is O(log n).
3. **Evaluate**: `evaluate(t, layout)` returns an `EntityState` per entity (position, facing, gait
   phase, sit blend, load, gestures, expression, attachment mode).
4. **Scene graph** turns states into positioned nodes; the renderer draws them.

## Keyframes and easing

`core/keyframes.py`: `Key`, `Track` (piecewise, clamped at both ends), `Segment`, `Channel`. The
`keyframes` action builds one segment per key interval, so any property can follow an arbitrary
curve. Easings (`animations/easing.py`), all on clamped `[0,1]`:

| Name | Use |
|------|-----|
| `linear` | slow camera pushes, mechanical motion |
| `ease_in` | gravity: stones falling onto a back |
| `ease_out` | things settling, appear |
| `ease_in_out` | default for most moves |
| `ease_out_back` | small overshoot |
| `bounce_out` | stones set down on the floor |
| `trapezoid` | walking: constant speed, short acceleration/deceleration ramps |

## Supported animations

Movement (`move`, `walk`, `run`, `step`, `hesitate`), rotation, scale, opacity (`fade`, `appear`,
`disappear`), progressive line drawing (`draw_on` trims every stroke with the path's own length; fills
fade in last), skeletal movements and pose blends, emotions, attach/detach flights, acting gestures
(`point`, `inspect`, `operate`, `present`, `wave`), free keyframes, camera moves and scene transitions.

## Random access

A frame at `t` needs only the compiled scene and `t`. Idle breathing uses the absolute timeline time;
stroke "boil" uses a time bucket. This is why previews (`frame`), parallel chunks and resume work, and
why `test_state_at_a_time_never_depends_on_earlier_evaluations` exists.

## Camera (`core/camera.py`)

State `(pan_x, pan_y, zoom)` in stage units. Moves compose in time order. `follow` averages the target
position over a 0.35 s trailing window (smoothing without history) and applies from the first frame, so a
new scene starts already framed on the protagonist. `focus` eases toward an entity while zooming.
`camera_matrix(state, layout, parallax)` gives each environment layer its own factor: far layers pan
and zoom less. Pan limit 2.6 stage units; zoom 0.55-3.0.

## Transitions

A transition into scene *b* occupies `[b.t0 - d/2, b.t0 + d/2]`. `fade` cross-dissolves, `dip` fades the
old scene to the background colour and the new one in, `wipe_*` reveals along an organic ink edge,
`push_*` slides the scenes, `iris` opens a circle, and `match_cut` changes the environment while persistent
entities stay fixed. Shared entity ids are evaluated once with interpolated state, so the same character
or object is never drawn twice during a transition. A first scene with a non-`cut` transition fades in from
the background.

## Adding an action

1. Spec in `contracts/animation.py::ACTIONS` (targets, channel, required/optional params, defaults).
2. Fold semantics in `core/scene.py::fold_scene`; runtime channel in `SceneRuntime._ingest`.
3. Pose effect in `characters/stickman.py::compose_pose` (characters) or `scene_graph.py`.
4. Tests: validation, fold/continuity, a render check. The docs, schema and AI prompt update themselves
   from the catalog; add the row to the table in `DSL-SPECIFICATION.md`.
