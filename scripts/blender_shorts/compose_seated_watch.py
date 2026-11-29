"""Animate the sky and fire in a locked engraving, then composite the atmospheric pass."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from encode_watch import h264_loop_options, verify_video


WIDTH, HEIGHT, FPS = 1920, 1080, 30
FIRE_X, FIRE_Y, FIRE_W, FIRE_H = 840, 776, 144, 236


def ramp(distance: str, width: float) -> str:
    return f"clip(({distance})/{width},0,1)"


def matte(label: str, width: int, height: int, factors: list[str]) -> str:
    # The matte is evaluated once. Each plane gets the same mask for a neutral blend.
    opacity = "*".join(["255", *factors])
    return (f"nullsrc=s={width}x{height}:r={FPS},format=gray,trim=end_frame=1,"
            f"geq=lum='{opacity}',format=gbrp,loop=loop=-1:size=1:start=0,setpts=N[{label}]")


def composition(seconds: int) -> str:
    sky_edge = ".317-.108*exp(-pow((X/W-.752)/.103,2))-.081*exp(-pow((X/W-.361)/.039,2))"
    sky_matte = matte("skymatte", WIDTH, HEIGHT, [
        ramp("X/W-.333", .083), ramp(".963-X/W", .07), ramp("Y/H-.047", .048),
        ramp(f"{sky_edge}-Y/H", .056),
    ])
    fire_matte = matte("firematte", FIRE_W, FIRE_H, [
        "exp(-pow((X-66)/38,2))", ramp("Y-2", 12), ramp("126-Y", 42),
        ramp("X-4", 18), ramp("138-X", 19),
    ])
    phase = f"(2*PI*t/{seconds})"
    sky_angle = f".037*sin({phase})+.012*sin(2*{phase}+.53)+.004*sin(3*{phase}-.42)"
    flame_angle = f".063*sin(40*{phase})+.028*sin(50*{phase}+.62)"
    return ";\n".join([
        f"[0:v]scale={WIDTH}:{HEIGHT}:flags=lanczos,setsar=1,format=gbrp,"
        f"loop=loop=-1:size=1:start=0,settb=1/{FPS},setpts=N,split=3[plate][cloud][fire]",
        sky_matte,
        f"[cloud]rotate=a='{sky_angle}':fillcolor=black:bilinear=1[cloudmotion]",
        "[plate][cloudmotion][skymatte]maskedmerge[landscape]",
        fire_matte,
        f"[fire]crop={FIRE_W}:{FIRE_H}:{FIRE_X}:{FIRE_Y},split[firebase][flame]",
        f"[flame]rotate=a='{flame_angle}':fillcolor=black:bilinear=1[flamemotion]",
        "[firebase][flamemotion][firematte]maskedmerge[firepatch]",
        f"[landscape][firepatch]overlay=x={FIRE_X}:y={FIRE_Y}:format=gbrp[scene]",
        f"[1:v]fps={FPS},scale={WIDTH}:{HEIGHT}:flags=bicubic,format=gbrap[atmosphere]",
        "[scene][atmosphere]overlay=format=gbrp:alpha=straight,"
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[video]",
    ])


def encode(art: Path, atmosphere: Path, output: Path, seconds: int, crf: int) -> dict:
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    frames = seconds * FPS
    with tempfile.TemporaryDirectory(prefix="seated-watch-", dir=output.parent) as directory:
        staging = Path(directory)
        graph = staging / "composite.ffmpeg"
        graph.write_text(composition(seconds), encoding="utf-8")
        scratch = staging / "video.mp4"
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-n", "-framerate", str(FPS), "-i", str(art),
            "-i", str(atmosphere), "-filter_complex_threads", "7", "-filter_complex_script", str(graph),
            "-map", "[video]", "-frames:v", str(frames), "-an", *h264_loop_options(frames, crf), str(scratch),
        ]
        subprocess.run(command, check=True, timeout=900)
        details = verify_video(scratch, {"width": WIDTH, "height": HEIGHT, "fps": FPS, "frames": frames})
        os.link(scratch, output)
    return details


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=Path, required=True)
    parser.add_argument("--atmosphere", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=120, help="Use a shorter cycle to review a test pass")
    parser.add_argument("--crf", type=int, default=17)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 120 or not 0 <= args.crf <= 30:
        parser.error("use 1 to 120 seconds and a CRF between zero and 30")
    print(json.dumps(encode(args.art, args.atmosphere, args.output, args.seconds, args.crf), indent=2), flush=True)


if __name__ == "__main__":
    main()
