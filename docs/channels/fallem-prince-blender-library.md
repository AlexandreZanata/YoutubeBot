# Fallem Prince Blender asset library

The channel compared three multi-shot portrait films with English narration and a caption-free picture. The owner selected Silver Scratchboard for future handcrafted mini-film Shorts. Follow the [Silver Scratchboard production guide](fallem-prince-silver-scratchboard.md) for new stories. Shadow Theatre and Graphite Miniatures remain comparison pilots in this library.

| Film | Look | Action |
| --- | --- | --- |
| The Man Who Borrowed Tomorrow | Silver Scratchboard, selected. Silver incisions on charcoal with oxidized amber | A borrowed hour slides across the counter. The falling sand leads to the empty chair. |
| The Door That Kept the Apologies | Shadow Theatre. Plum paper, vellum, and dawn light | A letter advances and retreats. A hand decides to knock. The doorway opens into light. |
| The City That Measured Every Footstep | Graphite Miniatures. Rain-silver masonry, worn brass, and one red kite | The pressure plate ticks. The walker steps off the measured line and the kite lifts. |

## Use the library in Blender

The delivered folder contains the compressed `Fallem Prince.blend`, Blender's catalog file, and a JSON index. Keep the three together. In Blender, add the folder under **Preferences → File Paths → Asset Libraries**. Choose the library and the Silver Scratchboard catalog in an Asset Browser, then drag a collection into a scene using **Append**. Each collection has an embedded preview. To inspect the component objects directly, append the named collection from the file.

The pack contains 26 marked collections. Silver Scratchboard includes the arch, pawn counter, hour token, sandglass, shelf, two figures, and bentwood chair. Shadow Theatre includes the doorway, folded letter, pile of drafts, stair, window, walking silhouette, profiles, hand, and cups. Graphite Miniatures includes the stair, pressure plate, arch, counting tower, rail, two figures, hand, and fabric kite. The material and motion functions in the source modules also remain reusable.

Reuse selected objects and materials across stories. Redesign the set, choose a new motif and accent, and adjust the lighting and camera for the new story. The three pilot cuts put their principal actions inside the portrait safe area so that the side buttons and lower interface have room. Add new Silver Scratchboard assets through the tested builder and description entries in the scene module.

## Build or render from source

All geometry and materials in this pack are procedural Blender data. Blender 4.5 LTS can build the pack and render the three scene modules in `scripts/blender_shorts/`.

```bash
blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/asset_library.py -- \
  --previews --output "/path/to/Fallem Prince Asset Library/Fallem Prince.blend"

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render.py -- fallem-etching \
  --output /path/to/plates --samples 48

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render.py -- fallem-etching \
  --output /path/to/plates --width 1080 --height 1920 --samples 28 \
  --shot first_hour --motion-frames 72
```

Use `fallem-etching` as the starting point for the selected Silver Scratchboard style. The `fallem-shadows` and `fallem-graphite` commands reproduce the historical comparison footage. The English scripts are in `stories/` and their edit decisions are in `edits/`. Each edit lists its native motion shots. Render the whole motion range for those shots and sample at about 12 frames per second of editorial time. The assembler interpolates the samples to 30 fps. The remaining shots use high-resolution plates with restrained frame moves.

Record on the approved Gemini Read Aloud voice and verify the opening and the ending against the script. Use the word timings to place the cuts. The timings support editing, and the assembled film contains only the picture and the narration.

```bash
PYTHONPATH=. python3 scripts/blender_shorts/assemble.py \
  --plates /path/to/plates \
  --edit scripts/blender_shorts/edits/fallem-etching.json \
  --audio /path/to/narration.aac --voice-gain 2.0 --output /path/to/short.mp4
```

Inspect the cuts and gestures, verify H.264 video at 1080×1920 and 30 fps, and check that the AAC track covers the narration in full. These three films use voice only. The production target remains 35 to 55 seconds and the voice runs at its captured pace. Assembly prepares a local review file. See the [production and review guide](fallem-prince-silver-scratchboard.md) for the handoff to separately authorized scheduling.
