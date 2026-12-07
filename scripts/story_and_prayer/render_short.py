"""Render the vertical Short of a Story & Prayer episode from its own takes and its own image.

    python3 scripts/story_and_prayer/render_short.py validate RUN
    python3 scripts/story_and_prayer/render_short.py frame RUN --at 12.5 --out f.png
    python3 scripts/story_and_prayer/render_short.py render RUN [--out RUN/short/short.mp4]

The Short is the episode's cold open plus its turn (format, section 6). `RUN/short/` holds
`narration.json` (the sentences cut from the episode, a `ref` key on a sentence that quotes
Scripture), `narration.wav` and `timeline.json` (written by `narrate_chatgpt.py RUN/short/narration.json`,
or by `narrate_gemini.py` with its `voice/` takes) and `background.png` (`make_art.py short-image`).

1080x1920, 30 fps, H.264 yuv420p CRF 18, AAC 192 kb/s 48 kHz. One slow push-in on the image, the
sentence being spoken burned in as subtitles (a quoted verse in Candle Glow with its reference), the
emblem on top. The narration gets one static gain toward -16 LUFS with the true peak under
-1.5 dBTP, plus a transparent peak limiter only when the capture is too quiet for that (see
`render_stills.narration_filter`); no compressor, tempo or pitch change. It never uploads or schedules.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import skia
from PIL import Image, ImageFilter

try:
    import cv2
except ImportError:  # pragma: no cover - skia alone is slower but identical in look
    cv2 = None

import overlays
import render_stills
from common import GLOW, GOLD, INK, VELLUM, load_json, run_folder, write_json
from shots import smoothstep

W, H = 1080, 1920
FPS = 30
CAPTION_CENTER = 1385        # the quiet lower third of the background; Shorts UI covers the last 380 px
CAPTION_WIDTH = 900
FADE_IN, FADE_OUT = 0.5, 0.6
LEAD, TRAIL = 0.08, 0.12     # a subtitle appears a moment before its voice and stays a moment after
ZOOM, FOCUS = 0.10, (0.40, 0.46)
MIN_SECONDS, MAX_SECONDS = 35.0, 55.0


def finish_layer() -> skia.Image:
    """Soft vignette plus a faint static paper grain, the same look as the episode at 1080x1920."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.414
    vignette = 0.42 * np.clip((r - 0.45) / 0.55, 0, 1) ** 1.6
    noise = np.random.default_rng(7).normal(0, 1, (H, W)).astype(np.float32)
    noise = np.asarray(Image.fromarray(((noise * 40) + 128).clip(0, 255).astype(np.uint8))
                       .filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) - 128
    noise /= max(noise.std(), 1e-3)
    grain = np.clip(np.abs(noise) * 0.022, 0, 0.07)
    light = (noise > 0).astype(np.float32) * 255
    alpha = grain + vignette * (1 - grain)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., :3] = (light * grain)[..., None].round().astype(np.uint8)
    rgba[..., 3] = (alpha * 255).round().astype(np.uint8)
    return skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


def balanced(text: str, size: float, width: float, max_lines: int) -> tuple[float, list[str]]:
    """The wrapped lines of a caption, narrowed until they are even: no last line of a single short word."""
    size, lines = overlays.wrap(text, size, width, max_lines)
    count, narrow = len(lines), width
    while count > 1 and narrow > width * 0.55:
        again = overlays.wrap(text, size, narrow - 24, max_lines)
        if again[0] != size or len(again[1]) != count:
            break
        narrow, lines = narrow - 24, again[1]
    return size, lines


def problems(run: Path) -> list[str]:
    folder = run / "short"
    found = []
    for name in ("narration.json", "narration.wav", "timeline.json", "background.png"):
        if not (folder / name).is_file():
            found.append(f"missing short/{name}")
    if found:
        return found
    script = load_json(folder / "narration.json")
    timeline = load_json(folder / "timeline.json")
    if not (folder / "narrate-chatgpt.json").is_file():      # a one-pass narration has no per-sentence takes
        for sentence in script["sentences"]:
            if not (folder / "voice" / f"{sentence['id']}.wav").is_file():
                found.append(f"no take for {sentence['id']}")
    if [s["id"] for s in script["sentences"]] != [s["id"] for s in timeline["sentences"]]:
        found.append("timeline.json does not match narration.json: assemble the narration again")
    letters = sum(ch.isalpha() for s in script["sentences"] for ch in s["text"])
    if not letters:
        found.append("the Short has no text")
    return found


class Stage:
    """Draws any frame of the Short."""

    def __init__(self, run: Path):
        folder = run / "short"
        self.script = load_json(folder / "narration.json")
        self.timeline = load_json(folder / "timeline.json")
        self.total = float(self.timeline["duration"])
        source = Image.open(folder / "background.png").convert("RGB")
        self.size = source.size
        self.rgba = np.ascontiguousarray(np.dstack(
            [np.asarray(source), np.full((source.height, source.width), 255, np.uint8)]))
        self.image = skia.Image.fromarray(self.rgba, colorType=skia.kRGBA_8888_ColorType,
                                          alphaType=skia.kOpaque_AlphaType)
        self.finish = finish_layer()
        fade = [overlays.colour(INK, 0.0).toColor(), overlays.colour(INK, 0.72).toColor()]
        self.scrim = skia.GradientShader.MakeLinear([(0, 1120), (0, 1420)], fade)   # keeps the captions readable
        self.surface = skia.Surface(W, H)
        ledger = run / "scripture.json"
        refs = {e["id"]: e["ref"] for e in load_json(ledger).get("entries", [])} if ledger.is_file() else {}
        self.refs = {s["id"]: refs.get(s["ref"], s["ref"]) for s in self.script["sentences"] if s.get("ref")}
        starts = [s["start"] for s in self.timeline["sentences"]]
        self.cues = []
        for index, cue in enumerate(self.timeline["sentences"]):
            end = cue["end"] + TRAIL
            if index + 1 < len(starts):
                end = min(end, starts[index + 1] - 0.02)
            self.cues.append({"id": cue["id"], "text": cue["text"], "start": max(0.0, cue["start"] - LEAD), "end": end})

    def crop(self, t: float) -> tuple[float, float, float, float]:
        """A slow push-in toward the figure; the box always keeps the frame's 9:16 shape inside the image."""
        iw, ih = self.size
        u = smoothstep(min(1.0, max(0.0, t / self.total)))
        width = min(iw, ih * W / H) / (1 + ZOOM * u)
        height = width * H / W
        cx = iw * (0.5 + (FOCUS[0] - 0.5) * u)
        cy = ih * (0.5 + (FOCUS[1] - 0.5) * u)
        x0 = min(max(cx - width / 2, 0), iw - width)
        y0 = min(max(cy - height / 2, 0), ih - height)
        return x0, y0, x0 + width, y0 + height

    def draw_background(self, canvas, t: float) -> None:
        x0, y0, x1, y1 = self.crop(t)
        if cv2 is None:
            canvas.drawImageRect(self.image, skia.Rect.MakeLTRB(x0, y0, x1, y1), skia.Rect.MakeWH(W, H),
                                 skia.SamplingOptions(skia.CubicResampler.Mitchell()), skia.Paint())
            return
        sx, sy = W / (x1 - x0), H / (y1 - y0)
        matrix = np.float64([[sx, 0, (0.5 - x0) * sx - 0.5], [0, sy, (0.5 - y0) * sy - 0.5]])
        warped = cv2.warpAffine(self.rgba, matrix, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        canvas.drawImage(skia.Image.fromarray(warped, colorType=skia.kRGBA_8888_ColorType,
                                              alphaType=skia.kOpaque_AlphaType), 0, 0)

    def draw_caption(self, canvas, cue: dict, t: float) -> None:
        alpha = min(1.0, (t - cue["start"]) / 0.12, (cue["end"] - t) / 0.12 + 0.0001)
        alpha = max(0.0, min(1.0, alpha))
        quote = cue["text"].lstrip().startswith(("\"", "“"))
        text = re.sub(r"(^|[\s(])\"", "\\1\u201c", cue["text"]).replace("\"", "\u201d")
        size, lines = balanced(text, 68, CAPTION_WIDTH, 4)
        height = size * 1.3
        top = CAPTION_CENTER - height * len(lines) / 2
        colour = GLOW if quote else VELLUM
        for number, line in enumerate(lines):
            overlays.draw_text(canvas, line, W / 2, top + height * number + size * 0.85,
                               overlays.font(size), colour, alpha, align="center")
        ref = self.refs.get(cue["id"])
        if ref:
            overlays.draw_text(canvas, ref.upper(), W / 2, top - size * 0.55, overlays.font(32, True), GOLD,
                               alpha * 0.95, tracking=7, align="center")

    def draw(self, t: float) -> skia.Surface:
        canvas = self.surface.getCanvas()
        canvas.clear(skia.Color(*INK))
        self.draw_background(canvas, t)
        canvas.drawImage(self.finish, 0, 0)
        canvas.drawRect(skia.Rect.MakeLTRB(0, 1120, W, H), skia.Paint(Shader=self.scrim))
        overlays.draw_emblem(canvas, W / 2, 170, 112, alpha=0.92, align="center")
        overlays.draw_text(canvas, "STORY & PRAYER", W / 2, 322, overlays.font(30, True), GOLD, 0.85,
                           tracking=8, align="center")
        for cue in self.cues:
            if cue["start"] <= t <= cue["end"]:
                self.draw_caption(canvas, cue, t)
        fade = max(1 - smoothstep(t / FADE_IN), 1 - smoothstep((self.total - t) / FADE_OUT))
        if fade > 0.001:
            canvas.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Color4f=overlays.colour(INK, fade)))
        return self.surface

    def bgra(self, t: float) -> bytes:
        return self.draw(t).toarray().tobytes()


def render(run: Path, out: Path) -> dict:
    found = problems(run)
    if found:
        raise SystemExit("cannot render the Short:\n  " + "\n  ".join(found))
    started = time.time()
    stage = Stage(run)
    total = stage.total
    if not MIN_SECONDS <= total <= MAX_SECONDS:
        print(f"note: the Short lasts {total:.1f} s; the protocol aims at {MIN_SECONDS:.0f} to {MAX_SECONDS:.0f} s. "
              "Duration is a target: the narration is never cut or sped up for it.", flush=True)
    chain, gain, levels, limited = render_stills.narration_filter(run / "short" / "narration.wav")
    frames = round(total * FPS)
    out.parent.mkdir(parents=True, exist_ok=True)
    graph = f"[1:a]{chain},apad=whole_dur={total:.3f}[a]"
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(run / "short" / "narration.wav"),
               "-filter_complex", f"[0:v]scale=out_color_matrix=bt709:out_range=tv[v];{graph}",
               "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart",
               str(out)]
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    for number in range(frames):
        encoder.stdin.write(stage.bgra(number / FPS))
        if number % 300 == 299:
            print(f"frame {number + 1}/{frames} ({time.time() - started:.0f} s)", flush=True)
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise SystemExit("ffmpeg failed while encoding the Short")
    final = render_stills.measure(out)
    manifest = {"duration": round(total, 3), "fps": FPS, "size": [W, H], "video": out.name, "gain_db": gain, "limited": limited,
                "narration_loudness": levels, "output_loudness": final, "render_seconds": round(time.time() - started, 1),
                "sentences": [c["id"] for c in stage.cues], "uploaded": False}
    write_json(run / "short" / "render_manifest.json", manifest)
    print(f"rendered {out} ({total:.1f} s) in {time.time() - started:.0f} s; gain {gain} dB, output {final}")
    return manifest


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
    options = parser.parse_args(argv)
    run = run_folder(options.run)
    if options.command == "validate":
        found = problems(run)
        for problem in found:
            print("PROBLEM:", problem)
        print("short validate:", f"{len(found)} problem(s)" if found else "ok")
        return 1 if found else 0
    if options.command == "frame":
        stage = Stage(run)
        options.out.parent.mkdir(parents=True, exist_ok=True)
        stage.draw(options.at).makeImageSnapshot().save(str(options.out), skia.kPNG)
        print("frame:", options.out)
        return 0
    render(run, options.out or run / "short" / "short.mp4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
