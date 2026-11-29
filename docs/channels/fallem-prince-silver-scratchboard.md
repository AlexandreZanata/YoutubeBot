# Silver Scratchboard Shorts

Silver Scratchboard is the selected visual style for new handcrafted Fallem Prince Shorts. Each English-language mini-film tells a psychological story through an original setting, an object the protagonist can handle, and a visible change in how they use it. The cut is vertical, caption-free, and carried by the approved Gemini Read Aloud narration at its captured pace. Keep the final soundtrack voice-only.

*The Man Who Borrowed Tomorrow* is the visual reference. Its seven shots progress from a placed coin to falling grains and finally to two chairs. The same silver-on-charcoal treatment carries the locations and props, and a restrained amber accent shifts the viewer's attention through the telling. The reference file runs approximately 33.5 seconds. The production target for new films is 35–55 seconds. Use this film as a reference for composition, materials, and movement and reserve a new plot, central object, silhouettes, blocking, and framing for each subsequent story. [Blender pilot source](../../scripts/blender_shorts/fallem_etching.py) · [Pilot edit](../../scripts/blender_shorts/edits/fallem-etching.json)

## Turn the story into shots

1. **Reserve the topic.** Check the Fallem Prince topic queue and earlier productions. Register the working title and premise in the same queue. Write about 130–155 English words to start, with the first line putting a character in a concrete situation. Let the measured duration of the approved narration set the edit.
2. **Give the character something to do.** Pick a central object with a readable state change such as latched to open, taut to slack, or nested to unfolded. Establish a reason for handling it. Make the final use show the choice the character has made. Carry the emotional reversal through a gesture and an image that can hold while the last line lands.
3. **Write a beat sheet from the captured read.** For each beat, record its first and last spoken phrase, the action verb, the object and its before/after states, the essential framing, and the sound cue. Keep the soundtrack voice-only and let the rhythm of the delivery guide the cuts. Start with five to eight shots. Use a wide or medium shot for location and relationships, a close shot for evidence or a decision, and an ending wide or detail that shows the result.
4. **Separate the format from the new scene.** Pull only the materials, rig methods, and a few adaptable collection parts from the library. Establish a different setting, foreground silhouette, and object geometry for the story. Use lighting to connect the shots. Place the essential hand movement or object in the middle zone of the portrait frame and check the right-side and lower interface overlays on a phone-size preview.
5. **Decide which beats need native motion.** Build the main prop's decisive movement and every contact that carries a story beat as Blender object action. Save plate moves for shots that can read as composed stills. Each native action should be recognizable when viewing the first, middle, and final frames without audio.

Use the following as staging exercises. Each one suggests a reusable asset and a movement vocabulary for future films.

| Story situation | New asset to model and reuse | Gesture and visible consequence |
| --- | --- | --- |
| A restorer hesitates to remove the nameplate of a closed cinema | Scratched cast-bronze plate, two loose screws, and a stamped fixing bracket | Loosen a corner, lift the plate, then reveal the pale wall that years of grime had drawn around it |
| A traveler tries to carry a ferryman's load alone | Counterweighted pulley, grooved wheels, and a rope rig with a readable slack loop | Haul, lock, and hand off the free end so the other person takes the weight |
| A bookbinder keeps breaking a spine at the same stitch | Pierced section of folded pages, needle, and silver-edged waxed thread | Draw the thread taut, see the gather buckle, then ease the stitch until the pages open |

Export a reusable assembly with a meaningful name and a clear origin. Keep the actor and room as story-specific scene geometry. Register a collection description through `ASSETS` and a no-argument builder through `ASSET_FACTORIES` when a tested piece belongs in the pack. [Blender library and export](fallem-prince-blender-library.md)

## Build the look in Blender

- **Materials.** Set the base to ink-black and charcoal. The pilot's linear RGB anchors are `INK=(.009,.011,.016)`, `CHARCOAL=(.06,.069,.077)`, `SILVER=(.64,.66,.67)`, and `PALE=(.77,.76,.70)`. These are scene-linear values whose display appearance depends on AgX. The pilot's amber is `(.47,.24,.084)`. A new story can pick one different muted accent when an object or light motivates it. Keep almost all other surfaces neutral.
- **Incisions.** Use `silver_plate(name, low, high, scale)` for object-space irregular Voronoi points and two warped scratch directions. The pilot modulates the scratch density with noise, so the darkest shadows stay solid and midtones have broken cuts. Change the scale and tone range for slate, cloth, timber, or metal. Put decisive outlines, joints, seams, and ornament on fine `_line` curves or beveled geometry so the details survive motion and the 1080-pixel encode.
- **Depth.** Put an overlapping edge in the foreground, the gesture and hero object in the focal plane, and a dimmer plane in the distance. Place `air_stipple(materials, limits, seed=..., count=...)` sparingly at actual scene depth. Light the texture from the side and check the darkest midtones on a normal phone display. Keep silver peaks local so the whole image continues to feel engraved.
- **Lighting and camera.** Start with the pilot's cool, disk-area raking key, softer front fill, and rear wash in `raking_light(framing)`. The reference uses AgX with Medium High Contrast and starts around 390 W key, 212 W fill, and 257 W aperture wash at the pilot's scene scale. Change positions, softness, and intensity for the new room. Its vertical orthographic camera sets `review_focus_distance` to the aim distance. Compose portrait close views at roughly 2.3–2.7 Blender units of vertical span and wider sets around 4–5.5 units, then refine for the actual props and actor height.
- **Motion.** Put each new film's shots in a scene module with named `SHOTS`, `build_shot(shot)`, and optional `animate_shot(scene, shot, phase)`, then register the film in `render.py`. Give a moving arrangement a parent or stable pivot and store its origin. Compute positions and rotations directly from the original state and normalized `phase` in `[0, 1]`. Ease the hand and the object through the same contact point, and check that a release or handoff changes both silhouettes. When an action carries the entire cut, prioritize its legibility over the accompanying small camera move.

## Render and assemble from the approved read

Store captured audio, timings, output, and review sheets in the private run directory for the story. Record with the channel's approved Gemini Read Aloud engine. Compare the transcript with the script, inspect the first and last words, and keep the captured audio and pace. Use the verified word times for the edit. An English script and English metadata accompany each film.

The renderer starts from an empty Blender scene per shot. Its still output is `<shot>.png`. Native samples go to `motion/<shot>/000.png` and increase consecutively. Render a quick portrait contact sheet before final sampling. The following commands reproduce the pilot's shot setup and edit with its approved audio. For a new story, change the film ID, shot IDs, timings, and audio path.

```bash
review=.local/ytbot/fallem-scratchboard-review
blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render.py -- fallem-etching \
  --output "$review/preview" --width 450 --height 800 --samples 16

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render.py -- fallem-etching \
  --output "$review/plates" --width 1440 --height 2560 --samples 48

while read -r shot frames; do
  blender -b --factory-startup --python-exit-code 2 \
    --python scripts/blender_shorts/render.py -- fallem-etching \
    --output "$review/plates" --width 1080 --height 1920 --samples 28 \
    --shot "$shot" --motion-frames "$frames" || break
done <<'NATIVE'
first_hour 75
tomorrow_runs_out 87
a_chair_today 41
NATIVE

PYTHONPATH=. python3 scripts/blender_shorts/assemble.py \
  --plates "$review/plates" \
  --edit scripts/blender_shorts/edits/fallem-etching.json \
  --audio "$review/narration.aac" --voice-gain 2.0 \
  --output "$review/the-man-who-borrowed-tomorrow-review.mp4"
```

For a new edit, set `sound` to `"dry"`. Each shot entry names its render and gives the start time in seconds as `at`. The first shot starts at zero. A native shot gets `"native": true`. Its render covers the interval to the next shot plus that incoming shot's overlap, with about 12 samples per second including both endpoints and at least 12 total. The assembler interpolates it to 30 fps. Static plates support restrained `zoom` and `pan`. A hard cut is the default. Use `transition: "fade"` and a short `blend` in seconds when an overlap advances time or connects two shapes. Give the last shot room through the complete closing phrase. The pilot's `--voice-gain 2.0` sets a narration level with the dry limiter and leaves the pace intact. [Renderer](../../scripts/blender_shorts/render.py) · [Assembler](../../scripts/blender_shorts/assemble.py)

## Review and handoff

- Match the finished audio against the full English read. Listen to the first and last line, inspect clipping or unwanted silence, and verify that the source and output durations match within a frame or AAC rounding. Keep the reviewed cut and its original capture at their actual duration.
- Play the film at phone size. Inspect dark midtones, the silhouette of every hand-to-prop contact, opening image, cuts, and last held frame. Deliver an unobstructed, caption-free picture. Sample an actual frame for the contact sheet and keep it with the exact exported MP4.
- Verify the streams and color with the command below. Expect one 1080×1920 H.264 video stream at 30 fps in BT.709 and one AAC narration track. Check that the version and hash selected for an authorized scheduling step match the reviewed master.

```bash
ffprobe -v error -show_entries \
  stream=codec_name,codec_type,width,height,avg_frame_rate,color_space,duration \
  -of json "$review/the-man-who-borrowed-tomorrow-review.mp4"
```

These commands build local review files. Any upload or scheduling needs a separately authorized publishing step and the verified channel `UCc288lF54UDCCGhTKIkr7BQ`. Fallem Prince Shorts use one daily slot at 21:00 America/Cuiaba with at least 60 minutes of lead time, a distinct published long-form Related video on the channel, and the standard Shorts settings. Use the existing preparation and scheduling records. Preserve an existing video ID or pending attempt and reconcile it before any retry. [Channel profile](fallem-prince.md) · [Shorts workflow](../SHORTS.md) · [Upload recovery](../UPLOAD-RECOVERY.md)

For a long-form background in the same art style, see [Ember Watch](fallem-prince-ember-watch.md).

## Reusable Silver Scratchboard sets

The set builder keeps the hero object's geometry and action in a marked Blender collection.
The documented set keys are `bell-tower`, `clock-workshop`, `river-map`, `tailor-shop`,
`vine-garden`, `forge-mirror`, `ferry-landing`, `lock-workshop`, `potter-wheel`, and
`observatory`. Each has its own practical light, gesture, and portrait blocking. Adapt the
objects and actions to the script in development. [Set and prop source](../../scripts/blender_shorts/fallem_scratchboard.py)

Use a manifest in the private production directory to map each story ID to a set. A minimal
manifest for a work-in-progress uses the following structure.

```json
{"stories": [{"id": "work-in-progress", "set": "bell-tower"}]}
```

Keep each recorded `narration.aac` and its matching `short.txt` in the private story folder.
The preview pass writes six small frames per story. The full render writes four full-size
portrait plates, two sampled native actions, and the editable
`Silver-Scratchboard.blend`. Include `--story <story-id>` to render one title. Render a
changed set into a new output folder so the resume path can safely reuse its completed frames.

```bash
production=.local/ytbot/fallem-scratchboard-production
blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render_scratchboard.py -- \
  --manifest "$production/series.json" --output "$production" --preview
blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render_scratchboard.py -- \
  --manifest "$production/series.json" --output "$production" --native-frames 42
story="$production/work-in-progress"
PYTHONPATH=. python3 scripts/blender_shorts/assemble.py \
  --plates "$story/plates" --edit "$story/scratchboard-edit.json" \
  --audio "$story/narration.aac" --voice-gain 2.0 --output "$story/video.mp4"
```

Build `scratchboard-edit.json` from the verified spoken cues. The shot names are `hook`,
`setting`, `evidence`, `choice`, `result`, and `last_light` in order, with native action
enabled for `choice` and `result`. Use `sound: "dry"` for voice-only assembly. Keep the edit,
transcript, capture, and reviewed master together with the Blender project. Check the action in
each `contact.png`, verify the exported file hash for upload, and use the existing prepared
Shorts queue for authorized publishing. [Portrait renderer](../../scripts/blender_shorts/render_scratchboard.py)
