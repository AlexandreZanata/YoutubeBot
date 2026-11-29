# When something is missing: new props, sets, actions, moments and sounds

First make sure it is really missing: search [CATALOG.md](CATALOG.md) and `python3 -m tools.paper_film moments
<word>`. Many things can be said with what exists (a `stream` is also a rope and a cord; a `cave` is also a
rock; `presence` is any light from above; a `column` is a pillar, a wall course or a tree trunk in silhouette).
If it is missing, add it to the library the same way everything else was made, so the next film has it too.

Everything in this page is checked by `python3 -m unittest tests.test_paper_film` and by the catalog render.

## How every prop was made

Every prop in the catalog was built by the same recipe (each one's own "how it was made" is written beside it in
CATALOG.md):

1. **Reduce the thing to two to five flat shapes** a child could cut from paper: a body, one or two parts in
   front of it, one behind. A jar is a body blob, two handle strokes and a band. Details that would not survive
   being cut with scissors are left out.
2. **Draw the shapes in local units with the base at z = 0 and the middle at x = 0**, facing right. A standing
   person is about 1.65 units tall; size the thing against that (a jar 0.7, a sheep 0.9, a door 2.0, a house 3).
3. **Give each shape a paper colour from the palette** (`stage.PALETTE` role names). Usually one main colour, one
   darker shade of it for the parts behind, one accent. Never invent a hex value in a prop.
4. **Stack the sheets**: each shape gets a small depth offset (0.00, 0.02, 0.04 ...; larger is nearer the
   camera) and a thickness (0.02 to 0.06 for bodies, 0.004 to 0.01 for marks). The stacking is what makes the
   soft paper shadows.
5. **No faces**, no lettering, no outlines.
6. **Things that shine** use glowing paper (`glow=1.0` to `2.6`) plus a soft `glow_card` behind them.
7. **Anything that will move on its own is its own sheet with its pivot at the hinge** (`origin=`), and is
   returned by name so actions can reach it (`"tomb.stone"`, `"chest.lid"`, `"tower.levels"`).

## Add a prop: worked example

Props live in `tools/paper_film/blender/` (`animals.py`, `objects.py`, `buildings.py`, `nature.py`, `light.py`,
`sky.py`, `story.py`). Put a new one in the file of its kind, or in `story.py`.

```python
from stage import asset, blob, empty, oval, paper, stroke

@asset("objects",                                     # category: decides the sheet it is shown on
       "A water skin (Hagar in the wilderness, new wine in new wineskins).",          # what it is, with Bible uses
       "Pear-shaped leather blob, a tied neck stroke and a carrying cord.",            # how it is cut
       {"scale": 1.6})                                # how large to show it on the catalog sheet
def waterskin(name, x, z, depth, scale=1.0, flip=1, roles=("leather", "wood_dark")):
    root = empty(name, x, z, depth, scale)            # the handle everything hangs on; base at (x, z)
    root.scale.x *= flip                              # flip=-1 mirrors it
    paper(name + " cord", [stroke([(-0.2, 0.75), (0.0, 1.0), (0.25, 0.7)], 0.03)], -0.01, roles[1], 0.008, parent=root)
    paper(name + " body", [blob([(-0.3, 0.0), (-0.36, 0.35), (-0.12, 0.7), (0.1, 0.72), (0.34, 0.35), (0.28, 0.0)], 5)],
          0.0, roles[0], 0.05, parent=root)
    paper(name + " neck", [stroke([(-0.1, 0.7), (0.08, 0.72)], 0.07)], 0.02, roles[1], 0.012, parent=root)
    return {"root": root}                             # always a dict with "root"; add named parts if any
```

Rules for the function:

- Signature starts `(name, x, z, depth, scale=1.0, ...)`. Options after that are keyword arguments with defaults.
- Shapes come from the helpers: `oval(x, z, rx, rz)`, `rect(x0, z0, x1, z1)`, `blob([...points...])` (a smooth
  closed curve), `stroke([...points...], width)` (a line with thickness), `curve([...])` (a smooth path to feed
  `stroke`), or a plain list of points for a polygon.
- `paper(name, [shapes], depth_offset, colour_role, thickness, parent=root, origin=(x, z), glow=0.0)`.
- Return `{"root": root, "part name": object, ...}`.

Then:

```bash
python3 -m tools.paper_film catalog --only assets --out .local/paper_film/catalog-check
```

Open the sheet `assets_<category>_<n>.png` in that folder and look at your prop beside its neighbours: is it
recognisable at a glance? the right size next to the others? only palette colours? Fix and repeat. When it is
right, rebuild everything (this also re-renders every moment and rewrites the guides, about fifteen minutes):

```bash
python3 -m tools.paper_film catalog
python3 -m unittest tests.test_paper_film
```

Commit the code together with the regenerated `tools/paper_film/catalog.json`, `docs/paper-film/*.md` and
`docs/paper-film/img/`.

## Add a person

A new kind is one line in `KINDS` of `blender/people.py`: `(robe, mantle, cloth or hair, band, beard, head
style, skin, size)`, all palette roles. Head styles: `cloth`, `veil`, `crown_veil`, `hair`, `crown`, `helmet`,
`turban`, `hood`. A new pose is one entry in `POSES` (the robe outline, the mantle outline, where the head sits
and the two arm angles); copy the nearest existing pose and change the numbers. Check both on the people sheets.

## Add a place

Sets live in `blender/sets.py`. Copy the set nearest to what you need (a `desert` for open land, a `room` for an
interior, a `sea` for water) and change it. A set must: call `_open(time, samples)` to get its sky, light and
theme colours; lay down far land, middle land and the floor as `ridge` sheets at decreasing depths; place its
fixed props; store what actions should reach in `ctx["name"]`; end with `_cast(ctx, cast, ground)`,
`_extras(ctx, extras)` and `_close(...)` exactly as the others do; and be registered with `@stage_set(summary,
{option: meaning}, {"camera": (x, z, distance), "variants": {...}})`. Add its ground height to `STAGE` in
`moments.py`. A set is ready when its catalog preview reads as the place in both a wide and a tall still:

```bash
python3 -m tools.paper_film catalog --only sets --out .local/paper_film/catalog-check
```

## Add an action verb

Verbs live in `blender/actions.py`. A verb is a function `(ctx, act, seconds, duration)` registered with
`@action(summary, {option: meaning}, [Bible moments it fits])`. It must only *add* to an object's place, size,
turn or colour through `shift`, `resize`, `rotate` (never assign them outright), so that it combines with other
verbs; it must show its starting state before `at` and hold its end state after `at + over`. Use
`progress(act, seconds, index)` for the eased 0-to-1 of each object.

## Add a moment

A moment is one `_add(...)` call in `tools/paper_film/moments.py`: name, group, title, Bible reference, the set
with its cast and extras (placed with the two helpers `P` for props and `W` for people, which know the ground
height of the set), a wide camera `(x, z, distance)`, the actions, the seconds it needs and its sound. Look at
it in both formats before keeping it:

```bash
python3 -m tools.paper_film catalog        # renders every moment; the new one appears in docs/paper-film/img/moments_*.jpg
```

Keep the event within 2.5 units either side of the camera's `x` so that it also fits a vertical Short.

## Add a sound

Sounds live in `tools/paper_film/sound.py` and are always computed: sums of sine waves with envelopes for
pitched sounds, `noise(seconds, low, high, seed)` shaped by envelopes for everything else. Add an effect as a
function returning a mono array and one line in `EFFECTS` (with its peak level and a description); a bed as a
branch in `_bed_layers` and a line in `BEDS`; a mood as an entry in `MOODS` (a five-note scale, a few chords as
MIDI notes, the seconds per chord, the melody instrument). Never load or embed an audio file, and never copy an
existing melody: that is what keeps every film free of third-party rights.

```bash
python3 -m tools.paper_film sounds --demo .local/paper_film/sound-demo     # listen to it
python3 -m tools.paper_film docs                                            # refresh SOUND.md
```
