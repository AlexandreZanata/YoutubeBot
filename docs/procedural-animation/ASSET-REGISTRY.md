# Asset registry

Objects and environments are **registered by name**; the engine never changes when one is added.

## Display lists

Assets return a `DisplayList` of `Shape` (path commands `M L Q C Z`, `stroke` and `fill` as palette
**roles**, `width` multiplier, `alpha`, `cap`, `dash`) and `Text`. No colors, no graphics library, no
scripts, no filters, no external references. This is the vocabulary a future SVG importer must
produce, and the one a native renderer will consume.

Display-list version 2 adds an elliptical `RadialGlow` with a palette role and opacity. The renderer supplies the falloff. Assets describe a halo without duplicating rings or including graphics code. Existing paths and text use the same drawing rules.

- **Objects**: body units, origin bottom-centre, `y` up, 1.0 = a standing character.
- **Environments**: frame pixels, `y` down, covering `x` in `[-2W, 3W]` so long camera follows never reveal an
  edge; each layer has a `parallax` factor (1.0 = moves with the stage).

Helpers: `Sketch` (`line`, `polyline`, `rect`, `circle`, `ellipse`, `blob`, `text`), `smooth_closed`
(Catmull-Rom blobs), `circle_cmds`/`ellipse_cmds`, `stable_hash` (seeding).

## Registering an object

```python
from procedural_animation.assets.registry import Param, Sketch, register_object

@register_object("crate", height=0.2, anchors={"top": (0, 0.18)}, weight=0.8,
                 params={"stacked": Param("bool", False)},
                 description="Wooden crate; weight 0.8 when carried.")
def crate(ctx):                      # ctx.params, ctx.label, ctx.rng (seeded), ctx.spec
    s = Sketch(bounds=(-0.12, 0, 0.12, 0.2))
    s.rect(-0.1, 0, 0.1, 0.18, fill="shade", width=1.1).line(-0.1, 0.09, 0.1, 0.09)
    return s
```

Import the module once (e.g. from `assets/__init__.py`) and it is available to validation, the AI prompt
and `catalog`. Every object accepts `size` (0.3-3). `anchors` such as `seat` make an object a sit target;
`weight` is the load a character feels when carrying it. Params are validated (`Param(kind, default,
min, max, choices)`); unknown params are errors.

## Built-in objects

`chair`, `bench` (seat anchors), `table`, `door` (`open`), `window` (`elevation`), `book` (`open`),
`clock` (`time`, `elevation`), `stone` (`label`, `tone`; weight 1), `box` (weight 0.6), `heart`
(`filled`), `tree` (`bare`), `lamp` (`lit`). The `technology` module adds detailed undersea-cable,
fiber-optic, ship, routing, repair, security and satellite diagrams.

## Built-in environments

`minimal`, `empty_landscape`, `room`, `office`, `forest`, `road`, `mountains`, `city`, most with a
`horizon` param (stage y of the horizon).

## Registering an environment

```python
@register_environment("desert", description="Dunes", params={"horizon": Param("float", 0.5, 0.3, 0.7)})
def desert(ctx):                     # EnvContext: width, height, unit, x0/x1/y0/y1, x_min/x_max, sx(), sy(), rng
    ground = Sketch(space="px")
    ground.rect(ctx.x_min, ctx.sy(0.5), ctx.x_max, ctx.height * 1.6, fill="ground", stroke=None)
    return [EnvLayer(ground.build(), 1.0)]
```

Size things in `ctx.unit` (px per body unit), never in frame fractions, so the environment composes in
every aspect ratio.

## Importing SVG and AI-generated assets (reserved)

Planned strictly as *conversion to display lists*: accept only `path`, basic shapes and `text`;
reject `<script>`, `<use>`, external `href`s, `style` url references, filters and animations; cap
point counts and coordinate ranges; hash and store the result in the registry. Nothing outside the
display-list vocabulary can reach the renderer. See Phase 5 in [ROADMAP](ROADMAP.md).

## Rules

- Be deterministic: seed only from `ctx.rng`.
- Respect the roles: `bg paper ink ink_soft accent shade highlight ground`.
- Do not mutate shared state; builders are cached by `(asset, params, label, seed key, unit)`.
- Add a test that the asset builds (`test_every_asset_builds_in_both_vocabularies` already covers all
  registered assets).
