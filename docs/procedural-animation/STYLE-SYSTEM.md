# Style system

The look of a video is **data**, fully separate from animation logic. A style is a JSON file in
`procedural_animation/styles/` (or a path/dict at runtime) validated by the `Style` model. The engine
reads only palette *roles*, line weights, texture amounts and composition rectangles.

## Fields

| Section | Meaning |
|---------|---------|
| `palette` | roles `bg paper ink ink_soft accent shade highlight ground` as `#RRGGBB`. `bg` clears the frame, `paper` fills heads/objects, `ink` draws lines, `accent` is the single warm/cool highlight, `shade`/`ground` tint hills, floors, stones |
| `stroke` | `base` px at a 1080 px short side (scales with resolution), `far_limb_alpha` |
| `character` | `hand_radius`, `show_face` |
| `texture` | `paper_grain`, `vignette` (screen-fixed overlay baked once), `boil` (line wobble px) |
| `shadow` | `opacity` of the ground contact ellipse |
| `effects` | `intensity` (reserved for particles/light in Phase 3) |
| `motion` | `speed_scale`, `camera_intensity` (multiplies camera amounts) |
| `composition` | per aspect `landscape` / `portrait` / `square`: `action_area` and `subtitle_area` as `[x0,y0,x1,y1]` frame fractions plus `character_height` (standing character / action-area height) |
| `subtitles` | `font_size_ratio`, `outline`, ASS `primary_color`/`outline_color`; the integration passes them to the existing ASS generator |

## Built-in styles

**minimalist_ink**: aged paper `#F1E7D3`, black ink `#1B1A18`, terracotta accent, soft grain and light
vignette, editorial composition. Suited to Vocal Pages.

**dark_ink**: near-black `#0B0D10`, bone-white strokes `#E8E6E1`, silver accent, heavy vignette, slower
camera (`speed_scale` 0.9), high contrast. Suited to fallem prince.

Both are English/Portuguese neutral: text comes from the storyboard, never from the style.

Sacred looks add the optional `sacred` section for material, sky stops, light, texture, edge highlights, paper shadow and caption scrim. The three looks and their intended movement are documented in [Sacred art direction](SACRED-ART-DIRECTION.md).

## Aspect ratios and subtitles

Composition is *authored per aspect*, not cropped. In 9:16 the action area ends at 64% of the height and
the subtitle area occupies 70-84%, above the YouTube Shorts interface overlay; in 16:9 captions sit in the
bottom strip. `FrameLayout.subtitle_margin_v()` converts the area to the ASS bottom margin, so the burned-in
captions never cover the characters.

## Adding a style (no engine change)

1. Copy `styles/minimalist_ink.json` to `styles/<name>.json`, set `"name"`.
2. Change palette hex values, stroke weight, texture and composition. All eight roles are required.
3. Check it: `python3 -m procedural_animation preview --storyboard examples/the_weight_of_expectations.json
   --output sheet.png` after setting `"style": "<name>"`, in portrait and landscape.
4. Add a channel default in `tools/ytbot/procedural_visual.py::CHANNEL_STYLES` and the name to the
   `--animation-style` choices in `tools/ytbot/cli.py` if a channel should use it.
5. Run `python3 -m unittest tests.test_procedural_contract` (styles are validated on load).

A one-off style can also be passed as a dict/path: `styles.load({...})` or `styles.load("/path/x.json")`.

## Channel safety

Procedural illustration must not stand in for authentic imagery. The integration refuses documentary
and scientific channels (`sepia-atlas`, `bathylora`) unless `--allow-illustrative` is passed, and then
adds an explicit "illustrative animation" disclosure and an `illustrative` flag to the run. New styles
for those channels must keep that rule; never reuse another channel's identity (for example the Sepia
Atlas or Bathylora palettes).
