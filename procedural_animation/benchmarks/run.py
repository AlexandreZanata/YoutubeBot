"""Real rendering benchmarks. ``python3 -m procedural_animation benchmark [--quick]``.

Measures wall time, effective FPS, peak RSS (parent + workers), CPU and GPU utilisation, output size,
planning time and cache benefit on scenarios of growing complexity. Narration/model inference are
excluded (the audio is a tone fixture): the targets are about rendering. Nothing is estimated; the
JSON written is exactly what was measured on this machine.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .. import RENDERER_VERSION, SCHEMA_VERSION
from ..director.compiler import compile_storyboard
from ..director.planner import DeterministicPlanner
from ..pipeline import RenderOptions, default_workers, render_timeline
from ..renderers import ffmpeg_encoder as enc

CYCLE = [  # (sentence(s), seconds): a balanced story: two stones in, two out, so load stays bounded
    ("He walked along the {env}.", 3.5),
    ("Someone handed him a stone. Be kind, they said.", 4.5),
    ("Another stone arrived. Be strong.", 3.5),
    ("His steps grew shorter. His eyes fell to the ground.", 4.5),
    ("At last, he sat down to rest.", 4.0),
    ("In that silence, he asked a quiet question. Whose life is this?", 5.0),
    ("Slowly, he took one stone off his back and set it down.", 4.5),
    ("He took the other stone off his back and set it down, lighter.", 4.5),
    ("Then he stood up and walked on.", 3.5),
]
ENVS = ("road", "forest", "mountains", "city", "road", "office")


def synthetic_transcript(seconds: float) -> list[dict]:
    """Narration-like segments covering ``seconds`` with a balanced, endlessly repeatable story."""
    segments, t, cycle = [], 0.0, 0
    while t < seconds - 1.0:
        before = len(segments)
        for text, length in CYCLE:
            if t + length > seconds:
                break
            segments.append({"id": f"seg_{len(segments) + 1:04d}", "start": round(t, 2), "end": round(t + length - 0.4, 2),
                             "text": text.format(env=ENVS[cycle % len(ENVS)])})
            t += length
        if len(segments) == before:
            break          # the remaining time is shorter than any segment
        cycle += 1
    return segments


class Sampler:
    """Background sampling of RSS (process tree), system CPU and NVIDIA GPU utilisation."""

    def __init__(self):
        import psutil
        self.psutil = psutil
        self.proc = psutil.Process()
        self.rss, self.cpu, self.gpu, self.vram = 0, [], [], []
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        self.psutil.cpu_percent(None)
        smi = shutil.which("nvidia-smi")
        while not self._stop.is_set():
            try:
                procs = [self.proc] + self.proc.children(recursive=True)
                self.rss = max(self.rss, sum(p.memory_info().rss for p in procs if p.is_running()))
            except self.psutil.Error:
                pass
            self.cpu.append(self.psutil.cpu_percent(None))
            if smi:
                out = subprocess.run([smi, "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True).stdout.strip().split(",")
                if len(out) == 2:
                    self.gpu.append(float(out[0]))
                    self.vram.append(float(out[1]))
            self._stop.wait(0.4)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self.thread.join()

    def summary(self) -> dict:
        avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None
        return {"peak_rss_mb": round(self.rss / 1e6), "cpu_avg_pct": avg(self.cpu), "cpu_peak_pct": max(self.cpu, default=None),
                "gpu_avg_pct": avg(self.gpu), "gpu_peak_pct": max(self.gpu, default=None),
                "vram_peak_mb": max(self.vram, default=None)}


def run_case(name: str, storyboard: dict, seconds: float, width: int, height: int, workdir: Path, *, workers: int | None = None,
             encoder: str = "auto", resume: bool = False, timeline=None, plan_s: float = 0.0) -> dict:
    audio = workdir / f"{name}.aac"
    if not audio.is_file():
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        f"sine=frequency=200:duration={seconds}", "-ac", "1", "-c:a", "aac", "-b:a", "64k", str(audio)], check=True)
    t0 = time.perf_counter()
    if timeline is None:
        timeline = compile_storyboard(storyboard, audio_duration=seconds)
    compile_s = time.perf_counter() - t0
    options = RenderOptions(width=width, height=height, audio=audio, workers=workers, encoder=encoder, resume=resume,
                            cache_dir=workdir / f"{name}.chunks")
    with Sampler() as sampler:
        result = render_timeline(timeline, workdir / f"{name}.mp4", options, run_dir=workdir / f"{name}.run")
    t = result.timings
    cpu_render = sum(c.get("render_s", 0.0) for c in result.chunks)
    drawn_frames = sum(c.get("drawn_frames", 0) for c in result.chunks)
    internal_frames = drawn_frames or result.frames * options.internal_fps / options.fps
    out = {
        "name": name, "video_seconds": round(result.duration, 2), "resolution": f"{width}x{height}",
        "output_frames": result.frames, "scenes": len(timeline.scenes), "chunks": len(result.chunks),
        "encoder": result.encoder, "workers": workers or default_workers(),
        "plan_s": round(plan_s, 3), "compile_s": round(compile_s, 3),
        "render_wall_s": round(t["render_wall_s"], 2), "mux_s": round(t["mux_s"], 2), "total_s": round(t["total_s"], 2),
        "realtime_factor": round(result.duration / max(t["total_s"], 1e-9), 1),
        "render_cpu_s": round(cpu_render, 2),
        "drawing_ms_per_internal_frame": round(1000 * cpu_render / max(internal_frames, 1), 2) if cpu_render else None,
        "effective_output_fps": round(result.frames / max(t["render_wall_s"], 1e-9), 1) if t["render_wall_s"] > 0.01 else None,
        "cached_chunks": result.cached_chunks, "rendered_chunks": result.rendered_chunks,
        "file_mb": round(result.output.stat().st_size / 1e6, 2), **sampler.summary(),
    }
    return out


def machine() -> dict:
    gpu = ""
    if shutil.which("nvidia-smi"):
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True).stdout.strip()
    import psutil
    import skia
    cpu = next((l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")), platform.processor())
    ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    return {"cpu": cpu, "logical_cores": os.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1e9, 1), "gpu": gpu,
            "python": platform.python_version(), "skia_python": skia.__version__, "ffmpeg": ffmpeg,
            "renderer_version": RENDERER_VERSION, "schema_version": SCHEMA_VERSION, "default_workers": default_workers()}


def planned(seconds: float, portrait: bool) -> tuple[dict, float]:
    segments = synthetic_transcript(seconds)
    t0 = time.perf_counter()
    board = DeterministicPlanner(seed=11, portrait=portrait).plan("Benchmark", segments)
    return board, time.perf_counter() - t0


def encode_ceiling(output: str) -> int:
    """Encoder-only throughput: one real frame written repeatedly, so no drawing time is included."""
    from ..core.layout import make_layout  # noqa: F401  (imported to fail early without the package deps)
    from ..renderers.skia_renderer import SkiaRenderer

    board = json.loads((Path(__file__).resolve().parents[1] / "examples" / "the_weight_of_expectations.json").read_text())
    timeline = compile_storyboard(board, audio_duration=46.5)
    rows = []
    work = Path(tempfile.mkdtemp(prefix="procedural-encode-"))
    try:
        for (w, h) in ((1080, 1920), (1920, 1080)):
            renderer = SkiaRenderer(timeline, w, h)
            t0 = time.perf_counter()
            for k in range(60):
                renderer.render_frame(20.0 + k / 15.0)
            draw_ms = (time.perf_counter() - t0) / 60 * 1000
            frame = bytes(renderer.render_frame(20.0))
            for encoder in ("libx264", "h264_nvenc"):
                if encoder == "h264_nvenc" and not enc.probe_nvenc(w, h):
                    continue
                frames = 450   # 30 s at 15 internal fps
                out = work / f"{w}x{h}-{encoder}.mp4"
                cmd = enc.chunk_command(out, width=w, height=h, fps=30, internal_fps=15, frames=frames * 2, encoder=encoder)
                started = time.perf_counter()
                with enc.FrameEncoder(cmd) as sink:
                    for _ in range(frames):
                        sink.write(frame)
                elapsed = time.perf_counter() - started
                rows.append({"resolution": f"{w}x{h}", "encoder": encoder, "internal_frames": frames, "output_frames": frames * 2,
                             "seconds": round(elapsed, 2), "internal_fps_ceiling": round(frames / elapsed, 1),
                             "drawing_ms_per_internal_frame": round(draw_ms, 2),
                             "mb_for_30s": round(out.stat().st_size / 1e6, 2)})
                print(f"[bench] encode {w}x{h} {encoder}: {rows[-1]['internal_fps_ceiling']} internal fps ceiling", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    Path(output).write_text(json.dumps({"machine": machine(), "encode_only": rows,
                                        "note": "one sequential encoder process, a single repeated frame (a best case for the encoder)"}, indent=1))
    return 0


def main(output: str = "benchmark_results.json", quick: bool = False, workers: int | None = None) -> int:
    results: dict = {"machine": machine(), "started": time.strftime("%Y-%m-%d %H:%M:%S"), "cases": [], "notes": [
        "Narration, transcription and language-model inference are excluded (tone fixture audio).",
        "Internal animation 15 fps, exported at 30 fps; subtitles are not burned in (see render_cpu vs wall for encode).",
        "Planner = deterministic baseline director; an LLM director adds model latency not measured here."]}
    work = Path(tempfile.mkdtemp(prefix="procedural-bench-"))
    try:
        demo = json.loads((Path(__file__).resolve().parents[1] / "examples" / "the_weight_of_expectations.json").read_text())
        minimal = {"title": "min", "seed": 1, "characters": {"h": {}}, "scenes": [{
            "id": "a", "start": 0, "end": 15, "environment": "empty_landscape",
            "entities": [{"id": "p", "character": "h", "position": [0.1, 0.78]}],
            "actions": [{"target": "p", "type": "walk", "to": [1.2, 0.78], "start": 0.2, "duration": 12}],
            "camera": [{"type": "follow", "target": "p"}]}]}
        cases = [("A-minimal-15s-9x16", minimal, 15, 1080, 1920),
                 ("B-demo-46s-9x16", demo, demo["narration"]["segments"][-1]["end"] + 0.5, 1080, 1920)]
        short, plan_s = planned(60, True)
        cases.append(("C-short-60s-9x16", short, 60, 1080, 1920, plan_s))
        if not quick:
            long10, plan10 = planned(600, False)
            cases.append(("D-video-10min-16x9", long10, 600, 1920, 1080, plan10))
            long30, plan30 = planned(1800, False)
            cases.append(("E-video-30min-16x9", long30, 1800, 1920, 1080, plan30))
        for case in cases:
            name, board, seconds, w, h = case[:5]
            print(f"[bench] {name} ...", flush=True)
            res = run_case(name, board, seconds, w, h, work, workers=workers, plan_s=case[5] if len(case) > 5 else 0.0)
            results["cases"].append(res)
            print(f"[bench]   {res['video_seconds']}s video in {res['total_s']}s total ({res['realtime_factor']}x realtime), "
                  f"peak {res['peak_rss_mb']} MB", flush=True)
        # cache benefit: identical re-run, then a one-scene edit
        board, name = cases[1][1], "B-demo-46s-9x16"
        again = run_case(name, board, cases[1][2], 1080, 1920, work, workers=workers, resume=True)
        again["name"] = name + " (cached re-run)"
        edited = json.loads(json.dumps(board))
        edited["scenes"][4]["camera"] = [{"type": "follow", "target": "hero", "strength": 0.9}, {"type": "zoom_in", "amount": 0.5}]
        edit = run_case(name, edited, cases[1][2], 1080, 1920, work, workers=workers, resume=True)
        edit["name"] = name + " (one scene edited)"
        results["cases"] += [again, edit]
        # encoder comparison and worker scaling on the 60 s Short
        short_board, _ = planned(60, True)
        for encoder in ("libx264", "nvenc"):
            try:
                row = run_case(f"C-short-60s-{encoder}", short_board, 60, 1080, 1920, work, workers=workers, encoder=encoder)
                row["name"] = f"C-short-60s-9x16 [{encoder}]"
                results["cases"].append(row)
            except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                results["cases"].append({"name": f"C-short-60s-9x16 [{encoder}]", "error": str(exc)[:200]})
        for n in (1, 2, 4, 8):
            row = run_case(f"C-short-60s-w{n}", short_board, 60, 1080, 1920, work, workers=n)
            row["name"] = f"C-short-60s-9x16 [workers={n}]"
            results["cases"].append(row)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    Path(output).write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"[bench] wrote {output}")
    return 0
