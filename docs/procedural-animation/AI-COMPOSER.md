# Compose sacred storyboards

Use the transcript and the library catalogue as inputs. A storyboard is one JSON object that names scene recipes and components. Each new story can reuse the same art at a different scale, depth, color role or motion.

## Cheat sheet

1. Pick `illuminated_glass` for illuminated pages and lamplight, `sacred_engraving` for etched lands or seas, or `paper_dawn` for layered silhouettes and open country. Keep `schema_version` at `1.0`.
2. Look up recipe and slot IDs with `library search` and `library show`. Group adjacent transcript segments into 3–4 shots. Put the segment IDs in `narration.segments` on each scene. For adjacent cuts across a pause, use `start` and `end` with `{"segment":"seg_004","edge":"start"}` for the boundary. The compiler resolves time from the supplied transcript.
3. Start with `composition: {"recipe":"lamp_in_darkness"}`. Override named slots under `slots`. For a shot from scratch, provide `composition.layers` with at least one `component`. Extra layers stack above the recipe and draw in order. Use `focus` to place the look's focal light.
4. A layer's `x` and `y` mark its base in frame fractions. `scale` is measured against the short side. A `parallax` of `0` stays screen-fixed and `1` follows the camera fully. Use `opacity`, `rotation` in degrees, `motion` and `strength` for restrained changes. Vary the marks with `seed` and `params.variant`, an integer from 0 through 15. `params` also accepts `size` (0.3–3), `mood` (`calm`, `solemn`, `radiant`) and `color_role` (a palette role). Label-bearing components accept short editorial text and keep `mirror` off.
5. Prefer `slow_zoom_in` around `0.08`, a gentle pan or a layer preset. Leave the lower band and right edge clear for the English burned-in captions. Use `fade` for a dissolve and `dip` for a light-led transition in glass or paper. Use an illustrated motif with a clear match to the narration.
6. The validator reports paths, similar IDs and valid parameters. Fix the paths it reports and validate again before rendering. Use `library index` after editing the pack to refresh the catalogue consumed by the CLI and LLM director.

```bash
python3 -m procedural_animation library search lantern
python3 -m procedural_animation library show lamp_in_darkness
python3 -m procedural_animation library validate --storyboard short.json
```

## System prompt for a small model

```text
You compose English biblical Shorts. Return one JSON storyboard object in DSL 1.0. Use the supplied title, sacred look, transcript and library catalog. Keep the story faithful to the passage. Use light and distant silhouettes for divine presence and leave God and Jesus without visible faces. Use only existing recipe, slot, component and motion IDs. A shot needs a scene id, real narrator segment IDs and a composition. Cover the whole transcript with contiguous shots. Keep the input words unchanged and never invent timestamps. Start with a recipe by matching its tags to what is being narrated. Use its defaults and change one or two named slots when the composition needs it. Pick a simple camera move, keep the focus above the English captions and leave room at the right edge. Do not output drawing code, prose, external references or invented Bible quotes. Resolve validation errors using the suggested IDs and return the complete corrected JSON.
```

## Complete examples

These three storyboard files include illustrative transcript timings and are suitable as few-shot inputs. Replace their demonstration transcript with the actual transcript of the next narration.

- [The Widow’s Oil](../../procedural_animation/library/examples/widows_oil.json) uses `illuminated_glass`, four consecutive shots, a jar variation override and a tighter focal placement for the pouring action.
- [The Storm on the Lake](../../procedural_animation/library/examples/storm_on_the_lake.json) uses `sacred_engraving` and changes rain opacity and wave movement as the boat moves into the storm.
- [The Empty Tomb](../../procedural_animation/library/examples/empty_tomb.json) uses `paper_dawn` and adds a layer of quiet dust to the garden recognition scene.
