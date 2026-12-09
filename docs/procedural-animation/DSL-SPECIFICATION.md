# Storyboard DSL v1.0

Everything an AI agent needs to write a storyboard. No knowledge of the renderer is required.
Machine-readable forms: `python3 -m procedural_animation schema` (JSON Schema, also saved as
[storyboard.schema.json](storyboard.schema.json)) and `python3 -m procedural_animation catalog`
(actions, assets, styles, camera, easings, transitions).

Unknown fields are rejected, every reference is checked, and the report lists *all* problems with JSON
paths, so a model can repair its output in one round trip.

## Top level

```json
{
  "schema_version": "1.0",
  "title": "The Weight of Expectations",
  "seed": 42,
  "style": "minimalist_ink",
  "duration": 46.5,
  "characters": { "protagonist": { "type": "stickman", "appearance": { "body_scale": 1.0 } } },
  "narration": { "segments": [ { "id": "seg_001", "start": 0.0, "end": 3.58, "text": "..." } ] },
  "scenes": [ ... ],
  "meta": { "language": "en" }
}
```

| Field | Meaning |
|-------|---------|
| `schema_version` | must be `"1.0"` |
| `seed` | determinism: every procedural detail (stone shapes, trees, grain) derives from it |
| `style` | a name from `catalog.styles` (see [STYLE-SYSTEM](STYLE-SYSTEM.md)) |
| `duration` | optional; the narration length wins (`--audio`/`--audio-duration`) |
| `characters` | persistent identities. `appearance`: `body_scale` 0.5-1.8, `stroke_width` px (default: style), `head_scale` 0.8-1.35, `limb_length` 0.85-1.15; `outfit`: `none` or `engineer` |
| `narration.segments` | optional embedded timestamps; a transcript passed to the CLI/compiler takes precedence |
| `meta` | free string map (`language`, `channel`, `illustrative`...) |

Limits: 3000 scenes, 80 entities and 600 actions per scene, 30000 entities and 60000 actions in total.

## Time

- A scene gives either `"narration": {"segments": ["seg_003", "seg_004"]}` (start = first start,
  end = last end) **or** `start` + `end`, never both. Prefer segment ids: the compiler converts them
  to real seconds, so durations are never invented.
- A time value is a number or `{"segment": "seg_004", "edge": "start"|"end", "offset": 0.2}`.
- Action `start`/`end` numbers are **seconds from the scene start**; a segment reference is absolute.
  Give `duration` or `end`, not both. Missing duration uses the action's default.
- Actions may exceed their scene by at most 0.25 s. Scenes may leave gaps/overlaps <= 1.5 s (snapped).

## Scenes

```json
{ "id": "scene_002", "narration": {"segments": ["seg_002", "seg_003"]},
  "environment": "road", "camera_start": "continue",
  "transition": {"type": "fade", "duration": 0.5},
  "entities": [ ... ], "actions": [ ... ], "camera": [ ... ] }
```

`environment`: a name or `{"asset": "forest", "params": {"horizon": 0.5}}`. `camera_start` is
`"reset"` (default, old behavior) or `"continue"` (start from the previous scene's final camera).
`transition` describes how the scene **enters** (`cut`, `fade`, `dip`, `wipe_left`, `wipe_right`,
`push_left`, `push_right`, `iris`, `match_cut`; duration 0-2.5 s, clamped to half of the adjacent
scenes). `ease` is optional; `iris` accepts `at: [x, y]` or an entity id. Default: `cut` for the first
scene, `fade` 0.5 s otherwise.

## Sacred composition scenes

A scene can use the additive `composition` field with `illuminated_glass`, `sacred_engraving` or `paper_dawn`.
Use the regular narration, camera and transition fields, and leave `environment`, `entities` and `actions` empty.

```json
{
  "id": "light",
  "narration": {"segments": ["seg_001", "seg_002"]},
  "composition": {
    "recipe": "lamp_in_darkness",
    "focus": [0.44, 0.4],
    "slots": {"lamp": {"params": {"variant": 2}, "strength": 0.4}},
    "layers": [{"component": "dust", "x": 0.5, "y": 0.7, "scale": 0.5, "motion": "rise", "opacity": 0.25}]
  }
}
```

`slots` merges named placement fields and component parameters into a recipe. `layers` adds explicit placements,
or supplies the entire composition when the recipe is omitted. Each placement is ordered back to front. Its
`x`, `y` are frame fractions at the base and `scale` is a short-side fraction. `parallax`, `opacity` and `strength`
are normalized 0–1 values. `params`, `motion`, `seed`, `rotation` and `mirror` are optional. The full contract,
available IDs and few-shot boards are in [AI-COMPOSER](AI-COMPOSER.md) and the `library` command.

## Entities

| Field | Meaning |
|-------|---------|
| `id` | unique in the scene, `[A-Za-z0-9_-]`, max 48 |
| `character` / `asset` / `kind: "group"` | what it is (exactly one) |
| `position` | `[x, y]` stage coordinates of the floor point (required unless `from_previous`, `parent` or `attach`) |
| `rotation`, `scale`, `opacity`, `layer` (-10..10), `z` | transform and draw order (`layer`, then screen depth, then `z`) |
| `facing` | `left` / `right` |
| `emotion` | `neutral happy sad worried surprised tired relieved` |
| `params`, `label` | asset parameters (validated) and a word written on the object (<= 24 chars) |
| `parent` | id of a group/object: `position` then is an offset in body units and transforms compose |
| `attach` | `{"to": "hero", "point": "back"}`: starts attached (objects only) |
| `from_previous` | continue this entity from the previous scene (position, facing, posture, emotion, carried objects). Repeat `character`/`asset`/`label`. Fields you also give override the continued state |

Entities are **not** implicitly persistent: a scene lists what it shows. `from_previous` is the
continuity mechanism and fails validation if the previous scene lacks the entity.

## Actions

`{"target": "hero", "type": "walk", "to": [0.6, 0.78], "start": 0.4, "duration": 3}`

| Type | Targets | Params (required / optional) | Default duration |
|------|---------|------------------------------|------------------|
| `walk`, `run` | character | `to` / `ease` | 4.0 / 2.5 s |
| `step` | character | `to` / `ease` | 0.9 s |
| `hesitate` | character | - / `intensity` | 1.2 s |
| `turn` | character | `value`: `left`\|`right` | 0.3 |
| `sit` | character | - / `on` (chair/bench entity) | 1.4 |
| `stand` | character | - | 1.2 |
| `idle` | character | - | 1.0 |
| `look_down`, `look_up` | character | - / `hold`, `intensity` | 1.5 |
| `look_forward` | character | - | 0.5 |
| `point` | character | `at` (`[x,y]` or entity id) / `hold` | 1.5 |
| `inspect` | character | `at` / `hold` | 1.8 |
| `operate` | character | - / `hold` | 1.6 |
| `present` | character | `at` / `hold` | 1.8 |
| `wave` | character | - | 1.8 |
| `emotion` | character | `value` | 0.6 |
| `receive` | character | `object` / `point` (default `back`) | 0.9 |
| `carry` | character | `object` / `point` (default `hands`) | 0.9 |
| `put_down` | character | `object` / `to` | 0.9 |
| `move` | object, group | `to` / `ease` | 1.0 |
| `rotate`, `scale` | object, group (scale also character) | `value` | 1.0 |
| `fade` | any | `value` 0..1 | 0.6 |
| `appear`, `disappear` | any | - | 0.5 |
| `draw_on` | object | - | 1.2 |
| `param` | object | `name`, `value` / `ease` | 1.0 s |
| `keyframes` | any | `property` (`position rotation scale opacity`), `keys` `[{"t", "v", "ease"}]` (t relative to start) | by last key |

Attach points: `back`, `hands`, `hand_r`, `hand_l`, `head`. Easings: `linear ease_in ease_out ease_in_out
ease_out_back bounce_out trapezoid`. Walk/run default to `trapezoid` (constant speed with short ramps).

Semantics worth knowing:

- Actions in the same **channel** on one target must not overlap: `locomotion` (walk run turn sit
  stand), `head`, `arm` (point wave), `emotion`, `attach`, `position`, `rotation`, `scale`, `opacity`,
  `draw`. Different channels run together (walk + look_down + emotion).
- `sit` needs a standing character; `walk`/`run` need a standing one too (`stand` first). With `on`,
  the hips land on the chair/bench seat; without, on the ground.
- `receive` makes an object fall/fly to the anchor and stay attached; it adds *load* (the character
  leans, bends the knees and shortens its steps; the landing makes the body bounce). `put_down`
  releases it onto the floor. An object has one holder at a time.
- `look_*` gestures are transient (ease in, hold, ease out) unless `hold: true`; `look_forward` releases a hold.
- `appear` starts the entity invisible; `draw_on` starts it undrawn.
- `param` animates a declared numeric asset parameter (`door.open`, `clock.time`, `lamp.lit`, `size`,
  and other numeric parameters). Values are quantized to at most 48 steps per action so the renderer can
  reuse cached `skia.Picture` objects. `lamp.lit` accepts legacy booleans and numeric `0..1`.
- Characters move with `walk`/`run`/`step`, never `move`. Objects never walk.

## Camera

`"camera": {"type": "slow_zoom_in"}` or a list; moves compose in time order (a follow and a zoom may
run together). Default span is the whole scene. The camera **resets by default** at each scene start;
set `"camera_start": "continue"` to begin at the previous scene's final pan/zoom and ease into the new
moves. Keep `follow` on the protagonist whenever it has travelled.

| Type | Params | Default amount |
|------|--------|----------------|
| `static` | | |
| `pan_left/right/up/down` | `amount` (stage units) | 0.12 / 0.10 |
| `zoom_in`, `zoom_out`, `slow_zoom_in`, `slow_zoom_out` | `amount` (zoom factor change) | 0.28 / 0.12 |
| `follow` | `target`, `strength` 0..1 | 0.9 |
| `focus` | `target` or `at`, `amount` | 0.30 |
| `frame` | `targets` (entity id list), `amount` (padding) | 0.12 |

## Valid examples

Minimal:

```json
{ "characters": { "h": {} },
  "scenes": [ { "id": "a", "start": 0, "end": 6, "environment": "empty_landscape",
      "entities": [ { "id": "p", "character": "h", "position": [0.2, 0.78] } ],
      "actions": [ { "target": "p", "type": "walk", "to": [0.7, 0.78], "start": 0.5, "duration": 4 } ] } ] }
```

Burden and continuity (full version: `examples/the_weight_of_expectations.json`):

```json
{ "id": "scene_002", "narration": {"segments": ["seg_002", "seg_003"]}, "environment": "road",
  "entities": [ { "id": "hero", "character": "protagonist", "from_previous": true },
                { "id": "stone_1", "asset": "stone", "label": "successful", "position": [1.1, -0.3] } ],
  "actions": [ { "target": "hero", "type": "receive", "object": "stone_1", "point": "back", "start": 1.2, "duration": 0.9 },
               { "target": "hero", "type": "emotion", "value": "worried", "start": 2.3 } ],
  "camera": [ { "type": "follow", "target": "hero" }, { "type": "zoom_in", "amount": 0.16 } ] }
```

## Invalid examples and what the validator says

| Mistake | Report |
|---------|--------|
| `"character": "ghost"` not in `characters` | `unknown_character` at `scenes[0].entities[0].character` |
| `"type": "teleport"` | structural error listing the supported types |
| `walk` without `to` | `missing_param` |
| `wave` with `to` | `bad_param`: action 'wave' does not accept `to` |
| `walk` on a stone | `bad_target` |
| `walk` while sitting | `bad_state`: add a `stand` action |
| `walk` and `run` overlapping | `conflict` (same channel `locomotion`) |
| action lasting past its scene | `outside_scene` with the maximum safe duration |
| camera move lasting past its scene | `outside_scene` warning; compiler clamps it to the scene |
| `receive` of an object someone holds | `bad_state` |
| `sit` with `on` a stone | `no_seat` (use chair or bench) |
| `from_previous` without a previous entity | `no_previous_entity` |
| scene starts 4 s after the previous one ends | `scene_gap` |
| `narration` together with `start`/`end` | `ambiguous_time` |
| `schema_version: "9.9"` | `schema_version` |
| `"mood_ring": 3` on an entity | `extra_forbidden` |
| `params: {"size": 99}` | `bad_params` |
| keyframe times not increasing | `bad_keys` |
| group parents forming a cycle | `cycle` |

## Not in v1.0 (reserved)

Custom SVG imports, lip sync, free-form scripting, 3D, per-entity shaders. Unknown fields fail loudly
so the vocabulary can grow without ambiguity (see [ROADMAP](ROADMAP.md)).
