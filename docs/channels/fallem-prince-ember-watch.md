# Ember Watch long-form background

Ember Watch is a silent 120-second landscape loop for Fallem Prince long-form edits. A knight
rises from a bench, walks to a mountain overlook, tends a brazier, and sits again as the light
completes a day. A fixed three-quarter camera, layered stone silhouettes, fine silver stipple,
and a small amber flame carry the look of an older RPG. The broad tones and quiet landscape
give the foreground edit room.

Create a new background from an original set and one complete routine with a clear resting pose.
Give the figure a prop with room for physical contact. Let a few continuous details carry the
quiet intervals, such as drifting embers or hills that change tone as the sky turns. Keep each
change periodic, including the light, particles, breathing, and gaze. Match the pose and tone
across the seam and ease movement into the return to rest.

The watch module builds the original terrain, props, and articulated figure. The renderer
samples moving beats more densely than quiet ones. Its render folder records the source
fingerprint and dimensions in `samples.json`, so an interrupted render can resume with the same
settings. Use a separate folder for revised source or another resolution. [Set and rig](../../scripts/blender_shorts/fallem_watch_set.py) · [Timeline and renderer](../../scripts/blender_shorts/render_watch.py)

```bash
watch_dir=.local/ytbot/fallem-ember-watch
blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render_watch.py -- \
  --output "$watch_dir/preview" --width 800 --height 450 --samples 12 \
  --frame 0 --frame 570 --frame 1380 --frame 2160 --frame 3060

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/render_watch.py -- --output "$watch_dir/samples"

python3 scripts/blender_shorts/encode_watch.py \
  --samples-dir "$watch_dir/samples" --output "$watch_dir/fallem-prince-ember-watch-loop.mp4"
```

Inspect the key poses, prop contact, and lighting at preview size. The default output is 1920×1080
in 16:9. The encoder verifies that source ticks 0 and 3600 match, interpolates the samples,
and writes exactly 3600 frames at 30 fps. Tick 3600 supplies the interpolation endpoint.
Playback moves from tick 3599 to tick 0 in one frame interval. High-quality intra frames on both
sides of the join preserve the engraved grain when playback restarts. The MP4 contains one
H.264 video stream in BT.709. Review two repetitions back to back before using it in a long edit.
[Encoder and boundary check](../../scripts/blender_shorts/encode_watch.py)

## Seated engraving

The seated version uses a finished engraving as its fixed foreground. The knight looks out
over the valley with a twig at the fire. The cloud texture, valley mist, flame, and embers carry
the animation. The framing is 16:9 and the silent cycle is 120 seconds.

Keep the approved engraving and its prompt in the private work directory. The cloud and fire
mattes use the current artwork's coordinates. Adjust those mattes and the atmosphere emitter
positions for a new composition. Protect the knight's silhouette and inspect the helmet, hands,
and foreground at several points in the cycle.

```bash
watch_dir=.local/ytbot/fallem-ember-watch-seated
python3 scripts/blender_shorts/seated_watch_atmosphere.py --output "$watch_dir/atmosphere.mkv"
python3 scripts/blender_shorts/compose_seated_watch.py \
  --art "$watch_dir/engraving.png" --atmosphere "$watch_dir/atmosphere.mkv" \
  --output "$watch_dir/fallem-prince-ember-watch-seated-knight.mp4"
```

The atmosphere pass uses straight alpha. The compositor uses the same H.264 boundary settings
and decoded seam check as the original Ember Watch loop. [Atmosphere pass](../../scripts/blender_shorts/seated_watch_atmosphere.py) · [Compositor](../../scripts/blender_shorts/compose_seated_watch.py)

## Moving weather

Use the weather renderer for the same seated engraving with clouds traveling across the sky,
pine tips flexing in gusts, and mist flowing through the valley at different depths. It uses
the original artwork as a fixed foreground. The skyline masks and tree anchors match this
composition. Reposition them when preparing a different engraving.

Run the renderer from a Python environment with NumPy and OpenCV and a local FFmpeg install.

```bash
watch_dir=.local/ytbot/fallem-ember-watch-seated
python3 scripts/blender_shorts/render_seated_weather.py \
  --art "$watch_dir/engraving.png" --output "$watch_dir/fallem-prince-ember-watch-wind-loop.mp4"
```

Inspect cloud travel and flex at the tree tips while the mountain ridgelines and the knight's
armor stay fixed. Export the full 120-second cycle and play two repetitions before placing it
under a long-form edit. [Weather renderer](../../scripts/blender_shorts/render_seated_weather.py)

## Editable 2D scene

Reconstruct the selected engraving from registered PNG layers. The scene includes separate sky
and cloud passes, distant ridges, spire, castle, individual pine crowns, valley mist, ground,
rocks, grass, cape, knight, twig, fire ring, flame, smoke and embers. Retouch portions hidden by
nearer objects so the edges of a moving piece reveal a continuous layer below. Match the
resting composite to the supplied engraving before animating.

```bash
watch_dir=.local/ytbot/fallem-ember-watch-layered
python3 scripts/blender_shorts/layered_watch_assets.py \
  --reference "$watch_dir/reference.png" --mattes "$watch_dir/mattes" \
  --output "$watch_dir/scene"

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/blender_layered_watch.py -- \
  --scene "$watch_dir/scene" --output "$watch_dir/scene/Ember-Watch-Cena-2D.blend"

python3 scripts/blender_shorts/render_layered_watch.py \
  --scene "$watch_dir/scene" --output "$watch_dir/scene/fallem-prince-ember-watch-layered-loop.mp4"
```

The Blender project packs the PNG images, with one named collection per source layer. The
cropped PNGs and `scene.json` keep each sprite's original placement and pivot available for
editing. The Blender timeline and the MP4 renderer share the same periodic motion functions.
Keep the protected knight and twig stationary when revising the weather. Compare the first
composition with the reference and inspect the animated layers at several points across the
two-minute cycle. [Asset builder](../../scripts/blender_shorts/layered_watch_assets.py)

### Day and night

Stage a separate copy of the editable scene for stronger wind and a full lighting cycle.
The upper clouds travel across the sky while separate feathered passes hold the skyline
in place. Pine crowns flex around their roots, and mist crosses the valley at several
depths. The sun, moon, stars, horizon light, and firelight each have their own layer.
The light starts at the reference engraving and passes through golden afternoon, sunset,
night, and dawn. The knight, cape, and twig hold their pose and their original tones.

```bash
watch_dir=.local/ytbot/fallem-ember-watch-layered
python3 scripts/blender_shorts/stage_layered_watch_cycle.py \
  --scene "$watch_dir/scene" --output "$watch_dir/day-night"

blender -b --factory-startup --python-exit-code 2 \
  --python scripts/blender_shorts/blender_layered_watch.py -- \
  --scene "$watch_dir/day-night" --output "$watch_dir/day-night/Ember-Watch-Dia-e-Noite.blend"

python3 scripts/blender_shorts/render_layered_watch.py \
  --scene "$watch_dir/day-night" --output "$watch_dir/fallem-prince-ember-watch-day-night-loop.mp4"
```

Use the four timeline markers to inspect the depth-specific light and the silhouette at
each phase. Frame 3601 is the duplicate loop endpoint in the Blender source. Export frames
1 through 3600 and compare the transition from the last displayed frame to the first
with adjacent frames on each side. [Cycle asset builder](../../scripts/blender_shorts/stage_layered_watch_cycle.py)

The registered day-and-night bundle refines the cape's exposed back edge against the
reconstructed sky. Inspect the edge at the Night marker when updating the masks.
Once the corrected master passes the loop and picture checks, install it in the local
media directory used by the channel:

```bash
install -D -m 0600 "$watch_dir/fallem-prince-ember-watch-day-night-loop.mp4" \
  .local/ytbot/backgrounds/fallem-prince-ember-watch.mp4
```

New long episodes repeat the master as needed under the English subtitles. Keep a
private copy of the packed Blender file, layer bundle, and rendered master together.
