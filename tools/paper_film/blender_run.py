"""Find Blender and run the stage script in it (never import bpy outside Blender)."""

import os
import shutil
import subprocess
from pathlib import Path

RENDER = Path(__file__).resolve().parent / "blender" / "render.py"
ROOT = Path(__file__).resolve().parents[2]
NVIDIA_EGL = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
MINIMUM = (4, 2)


class BlenderMissing(RuntimeError):
    pass


def find():
    """Path of a usable Blender: PAPER_FILM_BLENDER, then PATH, then the usual unpack folders."""
    candidates = [os.environ.get("PAPER_FILM_BLENDER"), shutil.which("blender")]
    for folder in (ROOT / ".local" / "blender", Path.home() / "blender", Path("/opt"), Path("/tmp")):
        if folder.is_dir():
            candidates += sorted((str(path) for path in folder.glob("*blender*/blender")), reverse=True)
            candidates += sorted((str(path) for path in folder.glob("*blender*/*/blender")), reverse=True)
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise BlenderMissing(
        "Blender 4.2 or newer was not found. Unpack an official Blender LTS build and point PAPER_FILM_BLENDER at its "
        "'blender' file (see docs/paper-film/README.md, 'Install once').")


def version(binary):
    text = subprocess.run([binary, "--version"], capture_output=True, text=True, check=False).stdout
    for line in text.splitlines():
        if line.startswith("Blender "):
            parts = line.split()[1].split(".")
            return int(parts[0]), int(parts[1])
    return (0, 0)


def environment():
    """Render on the NVIDIA card when the machine has one: the integrated GPU is about ten times slower."""
    env = dict(os.environ)
    if shutil.which("nvidia-smi") and Path(NVIDIA_EGL).is_file():
        env.setdefault("__NV_PRIME_RENDER_OFFLOAD", "1")
        env.setdefault("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
        env.setdefault("__EGL_VENDOR_LIBRARY_FILENAMES", NVIDIA_EGL)
    return env


def command(arguments):
    binary = find()
    if version(binary) < MINIMUM:
        raise BlenderMissing(f"{binary} is older than Blender {MINIMUM[0]}.{MINIMUM[1]}; the EEVEE renderer it needs is missing.")
    return [binary, "-b", "--factory-startup", "--python", str(RENDER), "--", *[str(value) for value in arguments]]


def run(arguments, workers=1, log=print):
    """Run the stage script; with ``workers`` > 1 the shot list is split with --part i/n. Returns the printed lines."""
    env = environment()
    jobs = []
    for index in range(max(1, workers)):
        extra = ["--part", f"{index}/{workers}"] if workers > 1 else []
        jobs.append(subprocess.Popen(command(list(arguments) + extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env))
    lines = []
    for job in jobs:
        for line in job.stdout:
            line = line.rstrip()
            if line.startswith(("PLATES", "NATIVE", "FAILED", "CATALOG", "SHEET", "STILL")) or "Error" in line:
                lines.append(line)
                log(line)
        job.wait()
    return lines
