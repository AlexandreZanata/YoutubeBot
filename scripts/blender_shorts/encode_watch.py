"""Encode one period of a sampled Blender loop and check its decoded seam."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


def load_sample(directory: Path, tick: int, size: tuple[int, int]) -> Image.Image:
    with Image.open(directory / f"{tick:06d}.png") as sample:
        if sample.size != size:
            raise ValueError(f"sample {tick} is {sample.size}, expected {size}")
        return sample.convert("RGB")


def sample_manifest(directory: Path) -> dict:
    config = json.loads((directory / "samples.json").read_text(encoding="utf-8"))
    ticks = config["ticks"]
    if config["frames"] < 4 or not ticks or ticks[0] != 0 or ticks[-1] != config["frames"]:
        raise ValueError("samples must span one complete period, including its endpoint")
    if any(not 1 <= b - a <= 8 for a, b in zip(ticks, ticks[1:])):
        raise ValueError("sample ticks must increase by one to eight output frames")
    for tick in ticks:
        if not (directory / f"{tick:06d}.png").is_file():
            raise FileNotFoundError(f"missing sample at tick {tick}")
    return config


def stream_frames(directory: Path, config: dict, sink) -> None:
    size = (config["width"], config["height"])
    current = load_sample(directory, 0, size)
    endpoint = load_sample(directory, config["frames"], size)
    if ImageChops.difference(current, endpoint).getbbox() is not None:
        raise ValueError("cyclic source frames differ at ticks zero and the endpoint")
    ticks = config["ticks"]
    for start, finish in zip(ticks, ticks[1:]):
        next_frame = endpoint if finish == ticks[-1] else load_sample(directory, finish, size)
        span = finish - start
        sink.write(current.tobytes())
        for offset in range(1, span):
            sink.write(Image.blend(current, next_frame, offset / span).tobytes())
        current = next_frame


def frame_difference(before: Image.Image, after: Image.Image) -> float:
    return ImageStat.Stat(ImageChops.difference(before, after)).mean[0]


def verify_video(path: Path, config: dict) -> dict:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    streams = json.loads(probe.stdout)["streams"]
    if len(streams) != 1 or streams[0]["codec_type"] != "video":
        raise ValueError("the loop must contain exactly one video stream")
    video = streams[0]
    size = (config["width"], config["height"])
    frames, fps = config["frames"], config["fps"]
    seconds = frames / fps
    if ((video["width"], video["height"]) != size or video["codec_name"] != "h264"
            or Fraction(video["avg_frame_rate"]) != fps or int(video["nb_frames"]) != frames
            or abs(float(video["duration"]) - seconds) > 0.0001):
        raise ValueError("the encoded video does not match its frame count, dimensions, or duration")
    selection = "+".join(f"eq(n\\,{tick})" for tick in (0, 1, frames - 2, frames - 1))
    scan = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path),
         "-vf", f"select={selection},format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"],
        check=True, capture_output=True, timeout=180,
    )
    stride = size[0] * size[1]
    if len(scan.stdout) != stride * 4:
        raise ValueError("could not decode all four frames around the loop boundary")
    first, second, penultimate, last = (
        Image.frombytes("L", size, scan.stdout[i:i + stride]) for i in range(0, len(scan.stdout), stride)
    )
    seam = frame_difference(last, first)
    adjacent = max(frame_difference(first, second), frame_difference(penultimate, last))
    if seam > max(0.6, adjacent * 3 + 0.15):
        raise ValueError(f"the loop boundary has an abrupt image change ({seam:.3f} luma levels)")
    return {"width": size[0], "height": size[1], "fps": fps, "frames": frames, "seconds": seconds,
            "seam_mean_luma": round(seam, 4), "adjacent_mean_luma": round(adjacent, 4)}


def h264_loop_options(frames: int, crf: int) -> list[str]:
    edge = min(4, frames // 2)
    tail = frames - edge
    # Matching intra-frame quality at the join keeps the stipple stable when the decoder restarts.
    seam_zones = f"zones=0,{edge - 1},q=8/{tail},{frames - 1},q=8"
    return [
        "-c:v", "libx264", "-threads:v", "6", "-preset", "fast", "-tune", "grain", "-crf", str(crf),
        "-forced-idr", "1", "-force_key_frames", f"expr:lt(n,{edge})+gte(n,{tail})",
        "-x264-params", seam_zones,
        "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-movflags", "+faststart",
    ]


def encode(directory: Path, destination: Path, crf: int) -> dict:
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    config = sample_manifest(directory)
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{config['width']}x{config['height']}", "-framerate", str(config["fps"]), "-i", "pipe:0",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        *h264_loop_options(config["frames"], crf),
    ]
    with tempfile.TemporaryDirectory(prefix="watch-encode-", dir=destination.parent) as staging:
        scratch = Path(staging) / "loop.mp4"
        with subprocess.Popen([*command, str(scratch)], stdin=subprocess.PIPE) as encoder:
            try:
                stream_frames(directory, config, encoder.stdin)
            except Exception:
                encoder.terminate()
                raise
            finally:
                encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg could not encode the watch loop")
        result = verify_video(scratch, config)
        os.link(scratch, destination)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--crf", type=int, default=17)
    args = parser.parse_args()
    if not 0 <= args.crf <= 30:
        parser.error("choose a CRF between zero and 30")
    manifest = encode(args.samples_dir, args.output, args.crf)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
