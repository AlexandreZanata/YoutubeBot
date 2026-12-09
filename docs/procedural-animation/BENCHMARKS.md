# Benchmarks

Real measurements from `python3 -m procedural_animation benchmark`; raw data in
[benchmark-results.json](benchmark-results.json). Nothing below is estimated. Narration, transcription and
language-model inference are **excluded** (the audio is a tone fixture, the planner is the deterministic one).

## Machine and conditions

| | |
|---|---|
| CPU | 13th Gen Intel Core i7-13620H, 16 logical cores |
| RAM | 33.3 GB |
| GPU | NVIDIA GeForce RTX 4060 Laptop, 8 GB, driver 595.104 (NVENC H.264) |
| Software | Python 3.12.2, skia-python 144.1, ffmpeg 6.1.1, renderer 1.0.0, schema 1.0 |
| Settings | 15 fps internal animation, 30 fps export, 4 workers, auto encoder (NVENC), 12 s max chunks, no captions burned in |

**This is a shared workstation, not a quiet lab.** Unrelated jobs were running: other FFmpeg renders from the
owner's batches, a Java process and a recursive `grep` of the filesystem. The load average was about 7 when the
run began and reached 45 near the end, so the *later* cases (encoder and worker comparisons) ran saturated and
their absolute times are inflated. CPU and VRAM figures are **system-wide** samples (they include those jobs).
Treat the headline table as realistic for a busy PC and the comparisons as qualitative. Re-run on an idle machine
before quoting absolute numbers.

## Headline: scenarios of growing complexity

Targets set for the first version: 60 s Short in <= 20 s, 10 min video in <= 3 min, 30 min video in <= 9 min.

| Case | Video | Frame | Scenes / chunks | Total | Real-time factor | Render wall | Mux | Drawing / internal frame | Worker time / internal frame | Peak RSS (tree) | CPU avg / peak | GPU avg / peak | File |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A-minimal-15s-9x16 | 15.0 s | 1080x1920 | 1 / 2 | **3.0 s** | 5.1x | 2.4 s | 0.07 s | 6.7 ms | 21.5 ms | 1046 MB | 50% / 65% | 14% / 33% | 1.53 MB |
| B-demo-46s-9x16 | 46.5 s | 1080x1920 | 10 / 10 | **5.3 s** | 8.7x | 5.2 s | 0.17 s | 10.0 ms | 29.5 ms | 2024 MB | 66% / 89% | 23% / 50% | 7.9 MB |
| C-short-60s-9x16 | 60.0 s | 1080x1920 | 14 / 14 | **6.7 s** | 8.9x | 6.5 s | 0.21 s | 9.5 ms | 29.0 ms | 2042 MB | 64% / 89% | 24% / 49% | 11.77 MB |
| D-video-10min-16x9 | 600.0 s | 1920x1080 | 112 / 112 | **58.5 s** | 10.3x | 56.6 s | 1.43 s | 11.9 ms | 25.2 ms | 2104 MB | 77% / 92% | 20% / 35% | 105.85 MB |
| E-video-30min-16x9 | 1800.0 s | 1920x1080 | 336 / 336 | **228.4 s** | 7.9x | 223.2 s | 4.90 s | 15.6 ms | 33.1 ms | 2405 MB | 89% / 100% | 17% / 34% | 303.59 MB |

| Target | Limit | Measured | Verdict |
|---|---|---|---|
| 60 s Short (9:16) | 20 s | 6.7 s | met, with room |
| 10 min video (16:9) | 180 s | 58.5 s | met |
| 30 min video (16:9) | 540 s | 228.4 s | met |

Planning and compilation are negligible: the deterministic planner takes 2-7 ms and compiling a 30-minute
storyboard (336 scenes) takes 0.11 s. A language-model director adds model latency that is not measured here.

Reading the columns:

- *Drawing / internal frame* is Skia + Python time per drawn frame inside the workers (6.7-15.6 ms). It grows
  with scene complexity (more objects, transitions that draw two scenes) and with load.
- *Worker time / internal frame* is `render wall x workers / internal frames`; the difference to drawing (13-20 ms) is
  mostly the cost of moving 8 MB (1080x1920 BGRA) through the pipe and **encoding** (the encoder overlaps
  drawing, so it is the practical "encoding time" of the pipeline), plus worker start-up (about 1-2 s each) and
  uneven chunk lengths, which weigh most in the short cases.
- Real-time factor is video seconds per wall second, including startup, hashing and mux.
- Memory is the sum over the whole process tree (parent + workers + FFmpeg): about 2 GB at 4 workers, roughly
  0.5 GB per worker (518 MB with one), and it does not grow with video length (2.0 GB for 46 s, 2.4 GB for 30 min).
- Output size: 7.9 MB for 46.5 s, 106 MB for 10 min, 304 MB for 30 min at 1080p (NVENC constant QP 21, with the
  paper grain overlay, which costs bits).
- GPU utilisation is NVENC plus the desktop; Skia rasterises on the CPU, so the GPU is not the bottleneck.

## Cache and resume

| Case (B, 46.5 s Short) | Total | Chunks reused / rendered |
|---|---|---|
| first render | 5.3 s | 0 / 10 |
| identical re-run | **0.71 s** | 10 / 0 |
| one scene edited (camera zoom) | **3.25 s** | 7 / 3 |

A repeat costs only the concat+mux; an edit re-renders just the chunks the scene touches (the three include the
neighbouring transitions).

## Encoder and worker comparisons (qualitative, ran under saturation)

| 60 s Short | Total | File | Notes |
|---|---|---|---|
| NVENC, 4 workers | 10.1 s | 11.8 MB | GPU 86% avg |
| libx264 veryfast crf 18, 4 workers | 16.4 s | 24.4 MB | CPU-bound, 2x the size |
| NVENC, 1 / 2 / 4 / 8 workers | 46.0 / 40.8 / 33.1 / 29.4 s | 11.8 MB | RAM 0.5 / 1.2 / 2.1 / 4.1 GB |

In the first (less loaded) part of the same run the same 4-worker NVENC Short took 6.7 s, and a separate
single-process run earlier took 14.4 s, so the ordering (NVENC faster and smaller than libx264; more workers
help until the CPU is saturated) is plausible but the absolute values are not. A later encoder-only run (not
kept, it was measured at load average 48) found the NVENC probe failing while the machine was saturated, probably
because other encoders held sessions (not verified); `--encoder auto` then falls back to libx264 as designed.

## Bottlenecks found

1. **Encode + pipe** is about two thirds of per-frame worker time; drawing is about one third.
2. **Per-frame Python drawing of characters** (about 13 paths plus face) dominates drawing once the static content
   is cached as pictures (a frame with one character costs ~3 ms when idle).
3. **Transitions** draw two scenes for up to 1 s.
4. **Memory grew only with workers**, not with duration (frames stream; chunks are small files).
5. NVENC session limits and shared-machine contention, not Skia, limited scaling beyond 4 workers.

Ideas, in value order: cache characters by pose bucket as pictures; draw particles/overlays in one batch; encode
at 1080p only for the final pass when previewing; a native renderer (Phase 7) only if profiling still points at
Python.

## v1.1 motion-continuity measurements

Renderer 1.1.1 adds persistent-entity transition blending, optional camera continuation, quantized object
parameter animation, adaptive 30 fps camera/transition drawing, a bounded async pipe writer, 6 s minimum
chunks and NVENC p2. In a paired run on the shared workstation (load 12.23 before, 17.35 after), the old
code measured 2.75 / 6.09 / 7.72 s for the 15 s / 46.52 s / 60 s cases; v3 measured 3.77 / 8.45 / 19.91 s.
The 25% speedup target was **not** met: camera-moving scenes now draw 30 unique frames per second instead
of 15, and the last run was hit by a load spike. Chunk counts fell from 2/10/14 to 2/6/7 and peak RSS stayed
within 1%. NVENC p2 measured 394.8 output fps versus p4's 356.1 on the encoder-only real-frame test, with
the same file size, so p2 is the default. Full conditions and raw numbers are recorded in the v3 handoff
report; do not quote these shared-workstation numbers as idle-lab results.

## Sacred compositions

On 2026-11-28 the quick benchmark's default 60-second legacy case took 29.72 s at 1080×1920, using four workers and libx264. The one-minute sacred engraving fixture took 118.48 s with the same resolution and encoder. The load averages were 14.86 / 6.55 / 3.27 before the quick run and 20.94 / 35.92 / 23.71 before the sacred fixture. NVENC was unavailable to those sandboxed runs. Sacred scenes composite several moving layers on the CPU at 30 fps. The measured sacred render took 117.93 s and the final mux took 0.35 s. The 40 s target remains open under those conditions.

## Reproduce

```bash
python3 -m procedural_animation benchmark --quick                      # 15 s, 46 s and 60 s cases
python3 -m procedural_animation benchmark --output results.json        # everything (~12 min)
python3 -m procedural_animation benchmark --encode-only                # encoder ceiling, idle machine
```

Compare numbers only on the same machine and similar load, and record both in this file.

## Visual check

The demo renders are `.local/procedural-animation/demo/the-weight-of-expectations-9x16.mp4` and `-16x9.mp4`
(46.5 s, 10 scenes, narration from a local `espeak-ng` fixture voice and real faster-whisper timestamps). They
are private output (ignored by Git); regenerate with `python3 scripts/procedural_demo.py`.
