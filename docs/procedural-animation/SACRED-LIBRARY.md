# Sacred component library

Sacred compositions are made from original local vector art. The same artwork can appear as leaded glass, etched ink or cut paper. Each look defines a palette, gradient, highlight, texture, motion intensity and caption area. The renderer uses the style’s palette roles with the silhouette, line work and accents defined by each component.

## Browse and preview

```sh
python3 -m procedural_animation library list
python3 -m procedural_animation library search lamparina
python3 -m procedural_animation library show oil_lamp
python3 -m procedural_animation library show prayer_in_silence
python3 -m procedural_animation library validate --storyboard procedural_animation/library/examples/widows_oil.json
python3 -m procedural_animation library gallery
```

The generated `procedural_animation/library/index.json` records IDs, English and Portuguese tags, valid parameters, anchors, sample placements, asset fingerprints and thumbnail locations. Gallery output goes to `.local/procedural-animation/sacred-library/` by default. Each look has a PNG contact sheet and a separate PNG thumbnail per component. `--output` chooses a different destination. Browse the catalog and validate storyboards without Skia. Gallery rendering uses the existing Skia and Pillow dependencies and the system’s DejaVu fonts.

## Add a component

1. Add an original entry to the relevant JSON file in `procedural_animation/library/art/`. Pick a stable lowercase ID with underscores, a useful English description and tags in both languages. Name anchors for parts that other components are likely to align with.
2. Draw in body units around the base point `(0, 0)`, with positive Y upwards. Set bounds to include the entire artwork. Reuse the layer order and palette roles documented in [Asset registry](ASSET-REGISTRY.md). The art data also supports ellipses, seeded grain and hatching, and optional short text on designated components. The registry expands these into the existing paths and text before rendering.
3. Use `size`, `mood`, `variant` and `color_role` for authored variation. A variant and seed must produce the same marks whenever the frame is rendered. Keep faces and details that read poorly on a phone out of silhouette components.
4. Run `python3 -m procedural_animation library index`, generate the gallery, and run `python3 -m unittest tests.test_sacred_library`. Inspect the thumbnail in each look and the component in both aspect ratios.

## Build a scene

The recipes in `procedural_animation/library/recipes.json` are ordered placements with named slots, layer depth, motion presets and a focal point. The composer checks every ID and parameter. The compiler records resolved layers and their asset fingerprints for rendering and cache invalidation. See the [small-model prompt and complete examples](AI-COMPOSER.md) for the exact fields and narration bindings.
