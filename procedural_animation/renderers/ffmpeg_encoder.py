"""FFmpeg integration: raw-frame streaming encoder, hardware probe, chunk concat and audio mux.

Frames are streamed to FFmpeg over a pipe, so no intermediate PNG files exist and the pipe's
back-pressure bounds memory. H.264 via NVENC when it actually works on this machine, libx264
otherwise; one encoder is chosen per render so every chunk is concat-compatible.
"""

from __future__ import annotations

import math
import queue
import re
import shutil
import subprocess
import threading
from functools import lru_cache
from pathlib import Path

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
UNAVAILABLE_NVENC = ("cannot load libcuda", "no nvenc capable devices", "unsupported device",
                     "openencodesessionex failed", "unknown encoder 'h264_nvenc'", "nvenc")

COLOR_TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
SCALE_BT709 = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"


class EncodeError(RuntimeError):
    pass


def ffmpeg_available() -> bool:
    return shutil.which(FFMPEG) is not None and shutil.which(FFPROBE) is not None


@lru_cache(maxsize=4)
def probe_nvenc(width: int = 1080, height: int = 1920) -> bool:
    """True when ``h264_nvenc`` can really encode a frame of this size on this machine."""
    if not ffmpeg_available():
        return False
    cmd = [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
           f"color=c=black:s={width}x{height}:d=0.1:r=30", "-frames:v", "1", "-c:v", "h264_nvenc",
           "-f", "null", "-"]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def select_encoder(preference: str, width: int, height: int) -> str:
    """``auto`` | ``nvenc`` | ``libx264`` -> a concrete encoder name that works here."""
    if preference == "libx264":
        return "libx264"
    if preference == "nvenc":
        if not probe_nvenc(width, height):
            raise EncodeError("h264_nvenc was requested but is not usable on this machine")
        return "h264_nvenc"
    if preference != "auto":
        raise ValueError(f"unknown encoder {preference!r}; use auto, nvenc or libx264")
    return "h264_nvenc" if probe_nvenc(width, height) else "libx264"


def video_args(encoder: str, fps: int) -> list[str]:
    gop = str(max(1, fps * 2))
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p2", "-rc", "constqp", "-qp", "21", "-g", gop, "-bf", "0"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", gop, "-bf", "0"]


def alignment(fps: int, internal_fps: int) -> int:
    """Chunk start frames must be multiples of this so internal frames map exactly onto output frames."""
    return fps // math.gcd(fps, internal_fps)


def escape_subtitle_path(path: Path) -> str:
    return str(Path(path).resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "'\\\\''")


def chunk_command(output: Path, *, width: int, height: int, fps: int, internal_fps: int, frames: int,
                  encoder: str, subtitle: Path | None = None, offset: float = 0.0, input_fps: int | None = None) -> list[str]:
    """Command reading BGRA frames at ``internal_fps`` from stdin and writing ``frames`` frames at ``fps``."""
    source_fps = input_fps or internal_fps
    filters = [f"fps={fps}"] if source_fps != fps else []
    if subtitle is not None:
        filters += [f"setpts=PTS+{offset:.6f}/TB", f"subtitles=filename='{escape_subtitle_path(subtitle)}'",
                    "setpts=PTS-STARTPTS"]
    filters.append(SCALE_BT709)
    return [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra",
            "-s", f"{width}x{height}", "-framerate", str(source_fps), "-i", "pipe:0",
            "-vf", ",".join(filters), "-frames:v", str(frames), *video_args(encoder, fps),
            "-pix_fmt", "yuv420p", *COLOR_TAGS, "-an", "-movflags", "+faststart", str(output)]


class FrameEncoder:
    """Context manager around one FFmpeg process fed with raw frames."""

    def __init__(self, command: list[str]):
        self.command = command
        self.proc: subprocess.Popen | None = None

    def __enter__(self) -> "FrameEncoder":
        self.proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        return self

    def write(self, frame) -> None:
        try:
            self.proc.stdin.write(frame)
        except (BrokenPipeError, OSError) as exc:
            raise EncodeError(self._finish_error() or str(exc)) from exc

    def _finish_error(self) -> str:
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        self.proc.wait()
        return self.proc.stderr.read().decode(errors="replace")[-1500:]

    def __exit__(self, exc_type, exc, tb) -> bool:
        try:
            if exc_type is not None:
                self.proc.kill()
                self.proc.wait()
                return False
            self.proc.stdin.close()
            error = self.proc.stderr.read().decode(errors="replace")
            code = self.proc.wait()
            if code != 0:
                raise EncodeError(error[-1500:] or f"ffmpeg exited with {code}")
            return False
        finally:
            for stream in (self.proc.stdin, self.proc.stderr):
                try:
                    stream.close()
                except OSError:
                    pass


class AsyncFrameEncoder:
    """Bounded writer thread: Skia can draw frame N+1 while FFmpeg consumes frame N."""

    def __init__(self, command: list[str], maxsize: int = 2):
        self.command = command
        self.queue = queue.Queue(maxsize=max(1, maxsize))
        self.sink = FrameEncoder(command)
        self.thread: threading.Thread | None = None
        self.error: BaseException | None = None

    def __enter__(self):
        self.sink.__enter__()
        self.thread = threading.Thread(target=self._run, name="procedural-frame-writer", daemon=True)
        self.thread.start()
        return self

    def _run(self) -> None:
        try:
            while True:
                frame = self.queue.get()
                try:
                    if frame is None:
                        return
                    self.sink.write(frame)
                except BaseException as exc:  # handed back to the render worker
                    self.error = exc
                    while True:
                        frame = self.queue.get()
                        if frame is None:
                            return
                finally:
                    self.queue.task_done()
        except BaseException as exc:  # pragma: no cover - defensive thread boundary
            self.error = exc

    def write(self, frame) -> None:
        self.queue.put(bytes(frame))

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.queue.put(None)
        if self.thread is not None:
            self.thread.join()
        if self.error is not None:
            self.sink.__exit__(BaseException, self.error, self.error.__traceback__)
            raise self.error
        return self.sink.__exit__(exc_type, exc, tb)


def concat_and_mux(chunks: list[Path], output: Path, *, audio: Path | None, duration: float,
                   audio_volume: float = 1.0, list_path: Path | None = None) -> None:
    """Stream-copy the chunks together and attach the narration untouched (re-encoded only if a gain applies)."""
    listing = list_path or output.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in chunks), encoding="utf-8")
    cmd = [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
           "-i", str(listing)]
    if audio is not None:
        cmd += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0"]
        if abs(audio_volume - 1.0) < 1e-6 and Path(audio).suffix.lower() in (".aac", ".m4a"):
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-af", f"volume={audio_volume}", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "copy", "-t", f"{duration:.3f}", "-movflags", "+faststart", str(output)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    listing.unlink(missing_ok=True)
    if result.returncode != 0:
        raise EncodeError(result.stderr[-1500:] or "concat/mux failed")


def probe_duration(path: Path) -> float:
    result = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
                             "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def probe_frames(path: Path) -> int:
    result = subprocess.run([FFPROBE, "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                             "stream=nb_read_packets", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                            capture_output=True, text=True)
    try:
        return int(result.stdout.strip())
    except ValueError:
        return 0


def ass_window_events(ass_path: Path, a: float, b: float) -> list[str]:
    """Dialogue lines of an ASS file overlapping ``[a, b)``, used to scope chunk cache keys."""
    pattern = re.compile(r"^Dialogue:\s*\d+,(\d+):(\d+):(\d+)\.(\d+),(\d+):(\d+):(\d+)\.(\d+),")
    out = []
    for line in Path(ass_path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = pattern.match(line)
        if not m:
            continue
        h1, m1, s1, c1, h2, m2, s2, c2 = (int(x) for x in m.groups())
        start, end = h1 * 3600 + m1 * 60 + s1 + c1 / 100, h2 * 3600 + m2 * 60 + s2 + c2 / 100
        if end > a and start < b:
            out.append(line)
    return out


def audio_duration(path: Path) -> float:
    """Exact narration length. ADTS AAC has no reliable container duration, so its packets are scanned."""
    import wave

    try:
        with wave.open(str(path), "rb") as handle:
            if handle.getnframes() > 0:
                return handle.getnframes() / handle.getframerate()
    except (OSError, EOFError, wave.Error):
        pass
    if Path(path).suffix.lower() != ".aac":
        value = probe_duration(path)
        if value > 0:
            return value
    result = subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-i", str(path), "-c", "copy", "-f", "null", "-"],
                            capture_output=True, text=True)
    times = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", result.stderr)
    if result.returncode == 0 and times:
        h, m, s = times[-1]
        return float(h) * 3600 + float(m) * 60 + float(s)
    return 0.0
