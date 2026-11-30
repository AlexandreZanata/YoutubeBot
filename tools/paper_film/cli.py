"""Command line of the Paper Diorama film maker: ``python3 -m tools.paper_film <command>``.

The order of work for one film (docs/paper-film/README.md explains every step):

    check FILM.py                       is the project valid?
    preview FILM.py                     one still per shot on a contact sheet: look before you render
    voice FILM.py --audio A --script S  bring in the narration and time every word
    render FILM.py                      Blender: layers for layered shots, frames for native shots
    compose FILM.py                     the multiplane camera: frames of the whole film
    sound FILM.py                       voice + original music, ambience and effects
    export FILM.py --out FILE.mp4       join, encode, check
    verify FILM.py FILE.mp4             open it, decode it, check sync and cuts

``build`` runs render, compose, sound, export and verify in that order. Nothing here uploads anything.
"""

import argparse
import json
import sys
from pathlib import Path

from . import direction, moments, sound
from .direction import Project

HERE = Path(__file__).resolve().parent


def _project(args):
    return Project(args.film, getattr(args, "work", None))


def _problems(project):
    from . import mixer

    return project.validate() + mixer.problems(project)


def check(args):
    project = _project(args)
    found = _problems(project)
    if found:
        print(f"{len(found)} problem(s) in {project.path.name}:")
        for line in found:
            print("  - " + line)
        return 1
    print(direction.describe(project))
    print("The project is valid.")
    return 0


def preview(args):
    from PIL import Image, ImageDraw

    from . import blender_run

    project = _project(args)
    found = _problems(project)
    if found:
        print("Fix these first:\n  - " + "\n  - ".join(found))
        return 1
    folder = project.work / "preview"
    folder.mkdir(parents=True, exist_ok=True)
    jobs = []
    for spec in project.shots():
        if args.shot and spec["id"] not in args.shot:
            continue
        shot = dict(spec, seconds=spec["length"])
        jobs.append({"name": spec["id"], "shot": shot, "format": project.format, "at": round(spec["length"] * args.at, 2),
                     "out": str(folder / f"{spec['id']}.png"), "percent": 35})
    (folder / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    lines = blender_run.run(["sheet", "--spec", folder / "jobs.json"], workers=args.workers)
    failed = [line for line in lines if "FAILED" in line]
    stills = [(job["name"], Path(job["out"])) for job in jobs if Path(job["out"]).is_file()]
    if stills:
        first = Image.open(stills[0][1])
        cell_w = 270 if first.height > first.width else 480
        cell_h = int(cell_w * first.height / first.width)
        columns = 6 if first.height > first.width else 4
        rows = (len(stills) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * cell_w, rows * (cell_h + 20)), (20, 20, 24))
        draw = ImageDraw.Draw(sheet)
        for index, (name, path) in enumerate(stills):
            column, row = index % columns, index // columns
            sheet.paste(Image.open(path).convert("RGB").resize((cell_w, cell_h)), (column * cell_w, row * (cell_h + 20) + 20))
            draw.text((column * cell_w + 4, row * (cell_h + 20) + 4), name, fill=(255, 255, 255))
        sheet.save(folder / "contact_sheet.jpg", quality=88)
        print(f"contact sheet: {folder / 'contact_sheet.jpg'} ({len(stills)} shots). Open it and check every shot before rendering.")
    for line in failed:
        print(line)
    return 1 if failed else 0


def voice(args):
    from . import narration

    project = _project(args)
    audio = args.audio
    if args.read_aloud:
        audio = narration.read_aloud(project, args.script, args.engine)
    if not audio:
        print("give --audio FILE (a narration you already captured) or --read-aloud (the channel's approved voice)")
        return 1
    narration.prepare(project, audio, args.script)
    project = _project(args)
    narration.time(project)
    project = _project(args)
    print(direction.describe(project))
    return 0


def render(args):
    from . import blender_run

    project = _project(args)
    found = _problems(project)
    if found:
        print("Fix these first:\n  - " + "\n  - ".join(found))
        return 1
    extra = [item for shot in (args.shot or []) for item in ("--shot", shot)] + (["--force"] if args.force else [])
    lines = []
    for command in ("plates", "native"):
        lines += blender_run.run([command, "--project", project.path, "--work", project.work, *extra], workers=args.workers)
    failed = [line for line in lines if line.startswith("FAILED")]
    missing = _missing(project)
    if failed or missing:
        print(f"{len(failed)} shot(s) failed, {len(missing)} still missing: {', '.join(missing[:12])}")
        return 1
    print("every shot is rendered")
    return 0


def _missing(project):
    missing = []
    ordered = project.shots()
    owners = {spec["id"]: spec for spec in ordered}
    for spec in ordered:
        if spec.get("native"):
            if not (project.work / "native" / f"{spec['id']}.done").is_file():
                missing.append(spec["id"])
        elif not project.plates_current(owners[spec.get("plates", spec["id"])]):
            missing.append(spec["id"])
    return missing


def compose(args):
    from . import compose as multiplane

    project = _project(args)
    missing = _missing(project)
    if missing:
        print("these shots are not rendered yet (run 'render'): " + ", ".join(missing[:20]))
        return 1
    failed = multiplane.render(project, force=args.force)
    return 1 if failed else 0


def still(args):
    from . import compose as multiplane

    project = _project(args)
    number = multiplane.still(project, args.shot, args.at, args.out)
    print(f"frame {number} of the film -> {args.out}")
    return 0


def mix(args):
    from . import mixer

    project = _project(args)
    found = mixer.problems(project)
    if found:
        print("Fix these first:\n  - " + "\n  - ".join(found))
        return 1
    mixer.build(project)
    return 0


def export(args):
    from . import finish

    finish.assemble(_project(args), args.out, crf=args.crf, preset=args.preset, reencode=getattr(args, "reencode", False))
    return 0


def verify(args):
    from . import finish

    result = finish.verify(_project(args), args.video)
    bad = not result["decode_clean"] or (result["voice_offset_ms"] or 0) > 40
    return 1 if bad else 0


def build(args):
    from concurrent.futures import ThreadPoolExecutor

    # the sound needs only the narration timing and the processor, so it is mixed while the picture renders on the GPU
    with ThreadPoolExecutor(max_workers=1) as pool:
        sound_job = pool.submit(mix, args)
        for step in (render, compose):
            code = step(args)
            if code:
                return code
        code = sound_job.result()
    if code:
        return code
    code = export(args)
    if code:
        return code
    args.video = args.out
    return verify(args)


def cover(args):
    from . import finish

    finish.cover(args.video, args.out, args.at)
    return 0


def thumbnail(args):
    from . import finish

    box = tuple(float(value) for value in args.crop.split(","))
    finish.thumbnail(args.video, args.out, args.at, box, args.look)
    return 0


def list_moments(args):
    words = [word.lower() for word in args.words]
    shown = 0
    for title, rows in moments.story_index():
        rows = [row for row in rows if all(word in " ".join(row).lower() for word in words)]
        if not rows:
            continue
        print(title)
        for name, text, ref in rows:
            print(f"  {name:26s} {text} ({ref})")
            shown += 1
    print(f"{shown} moment(s). Use one with moment(\"name\", \"shot id\", when).")
    return 0


def sounds(args):
    if args.demo:
        names = sound.demo(args.demo)
        print(f"{len(names)} WAV files written to {args.demo}")
    else:
        print(sound.describe())
    return 0


def catalog(args):
    from . import blender_run, docs

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lines = blender_run.run(["catalog", "--out", out] + (["--only", args.only] if args.only else []), workers=1)
    if not args.only:       # one wide still of every moment, for the story guide and as a test that each one still builds
        jobs = []
        for name, entry in moments.MOMENTS.items():
            shot = dict(moments.moment(name, name, 0.0, layout="wide"), seconds=entry["seconds"])
            jobs.append({"name": name, "shot": shot, "format": "wide", "at": round(entry["seconds"] * 0.78, 2),
                         "out": str(out / "moments" / f"{name}.png"), "percent": 30})
        (out / "moments.json").write_text(json.dumps(jobs), encoding="utf-8")
        lines += blender_run.run(["sheet", "--spec", out / "moments.json"], workers=args.workers)
    failed = [line for line in lines if "FAILED" in line]
    for line in failed:
        print(line)
    if not failed and not args.only:
        docs.publish(out)
        print("catalog.json, the preview images and the guides under docs/paper-film/ were rebuilt")
    return 1 if failed else 0


def write_docs(args):
    from . import docs

    docs.write_guides()
    print("docs/paper-film/CATALOG.md, ACTIONS.md, STORIES.md and SOUND.md were rewritten from catalog.json")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m tools.paper_film", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def film(name, function, text):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("film", help="the project file (a .py that defines FILM)")
        sub.add_argument("--work", help="working folder (default .local/paper_film/<slug>)")
        sub.set_defaults(run=function)
        return sub

    film("check", check, "validate the project and print the cut")
    sub = film("preview", preview, "one still per shot on a contact sheet")
    sub.add_argument("--shot", action="append")
    sub.add_argument("--at", type=float, default=0.75, help="where in each shot to look, 0..1 (default 0.75)")
    sub.add_argument("--workers", type=int, default=2)
    sub = film("voice", voice, "bring in the narration and time every word")
    sub.add_argument("--script", required=True, help="text file: one paragraph per line")
    sub.add_argument("--audio", help="narration audio already captured (any format ffmpeg reads)")
    sub.add_argument("--read-aloud", action="store_true", help="capture it now with the channel's approved voice")
    sub.add_argument("--engine", choices=["sentences", "gemini", "chatgpt"],
                     help="default: sentences (Gemini, one take per sentence, both of the owner's Gemini sessions)")
    for name, function, text in (("render", render, "Blender: render the layers and the native shots"),
                                 ("build", build, "render, compose, sound, export and verify")):
        sub = film(name, function, text)
        sub.add_argument("--shot", action="append")
        sub.add_argument("--force", action="store_true")
        sub.add_argument("--workers", type=int, default=2)
        if name == "build":
            sub.add_argument("--out", required=True)
            sub.add_argument("--crf", default="17")
            sub.add_argument("--preset", default="medium")
    sub = film("compose", compose, "the multiplane camera: frames of the whole film")
    sub.add_argument("--force", action="store_true")
    sub = film("still", still, "one finished frame of a shot")
    sub.add_argument("shot")
    sub.add_argument("out")
    sub.add_argument("--at", type=float, default=0.5)
    film("sound", mix, "voice, music, ambience and effects -> audio/mix.wav")
    sub = film("export", export, "join picture and sound into the MP4")
    sub.add_argument("--out", required=True)
    sub.add_argument("--crf", default="17")
    sub.add_argument("--preset", default="medium")
    sub.add_argument("--reencode", action="store_true", help="encode the picture again instead of copying the chunks")
    sub = film("verify", verify, "check the exported film")
    sub.add_argument("video")
    sub = commands.add_parser("cover", help="save one exact frame of the film as PNG")
    sub.add_argument("video")
    sub.add_argument("out")
    sub.add_argument("--at", type=float, required=True, help="seconds")
    sub.set_defaults(run=cover)
    sub = commands.add_parser("thumbnail", help="1280x720 thumbnail from one real frame")
    sub.add_argument("video")
    sub.add_argument("out")
    sub.add_argument("--at", type=float, required=True, help="seconds")
    sub.add_argument("--crop", default="0,0,1,1", help="x0,y0,x1,y1 in fractions of the frame")
    sub.add_argument("--look", default="night", choices=["night", "warm", "interior", "dawn", "day"])
    sub.set_defaults(run=thumbnail)
    sub = commands.add_parser("moments", help="list the ready-made Bible moments (filter with words)")
    sub.add_argument("words", nargs="*")
    sub.set_defaults(run=list_moments)
    sub = commands.add_parser("sounds", help="list music moods, ambience beds and effects")
    sub.add_argument("--demo", help="write one WAV of each into this folder")
    sub.set_defaults(run=sounds)
    sub = commands.add_parser("catalog", help="rebuild catalog.json, the preview sheets and the generated guides (needs Blender)")
    sub.add_argument("--out", default=str(direction.ROOT / ".local" / "paper_film" / "catalog"))
    sub.add_argument("--only", choices=["assets", "sets", "data"])
    sub.add_argument("--workers", type=int, default=3)
    sub.set_defaults(run=catalog)
    sub = commands.add_parser("docs", help="rewrite the generated guides from catalog.json (no Blender)")
    sub.set_defaults(run=write_docs)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
