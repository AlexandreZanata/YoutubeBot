# Rendering

## Why it is fast

- Vector content is drawn once and replayed: environments and objects are recorded into
  `skia.Picture`s (native replay, ~0.1 ms) keyed by `(asset, params, label, seed, unit)`; only the
  characters (about 13 paths) are drawn from Python each frame.
- Frames stream to FFmpeg over a pipe as raw BGRA; there are no intermediate PNG files and the pipe's
  back-pressure bounds memory.
- The animation uses an adaptive output-frame plan: camera motion and transitions draw at the export
  rate (30 fps), while character poses are evaluated at the internal rate (12/15 fps) and replayed under
  the moving camera. `--no-adaptive` disables this for a faster, lower-smoothness render. A bounded writer
  thread overlaps Skia drawing with FFmpeg pipe writes.
- Chunks render in parallel worker processes (`spawn`), default `min(4, cores/2)`, each with its own
  Skia surface, picture cache and FFmpeg process.
- H.264 via **NVENC** when a real probe encode succeeds; otherwise **libx264** (`-preset veryfast -crf 18`).
  One encoder is chosen per render so every chunk is concat-compatible.

Sacred compositions cache static backdrops and component rasters inside each worker. Materials are painted with Skia gradients, clipped texture and paper shadows. The renderer samples continuous layer motion at output fps and uses a bounded component cache so large compositions can resume through the same chunk pipeline. Scene fingerprints also include the artwork used by each layer.

## Chunking, hashing, resume

`plan_chunks` cuts the timeline at scene boundaries and at most every `chunk_seconds` (default 12), then
merges short neighbouring scene chunks up to `min_chunk_seconds` (default 6). Cuts stay frame-aligned to
the internal-rate grid so cached chunks remain concat-compatible.

Each chunk file is `chunk-NNNN-<key>.mp4`. The key is a SHA-256 of everything that can change its pixels:
renderer and schema versions, seed, characters, the style JSON, resolution, fps, internal fps, adaptive
frame-plan version, encoder, frame range, the fingerprints of every scene within 1.5 s of the window (transitions look at neighbours) and
the subtitle lines overlapping the window. So:

- a re-run reuses every finished chunk (`cached_chunks`); an interrupted run resumes;
- editing one scene re-renders only the chunks that scene touches;
- changing one caption re-renders only the chunks that show it;
- a failed chunk is recorded (`render_manifest.json`, `status: failed`, traceback) and **the others are
  kept**; the next run redoes only the failed one. Partial files use `.part.mp4` and are renamed only
  after the frame count is verified, so a cancelled run never leaves something that looks complete.
- no failed or invalid scene is ever replaced by generic content.

Bump `RENDERER_VERSION` (in `procedural_animation/__init__.py`) whenever a change alters pixels; it
invalidates every cache.

## Sync with the narration

The compiler fits the timeline to the narration length. Output frames = `ceil(duration * fps)`, so the video is at
most one frame longer than the audio; the audio stream is **copied untouched** (`-c:a copy`) when it is
AAC at unity gain, otherwise re-encoded with a `volume` filter (YoutubeBot passes the channel's narration
volume, as the existing Shorts do). The narration is never sped up or altered in length.
Captions are burned by FFmpeg's `subtitles` filter inside each chunk's single encode (`setpts` offset
keeps absolute ASS times); there is no second encode of the finished video.

## Memory and CPU

One worker holds an 8 MB frame buffer, an 8 MB surface and a ~8 MB overlay image at 1080x1920, plus its
pictures. Peak process-tree memory is in [BENCHMARKS](BENCHMARKS.md). `PROCEDURAL_WORKERS` or
`--workers` sets the pool; with `1` rendering runs in-process (debugging, tests).

## Backends

`renderers/base.py::Renderer` is the contract (`render_frame(t) -> BGRA bytes`). Anything implementing it
over a `CompiledTimeline` plugs into `pipeline.py` unchanged. A Rust renderer (tiny-skia or Vello) must
produce the same display lists' pixels within tolerance; see Phase 7 in [ROADMAP](ROADMAP.md).

## Known pitfall (fixed, with a regression test)

`skia.Image.MakeRasterData(info, Data.MakeWithCopy(...))` reads freed memory in skia-python 144: once the
heap was reused, the grain/vignette overlay tinted whole frames with garbage. The overlay now uses
`Image.fromarray(..., copy=True)`; `test_frames_stay_correct_while_other_memory_is_alive` guards it.
