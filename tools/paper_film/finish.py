"""The last steps: join picture and sound, prove the export is right, cut the cover and the thumbnail."""

import json
import math
import subprocess
import wave
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .direction import FPS

RATE = 48_000
THUMBNAIL = (1280, 720)
LOOKS = {
    #          contrast, saturation, bloom, vignette, shadow tint (r, g, b), highlight tint (r, g, b), gamma
    "night": (1.22, 1.30, 0.10, 0.42, (0.92, 0.99, 1.08), (1.05, 0.97, 0.86), 1.0),
    "warm": (1.16, 1.26, 0.10, 0.30, (1.03, 0.99, 0.97), (1.06, 0.98, 0.88), 1.0),
    "interior": (1.14, 1.28, 0.12, 0.26, (1.03, 0.99, 0.98), (1.07, 0.98, 0.88), 0.82),   # lifts lamp-lit rooms
    "dawn": (1.14, 1.20, 0.08, 0.32, (0.98, 0.99, 1.03), (1.05, 0.99, 0.92), 1.0),
    "day": (1.12, 1.22, 0.06, 0.24, (0.98, 1.0, 1.03), (1.03, 1.0, 0.95), 1.0),
}


def probe(path):
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                     check=True, capture_output=True, text=True).stdout)


# ----------------------------------------------------------------------------- assemble

def assemble(project, output, crf="17", preset="medium", log=print, reencode=False):
    """Chunks + mix -> MP4 (H.264 High, AAC 256k, 30 fps, no subtitle track), checked before it replaces the target.

    Chunks written by the current compositor are already at delivery quality, so the picture is copied, not
    encoded a second time (faster, and one generation of compression instead of two). ``reencode`` forces the
    old behaviour; it also happens by itself when a chunk comes from an older compositor.
    """
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    chunks, line = project.work / "chunks", project.line
    count = math.ceil(line.frames / (30.0 * FPS))
    rows, frames, final = [], 0, not reencode
    for chunk in range(count):
        note = chunks / f"{chunk:03d}.json"
        if not note.is_file():
            raise SystemExit(f"chunk {chunk} is not rendered; run the 'compose' step again")
        covered = json.loads(note.read_text())
        final = final and bool(covered.get("final"))
        frames += covered["last"] - covered["first"]
        rows.append(f"file '{chunks / covered.get('file', f'{chunk:03d}.mkv')}'")
    if frames != line.frames:
        raise SystemExit(f"the chunks hold {frames} frames but the timeline needs {line.frames}: the shot list or the narration "
                         "changed after 'compose'; run 'compose --force'")
    listing = project.work / "chunks.txt"
    listing.write_text("\n".join(rows) + "\n")
    width, height = project.size
    temporary = output.with_name(output.stem + ".part.mp4")
    if final:
        picture = ["-f", "concat", "-safe", "0", "-i", str(listing)]
        video = ["-c:v", "copy"]
    else:
        picture = ["-f", "concat", "-safe", "0", "-r", str(FPS), "-i", str(listing)]
        video = ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
                 "-r", str(FPS), "-g", "60", "-bf", "2", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-v", "warning", "-y", *picture, "-i", str(project.work / "audio" / "mix.wav"),
         "-map", "0:v:0", "-map", "1:a:0", *video,
         "-af", "alimiter=limit=0.84:attack=3:release=80:level=false", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
         "-frames:v", str(line.frames), "-movflags", "+faststart", str(temporary)], check=True)
    info = probe(temporary)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    wrong = []
    if (video["width"], video["height"]) != (width, height):
        wrong.append(f"resolution {video['width']}x{video['height']}")
    if Fraction(video["avg_frame_rate"]) != FPS or Fraction(video["r_frame_rate"]) != FPS:
        wrong.append("frame rate")
    if int(video["nb_frames"]) != line.frames:
        wrong.append(f"frame count {video['nb_frames']}")
    if abs(float(audio["duration"]) - float(video["duration"])) > 0.05:
        wrong.append(f"audio {audio['duration']}s against video {video['duration']}s")
    if [s["codec_type"] for s in info["streams"]] != ["video", "audio"]:
        wrong.append("unexpected streams (the film must carry no subtitle track)")
    if wrong:
        raise SystemExit("export check failed: " + ", ".join(wrong))
    temporary.replace(output)
    report = {"path": str(output), "frames": int(video["nb_frames"]), "seconds": round(float(video["duration"]), 3),
              "size": f"{width}x{height}", "fps": video["avg_frame_rate"], "bytes": int(info["format"]["size"])}
    log(json.dumps(report))
    return report


# ----------------------------------------------------------------------------- verify

def _frames(path, first, count):
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, first - 30) / FPS:.6f}", "-i", str(path),
         "-vf", f"select=gte(n\\,{min(30, first)}),scale=160:160", "-frames:v", str(count), "-vsync", "0", "-f", "rawvideo",
         "-pix_fmt", "gray", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, 160, 160).astype(np.float32)


def verify(project, path, log=print):
    """Does it open, does it decode cleanly, is the voice where the edit put it, do the cuts land on their frames?"""
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    log(f"container {info['format']['format_name']}: {video['width']}x{video['height']} {video['avg_frame_rate']} fps, "
        f"{video['nb_frames']} frames, {float(info['format']['duration']):.2f}s, {int(info['format']['size']) / 1e6:.1f} MB")
    decode = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True)
    clean = decode.returncode == 0 and not decode.stderr.strip()
    log("full decode: " + ("clean" if clean else decode.stderr.strip()[:300]))
    result = {"decode_clean": clean, "voice_offset_ms": None, "cuts_exact": None}
    reference = project.work / "audio" / "voice_timeline.wav"
    line = project.line
    if reference.is_file() and line.paragraphs:
        audio = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                               check=True, capture_output=True).stdout
        mixed = np.frombuffer(audio, dtype=np.float32)
        with wave.open(str(reference), "rb") as source:
            voice = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
        picks = sorted({0, len(line.paragraphs) // 3, 2 * len(line.paragraphs) // 3, len(line.paragraphs) - 1})
        worst = 0.0
        for p in picks:
            centre = line.start(p) + 1.0
            a, b = max(0, int((centre - 1.5) * RATE)), int((centre + 1.5) * RATE)
            reach = int(0.4 * RATE)
            if a - reach < 0 or b + reach > min(len(mixed), len(voice)):
                continue
            correlation = np.correlate(mixed[a - reach:b + reach][::8], voice[a:b][::8], mode="valid")
            lag = (int(np.argmax(correlation)) * 8 - reach) / RATE
            worst = max(worst, abs(lag))
            log(f"voice at paragraph {p} (film {line.start(p):.2f}s): offset {lag * 1000:+.1f} ms")
        result["voice_offset_ms"] = round(worst * 1000, 1)
        log(f"voice offset, worst case: {worst * 1000:.1f} ms")
    cuts = [s for s in project.shots()[1:] if s.get("trans", ("cut",))[0] == "cut"]
    picked = cuts[:: max(1, len(cuts) // 12)] if cuts else []
    exact = 0
    for spec in picked:
        expected = int(np.ceil(spec["start"] * FPS - 1e-6))
        clip = _frames(path, expected - 4, 9)
        change = np.abs(np.diff(clip, axis=0)).mean(axis=(1, 2))
        found = expected - 4 + int(np.argmax(change)) + 1
        exact += found == expected
        log(f"cut to {spec['id']}: expected frame {expected}, found {found}")
    if picked:
        result["cuts_exact"] = f"{exact}/{len(picked)}"
        log(f"cuts on the expected frame: {exact}/{len(picked)}")
    return result


# ----------------------------------------------------------------------------- cover and thumbnail

def _frame(path, number, size=None):
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    width, height = int(video["width"]), int(video["height"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vf", f"select=eq(n\\,{number})", "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)


def cover(path, out, seconds, log=print):
    """Save the film's own frame at ``seconds`` as PNG and prove it is that exact frame."""
    number = int(round(seconds * FPS))
    stamp = number / FPS
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{stamp:.6f}", "-i", str(path), "-frames:v", "1", "-update", "1",
                    "-pix_fmt", "rgb24", str(out)], check=True)
    saved = np.asarray(Image.open(out).convert("RGB")).astype(int)
    again = _frame(path, number).astype(int)
    difference = np.abs(saved - again)
    log(f"cover {out}: {saved.shape[1]}x{saved.shape[0]} from frame {number} at {int(stamp // 60)}:{stamp % 60:05.2f}; "
        f"difference to that frame: max {int(difference.max())}, mean {difference.mean():.4f}")
    if difference.max() > 2:
        raise SystemExit("the cover does not match the chosen frame")
    return {"frame": number, "seconds": round(stamp, 3), "max_difference": int(difference.max())}


def crop_16_9(image, box):
    """Cut the fractional box (x0, y0, x1, y1) out of an image array, trimmed evenly to 16:9."""
    height, width = image.shape[:2]
    x0, y0, x1, y1 = box
    w, h = (x1 - x0) * width, (y1 - y0) * height
    if w / h > 16 / 9:
        extra = (w - h * 16 / 9) / 2 / width
        x0, x1 = x0 + extra, x1 - extra
    else:
        extra = (h - w * 9 / 16) / 2 / height
        y0, y1 = y0 + extra, y1 - extra
    return image[int(round(y0 * height)):int(round(y1 * height)), int(round(x0 * width)):int(round(x1 * width))]


def _soften(picture, radius):
    return np.asarray(Image.fromarray((np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius)),
                      dtype=np.float32) / 255.0


def grade(image, look):
    """The thumbnail grade: nothing is painted in, the frame only gets contrast, colour, a soft bloom and sharp edges."""
    contrast, saturation, bloom, vignette, shadows, highlights, gamma = LOOKS[look]
    picture = (image.astype(np.float32) / 255.0) ** gamma
    weights = np.array([0.299, 0.587, 0.114], dtype=np.float32)
    luma = picture @ weights
    keep = np.clip((luma - 0.50) / 0.40, 0, 1)          # contrast only below the lights: wings, flames and faces keep their drawing
    keep = (keep * keep * (3 - 2 * keep))[..., None]
    picture = np.clip(0.42 + (picture - 0.42) * contrast, 0, 1) * (1 - keep) + picture * keep
    luma = (picture @ weights)[..., None]
    picture = picture * ((1 - luma) * np.array(shadows, dtype=np.float32) + luma * np.array(highlights, dtype=np.float32))
    grey = (picture @ weights)[..., None]
    picture = np.clip(grey + (picture - grey) * saturation, 0, 1)
    glow = _soften(np.clip((picture - 0.78) / 0.22, 0, 1) * picture, image.shape[1] / 40)
    picture = 1 - (1 - picture) * (1 - np.clip(glow * bloom * 2.0, 0, 1))
    height, width = picture.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    radius = ((xx / width - 0.5) ** 2 * 1.15 + (yy / height - 0.5) ** 2 * 1.5) * 4
    picture = picture * (1 - vignette * np.clip(radius, 0, 1) ** 1.4)[..., None]
    picture = np.clip(picture + (picture - _soften(picture, 1.6)) * 0.6, 0, 1)
    return (picture * 255 + 0.5).astype(np.uint8)


def thumbnail(path, out, seconds, box=(0.0, 0.0, 1.0, 1.0), look="night", log=print):
    """A 1280x720 YouTube thumbnail cut from one real frame, plus a preview strip at feed and sidebar sizes."""
    number = int(round(seconds * FPS))
    cut = crop_16_9(_frame(path, number), box)
    picture = grade(np.asarray(Image.fromarray(cut).resize(THUMBNAIL, Image.LANCZOS)), look)
    Image.fromarray(picture).save(out, optimize=True)
    strip = Image.new("RGB", (320 + 12 + 168, 180))
    strip.paste(Image.fromarray(picture).resize((320, 180), Image.LANCZOS), (0, 0))
    strip.paste(Image.fromarray(picture).resize((168, 94), Image.LANCZOS), (332, 0))
    preview = str(out).rsplit(".", 1)[0] + ".preview.jpg"
    strip.save(preview, quality=92)
    log(f"thumbnail {out}: 1280x720 from frame {number} at {int(seconds // 60)}:{seconds % 60:05.2f}, crop {tuple(box)}, look {look}; "
        f"check {preview} at small size before using it")
    return {"frame": number, "preview": preview}
