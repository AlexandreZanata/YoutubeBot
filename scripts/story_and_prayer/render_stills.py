"""Render a Story & Prayer episode from still images, narration and its timeline.

    python3 scripts/story_and_prayer/render_stills.py validate RUN
    python3 scripts/story_and_prayer/render_stills.py frame RUN --at 123.4 --out f.png
    python3 scripts/story_and_prayer/render_stills.py render RUN [--out RUN/video.mp4] [--workers 4]
    python3 scripts/story_and_prayer/render_stills.py thumbnail RUN --words "TWO TO FOUR" [--accent WORD]

1920x1080, 30 fps, H.264 yuv420p CRF 18, AAC 192 kb/s 48 kHz. Frames are streamed to ffmpeg (several
time chunks in parallel, concatenated without re-encoding). The narration gets one static gain toward
-16 LUFS with the true peak kept under -1.5 dBTP; only a capture too quiet for that (ChatGPT Read aloud)
also gets a transparent peak limiter. No compressor, tempo or pitch change, ever.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import skia
from PIL import Image

try:  # OpenCV warps a crop about five times faster than skia's raster cubic sampler
    import cv2
except ImportError:  # pragma: no cover - skia alone is slower but identical in look
    cv2 = None

import overlays
import shots
from common import IMAGE_TYPES, INK, load_json, run_folder, write_json
from overlays import H, W

FPS = 30
MAX_SHOT_SECONDS = 25
LUFS_TARGET, PEAK_CEILING = -16.0, -1.5
LUFS_FLOOR, LIMITED_TARGET = -19.0, -17.5
LIMITER = "alimiter=limit=0.8:attack=5:release=80:level=disabled"
SAMPLING = skia.SamplingOptions(skia.CubicResampler.Mitchell())


def _focus(run: Path) -> dict:
    path = run / "art" / "focus.json"
    return load_json(path) if path.is_file() else {}


def validate(run: Path) -> list[str]:
    problems: list[str] = []
    episode = load_json(run / "episode.json")
    focus = _focus(run)
    art = run / "art"
    for scene in episode["scenes"]:
        sid = scene["id"]
        if scene["type"] in IMAGE_TYPES and not (art / f"{sid}.png").is_file():
            problems.append(f"{sid}: image art/{sid}.png is missing")
        for shot in scene.get("shots", []) if scene["type"] in ("scene", "scripture") else []:
            if shot["frame"] == "wide":
                continue
            box = focus.get(sid, {}).get(shot["frame"])
            if box is None:
                problems.append(f"{sid}: no focus box for frame {shot['frame']!r} in art/focus.json")
            elif not (len(box) == 4 and all(isinstance(v, (int, float)) for v in box)
                      and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
                problems.append(f"{sid}: focus box {shot['frame']!r} must be [x0, y0, x1, y1] inside 0..1")
    if not any(s["type"] == "prayer" for s in episode["scenes"]):
        problems.append("no prayer scene: the end card needs its image")
    if not (run / "narration.wav").is_file():
        problems.append("narration.wav is missing")
    if not (run / "timeline.json").is_file():
        problems.append("timeline.json is missing")
        return problems
    try:
        planned = shots.plan(episode, load_json(run / "timeline.json"))
    except ValueError as error:
        problems.append(f"{error}; the narration is older than episode.json, narrate again")
        return problems
    for scene in planned["scenes"]:
        if scene["type"] not in ("scene", "scripture"):
            continue
        for shot in scene["shots"]:
            if shot["end"] - shot["start"] > MAX_SHOT_SECONDS:
                problems.append(f"{scene['id']}: shot {shot['frame']} lasts {shot['end'] - shot['start']:.1f} s "
                                f"(over {MAX_SHOT_SECONDS}); add a shot or split the scene")
    return problems


class Stage:
    """Draws any frame of one episode. Source images are loaded lazily and only a few stay in memory."""

    def __init__(self, run: Path):
        self.run = run
        self.episode = load_json(run / "episode.json")
        self.planned = shots.plan(self.episode, load_json(run / "timeline.json"))
        self.focus = _focus(run)
        self.scenes = self.planned["scenes"]
        self.surface = skia.Surface(W, H)
        self.finish = overlays.finish_overlay()
        self.cache: dict[str, tuple] = {}
        ledger = run / "scripture.json"
        self.refs = ({e["id"]: e["ref"] for e in load_json(ledger).get("entries", [])} if ledger.is_file() else {})
        prayer = [s["id"] for s in self.scenes if s["type"] == "prayer"]
        self.prayer_id = prayer[-1] if prayer else None

    def image(self, key: str):
        if key not in self.cache:
            if len(self.cache) >= 4:
                self.cache.pop(next(iter(self.cache)))
            if key == "endcard":
                self.cache[key] = overlays.blurred_dark(self.run / "art" / f"{self.prayer_id}.png")
            else:
                source = Image.open(self.run / "art" / f"{key}.png").convert("RGB")
                if source.width > 3072:
                    source = source.resize((3072, round(3072 * source.height / source.width)), Image.Resampling.LANCZOS)
                rgba = np.ascontiguousarray(np.dstack(
                    [np.asarray(source), np.full((source.height, source.width), 255, np.uint8)]))
                self.cache[key] = (skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType,
                                                        alphaType=skia.kOpaque_AlphaType), source.size, rgba)
        return self.cache[key]

    @staticmethod
    def blit(canvas, entry: tuple, crop: tuple, alpha: float) -> None:
        """Draw a sub-pixel crop of a source image over the whole frame with cubic resampling."""
        image, _, pixels = entry
        paint = skia.Paint(Alphaf=alpha)
        if cv2 is None or pixels is None:
            canvas.drawImageRect(image, skia.Rect.MakeLTRB(*crop), skia.Rect.MakeWH(W, H), SAMPLING, paint)
            return
        x0, y0, x1, y1 = crop
        sx, sy = W / (x1 - x0), H / (y1 - y0)
        matrix = np.float64([[sx, 0, (0.5 - x0) * sx - 0.5], [0, sy, (0.5 - y0) * sy - 0.5]])
        warped = cv2.warpAffine(pixels, matrix, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        canvas.drawImage(skia.Image.fromarray(warped, colorType=skia.kRGBA_8888_ColorType,
                                              alphaType=skia.kOpaque_AlphaType), 0, 0, skia.SamplingOptions(), paint)

    def camera(self, scene: dict, shot: dict, progress: float, alive: float, size) -> tuple:
        move = shot["move"]
        if scene["type"] in ("prayer", "end_card"):
            move = "push_in"
        if move:
            start, end = shots.wide_path(move or "push_in", *size)
        else:
            start, end = shots.detail_path(self.focus[scene["id"]][shot["frame"]], *size)
        ramp = max(0.02, min(0.15, 1.5 / max(alive, 1.0)))
        return shots.lerp_crop(start, end, shots.ease(progress, ramp))

    def draw_scene(self, canvas, scene: dict, t: float) -> None:
        key = "endcard" if scene["type"] == "end_card" else scene["id"]
        entry = self.image(key)
        for index, alpha, progress, alive in shots.shot_state(scene, t):
            crop = self.camera(scene, scene["shots"][index], progress, alive, entry[1])
            self.blit(canvas, entry, crop, alpha)
        if scene["type"] == "prayer":
            canvas.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Color4f=overlays.colour((0, 0, 0), 0.55)))
        canvas.drawImage(self.finish, 0, 0)
        local = t - scene["start"]
        if scene["type"] == "title_card":
            overlays.draw_title_card(canvas, self.episode, local)
        elif scene["type"] == "scripture":
            overlays.draw_scripture_label(canvas, self.refs.get(scene["scene"].get("ref"), scene["scene"].get("ref", "")),
                                          local, scene["end"] - t)
        elif scene["type"] == "prayer":
            overlays.draw_prayer(canvas, [s["text"] for s in scene["sentences"]],
                                 [s["start"] for s in scene["sentences"]], t)
        elif scene["type"] == "end_card":
            overlays.draw_end_card(canvas, self.episode)

    def draw(self, t: float) -> skia.Surface:
        canvas = self.surface.getCanvas()
        visible = [i for i in range(len(self.scenes)) if shots.scene_visible(self.scenes, i, t)]
        alphas = {i: shots.scene_alpha(self.scenes, i, t) for i in visible}
        solid = [i for i in visible if alphas[i] >= 0.999]
        if solid:
            visible = [i for i in visible if i >= solid[-1]]
        canvas.clear(skia.Color(*INK))
        for i in visible:
            if alphas[i] >= 0.999:
                self.draw_scene(canvas, self.scenes[i], t)
            elif alphas[i] > 0.001:
                canvas.saveLayerAlpha(None, round(alphas[i] * 255))
                self.draw_scene(canvas, self.scenes[i], t)
                canvas.restore()
        fade = 1 - shots.smoothstep(t / shots.FADE_IN)
        if fade > 0.001:
            canvas.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Color4f=overlays.colour(INK, fade)))
        return self.surface

    def bgra(self, t: float) -> bytes:
        return self.draw(t).toarray().tobytes()


def measure(path: Path) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) of a file's audio, through ffmpeg."""
    report = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
                             "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, check=False).stderr
    loud = re.findall(r"I:\s+(-?[\d.]+|-?inf) LUFS", report)
    peak = re.findall(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", report)
    number = lambda v: float(v[-1]) if v and "inf" not in v[-1] else None
    return {"lufs": number(loud), "true_peak": number(peak)}


def narration_gain(path: Path) -> tuple[float, dict]:
    """One static gain: toward -16 LUFS, never past -1.5 dBTP. Silence gets none."""
    levels = measure(path)
    if levels["lufs"] is None or levels["true_peak"] is None:
        return 0.0, levels
    gain = min(LUFS_TARGET - levels["lufs"], PEAK_CEILING - levels["true_peak"])
    return round(max(-24.0, min(24.0, gain)), 2), levels


def narration_filter(path: Path) -> tuple[str, float, dict, bool]:
    """(ffmpeg chain, gain in dB, measured levels, limited): the static gain alone when it reaches -19 LUFS,
    otherwise a gain toward -17.5 LUFS and a transparent peak limiter below -1.9 dBFS. That is the quiet,
    peaky capture of ChatGPT Read aloud: a gain that keeps its loudest word under the ceiling stops near
    -26 LUFS. The limiter only shaves brief peaks; tempo and pitch are never touched."""
    gain, levels = narration_gain(path)
    if levels["lufs"] is None or levels["lufs"] + gain >= LUFS_FLOOR:
        return f"volume={gain}dB", gain, levels, False
    boosted = round(min(24.0, LIMITED_TARGET - levels["lufs"]), 2)
    return f"volume={boosted}dB,{LIMITER}", boosted, levels, True


def _chunk(job: tuple) -> str:
    run, first, last, out = job
    stage = Stage(Path(run))
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-threads", "3", "-x264-params", "keyint=60",
               "-an", out]
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    for number in range(first, last):
        encoder.stdin.write(stage.bgra(number / FPS))
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise SystemExit(f"ffmpeg failed on frames {first}-{last}")
    return out


def render(run: Path, out: Path, workers: int) -> None:
    problems = validate(run)
    if problems:
        raise SystemExit("cannot render:\n  " + "\n  ".join(problems))
    started = time.time()
    episode = load_json(run / "episode.json")
    planned = shots.plan(episode, load_json(run / "timeline.json"))
    total = planned["duration"]
    frames = round(total * FPS)
    chain, gain, levels, limited = narration_filter(run / "narration.wav")
    size = round(min(60, max(10, total / (workers * 2))) * FPS)
    bounds = [(first, min(first + size, frames)) for first in range(0, frames, size)]
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        folder = Path(temporary)
        jobs = [(str(run), first, last, str(folder / f"part-{n:04d}.mp4")) for n, (first, last) in enumerate(bounds)]
        done = 0
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for _ in pool.map(_chunk, jobs):
                done += 1
                print(f"chunk {done}/{len(jobs)} ({time.time() - started:.0f} s)", flush=True)
        listing = folder / "parts.txt"
        listing.write_text("".join(f"file '{job[3]}'\n" for job in jobs), encoding="utf-8")
        graph = f"[1:a]{chain},apad=whole_dur={total:.3f}[a]"
        result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                                 "-i", str(listing), "-i", str(run / "narration.wav"), "-filter_complex", graph,
                                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                                 "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)], check=False)
        if result.returncode:
            raise SystemExit("ffmpeg could not join the parts and the narration")
    final = measure(out)
    write_json(run / "render_manifest.json", {
        "duration": round(total, 3), "fps": FPS, "size": [W, H], "video": out.name, "gain_db": gain, "limited": limited,
        "narration_loudness": levels, "output_loudness": final, "render_seconds": round(time.time() - started, 1),
        "shots": [{"scene": s["id"], "type": s["type"], "frame": shot["frame"], "move": shot["move"],
                   "start": round(shot["start"], 3), "end": round(shot["end"], 3)}
                  for s in planned["scenes"] for shot in s["shots"]]})
    print(f"rendered {out} ({total:.1f} s) in {time.time() - started:.0f} s; gain {gain} dB, output {final}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate").add_argument("run", type=Path)
    one = sub.add_parser("frame")
    one.add_argument("run", type=Path)
    one.add_argument("--at", type=float, required=True)
    one.add_argument("--out", type=Path, required=True)
    full = sub.add_parser("render")
    full.add_argument("run", type=Path)
    full.add_argument("--out", type=Path)
    full.add_argument("--workers", type=int, default=min(6, max(1, (os.cpu_count() or 2) // 2)))
    thumb = sub.add_parser("thumbnail")
    thumb.add_argument("run", type=Path)
    thumb.add_argument("--words", required=True)
    thumb.add_argument("--accent", default="")
    thumb.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    run = run_folder(options.run)
    if options.command == "validate":
        problems = validate(run)
        for problem in problems:
            print("PROBLEM:", problem)
        print("render validate:", f"{len(problems)} problem(s)" if problems else "ok")
        return 1 if problems else 0
    if options.command == "frame":
        stage = Stage(run)
        options.out.parent.mkdir(parents=True, exist_ok=True)
        stage.draw(options.at).makeImageSnapshot().save(str(options.out), skia.kPNG)
        print("frame:", options.out)
        return 0
    if options.command == "thumbnail":
        count = len(options.words.split())
        if not 2 <= count <= 4:
            raise SystemExit("a thumbnail carries two to four words")
        out = options.out or run / "thumbnail.png"
        overlays.thumbnail(run / "art" / "thumbnail.png", options.words, options.accent, out)
        print("thumbnail:", out)
        return 0
    render(run, options.out or run / "video.mp4", max(1, options.workers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
