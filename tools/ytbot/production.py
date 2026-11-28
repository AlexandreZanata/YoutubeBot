"""Persistent generation, recovery and Studio scheduling for one named edition."""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import importlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import config, logic
from .accounts_store import private_directory, read_private, write_private
from .production_errors import ProductionBlocked

EDITION = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
MODULES = {
    "long": "production_longs",
    "short": "production_shorts",
    "documentary": "production_documentaries",
}
RETRY_DELAYS = (30, 60)
TERMINAL_UPLOAD = {"waiting_input", "login_required", "identity_mismatch",
                   "uncertain_upload", "slot_conflict", "quality_control"}


def _adapter(kind: str):
    return importlib.import_module(f".{MODULES[kind]}", __package__)


def _edition(id_: str) -> Path:
    if not EDITION.fullmatch(id_):
        raise ValueError("use a lowercase edition ID with up to 48 letters, digits and hyphens")
    return config.DATA / "production" / id_


@contextlib.contextmanager
def _exclusive(path: Path):
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ProductionBlocked("already_running", "An edition process already holds this lock") from None
        yield descriptor
    finally:
        os.close(descriptor)


def _run_root(item: dict) -> Path:
    from .distribute import runs_root
    from .shorts_distribute import shorts_root

    root = shorts_root(item["channel"]) if item["kind"] == "short" else runs_root(item["channel"])
    return root / item["run"]


def _observed(item: dict) -> dict:
    root = _run_root(item)
    upload = root / "upload.json"
    if upload.is_file():
        try:
            result = json.loads(upload.read_text(encoding="utf-8"))
            if isinstance(result, dict) and re.fullmatch(r"[A-Za-z0-9_-]{11}", str(result.get("videoId", ""))):
                return {
                    "stage": "scheduled" if result.get("scheduled") else "studio_draft",
                    "videoId": result["videoId"], "slot": result.get("slot", ""),
                }
        except (OSError, ValueError):
            pass
        return {"stage": "uncertain_upload"}
    if any((root / name).exists() for name in ("upload-attempt.json", "documentary-upload-attempt.json")):
        return {"stage": "uncertain_upload"}
    if item["kind"] == "documentary":
        if (root / "production-qc.json").is_file():
            return {"stage": "quality_passed"}
        if (root / "video.mp4").is_file():
            return {"stage": "video_ready"}
        if (root / "clips").is_dir():
            progress = {"stage": "rendering", "clips": sum(1 for _ in (root / "clips").glob("[0-9]*.mp4"))}
            try:
                progress["optical_bytes"] = (root / "silent.mp4").stat().st_size
            except FileNotFoundError:
                pass
            return progress
    for name, stage in (("video.mp4", "video_ready"), ("narration-90x.aac", "narration_ready"),
                        ("narration.aac", "narration_captured"), ("article.md", "script_ready"),
                        ("article.txt", "script_ready"), ("short.txt", "script_ready")):
        if (root / name).is_file():
            return {"stage": stage}
    return {"stage": "preparing"}


def _editorial_revision(item: dict) -> list[int]:
    revisions = []
    root = _run_root(item)
    for name in ("topic.txt", "article.txt", "metadata.json", "scenes.json", "sources.json",
                 "credits.md", "production-cover.json"):
        try:
            revisions.append((root / name).stat().st_mtime_ns)
        except FileNotFoundError:
            revisions.append(0)
    return revisions


def _summary(state: dict) -> dict:
    rows = []
    for entry in state["items"]:
        row = {key: entry.get(key) for key in (
            "kind", "channel", "topic", "run", "state", "attempts", "code", "started_at", "next_retry")}
        row["slot"] = entry["slot"]
        if entry.get("result"):
            row.update(entry["result"])
        else:
            row.update(_observed(entry))
            row["slot"] = row.get("slot") or entry["slot"]
            if row["state"] == "running" and row["stage"] == "uncertain_upload":
                row["stage"] = "transferring"
        rows.append(row)
    return {
        "id": state["id"], "requested": state["request"],
        "planning_errors": state["planning_errors"],
        "scheduled": sum(row["state"] == "completed" for row in rows),
        "total": len(rows), "items": rows,
    }


def _completion(state: dict) -> bool:
    return bool(state["items"]) and not state["planning_errors"] and all(
        row["state"] == "completed" for row in state["items"])


def _log_incident(state: dict, row: dict) -> None:
    path = config.DATA / "incidents.log"
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({
            "at": datetime.now().isoformat(timespec="seconds"), "edition": state["id"],
            "channel": row["channel"], "run": row["run"], "code": row["code"],
            "attempts": row["attempts"], "stage": _observed(row)["stage"],
        }) + "\n")


def _capture_plan(root: Path, state: dict) -> None:
    for kind, amount in state["request"].items():
        if not amount or kind in state["planned"]:
            continue
        try:
            items = _adapter(kind).plan(amount)
            if len(items) != (len(amount) if isinstance(amount, list) else amount):
                raise ValueError("fewer available topics than requested")
            editions = [state]
            for path in root.parent.glob("*/edition.json"):
                if path.parent != root:
                    editions.append(read_private(path))
            existing = {
                (row["kind"], row["channel"], row["run"])
                for edition in editions if edition for row in edition["items"]
            }
            for item in items:
                key = (item["kind"], item["channel"], item["run"])
                if item["kind"] != kind or key in existing or not item.get("run"):
                    raise ProductionBlocked("topic_reserved", "Topic already belongs to an edition")
                existing.add(key)
            state["items"].extend(dict(item, state="pending", attempts=0) for item in items)
            state["planned"].append(kind)
            state["planning_errors"].pop(kind, None)
        except Exception as error:
            state["planning_errors"][kind] = _classify(error)
            print(f"[produce] {kind} planning failed: {error}", file=sys.stderr, flush=True)
        write_private(root / "edition.json", state)


def _identity(pid: int) -> str | None:
    from .service_jobs import process_identity

    return process_identity(pid)


def _alive(row: dict) -> bool:
    pid = row.get("pid")
    return bool(pid and row.get("identity") and _identity(pid) == row["identity"])


def _recover_process(root: Path, state: dict, index: int) -> bool:
    row = state["items"][index]
    if row["state"] != "running" or _alive(row):
        return False
    try:
        with _exclusive(root / f"item-{index}.lock"):
            outcome = read_private(root / f"item-{index}-{row['attempts']}.json", {})
    except ProductionBlocked:
        return False
    observed = _observed(row)
    row.pop("pid", None)
    row.pop("identity", None)
    if outcome.get("code") == "completed" and observed["stage"] == "scheduled":
        row.update(state="completed", result=observed, code=None, next_retry=None)
    else:
        code = outcome.get("code") or "interrupted"
        if observed["stage"] == "uncertain_upload":
            code = "uncertain_upload"
        row.update(state="blocked" if code in TERMINAL_UPLOAD else "retryable",
                   code=code, next_retry=None)
        if code == "login_required":
            row["account"] = outcome.get("account")
        _log_incident(state, row)
    write_private(root / "edition.json", state)
    return True


def _start(root: Path, state: dict, index: int) -> subprocess.Popen:
    row = state["items"][index]
    with (_exclusive(root / f"item-{index}.lock") as lock,
          (root / f"item-{index}.log").open("ab") as log):
        row.update(state="running", attempts=row["attempts"] + 1, code=None, next_retry=None,
                   started_at=datetime.now().isoformat(timespec="seconds"))
        if row["kind"] == "documentary":
            row["editorial_revision"] = _editorial_revision(row)
        write_private(root / "edition.json", state)
        process = subprocess.Popen(
            [sys.executable, "-m", "tools.ytbot.production", state["id"], str(index),
             str(row["attempts"]), str(lock)],
            cwd=config.CODE_ROOT, stdout=log, stderr=subprocess.STDOUT, pass_fds=(lock,),
        )
        row.update(pid=process.pid, identity=_identity(process.pid))
        write_private(root / "edition.json", state)
    print(f"[produce] {row['channel']} {row['kind']} {row['run']} attempt {row['attempts']}",
          file=sys.stderr, flush=True)
    return process


def _coordinate(root: Path, state: dict, workers: int) -> None:
    starts: dict[int, int] = {}
    processes: dict[int, subprocess.Popen] = {}
    due: dict[int, float] = {}
    for index, row in enumerate(state["items"]):
        _recover_process(root, state, index)
        if row["state"] in {"retryable", "blocked"}:
            row.update(state="pending", next_retry=None)
            row.pop("account", None)
    write_private(root / "edition.json", state)
    while True:
        for index, child in list(processes.items()):
            if child.poll() is not None:
                del processes[index]
        for index, row in enumerate(state["items"]):
            if _recover_process(root, state, index) and row["state"] == "retryable":
                attempted = starts.get(index, 0)
                if 0 < attempted <= len(RETRY_DELAYS):
                    delay = RETRY_DELAYS[attempted - 1]
                    due[index] = time.monotonic() + delay
                    row["next_retry"] = datetime.fromtimestamp(time.time() + delay).isoformat(timespec="seconds")
                    write_private(root / "edition.json", state)
        active = [row for row in state["items"] if row["state"] == "running"]
        expired = {
            row["account"] for row in state["items"]
            if row["state"] == "blocked" and row.get("account") and row["code"] == "login_required"
        }
        waiting = False
        for index, row in enumerate(state["items"]):
            if (row["kind"] == "documentary" and row["state"] == "blocked"
                    and row["code"] == "waiting_input"
                    and row.get("editorial_revision") != _editorial_revision(row)):
                row.update(state="pending", next_retry=None)
            if (row["state"] not in {"pending", "retryable"} or
                    starts.get(index, 0) > len(RETRY_DELAYS)):
                continue
            upload_account = row.get("upload_account")
            if upload_account in expired:
                row.update(state="blocked", code="login_required", account=upload_account)
                _log_incident(state, row)
                write_private(root / "edition.json", state)
                continue
            waiting = True
            same_channel = any(
                running["channel"] == row["channel"]
                and (running["kind"] != "documentary" or row["kind"] != "documentary")
                for running in active
            )
            if (len(active) >= workers or same_channel
                    or time.monotonic() < due.get(index, 0)):
                continue
            processes[index] = _start(root, state, index)
            starts[index] = starts.get(index, 0) + 1
            active.append(row)
        if not active and not waiting:
            break
        time.sleep(0.5)


def command(args) -> None:
    root = _edition(args.id)
    state_path = root / "edition.json"
    if args.status:
        state = read_private(state_path)
        if state is None:
            raise SystemExit("No edition with this ID")
        print(json.dumps(_summary(state), ensure_ascii=False, indent=2))
        return
    private_directory(root.parent)
    private_directory(root)
    try:
        with _exclusive(root.parent / "active.lock"), _exclusive(root / "coordinator.lock"):
            request = {key: value for key, value in {
                "long": args.long, "short": args.shorts, "documentary": args.documentary,
            }.items() if value}
            state = read_private(state_path)
            if state is None:
                if not request:
                    raise ValueError("provide --long, --shorts or --documentary for a new edition")
                state = {"version": 1, "id": args.id, "request": request,
                         "planned": [], "planning_errors": {}, "items": []}
                write_private(state_path, state, exclusive=True)
            elif state.get("version") != 1 or (request and request != state["request"]):
                raise ValueError("requested counts or episodes differ from the frozen edition")
            documentary_only = set(state["request"]) == {"documentary"}
            workers = args.workers or (4 if documentary_only else 2)
            if workers > 2 and not documentary_only:
                raise ValueError("more than two workers is supported for documentary-only editions")
            _capture_plan(root, state)
            _coordinate(root, state, workers)
            print(json.dumps(_summary(state), ensure_ascii=False, indent=2))
            if not _completion(state):
                raise SystemExit(1)
    except (ProductionBlocked, ValueError) as error:
        raise SystemExit(str(error)) from None


def _count(text: str) -> int:
    count = int(text)
    if not 1 <= count <= 50:
        raise argparse.ArgumentTypeError("count must be 1 through 50")
    return count


def add_parser(subparsers) -> None:
    produce = subparsers.add_parser("produce", help="generate, recover and schedule one persistent edition")
    produce.add_argument("--id", required=True, help="reuse the same ID to resume")
    produce.add_argument("--long", type=_count, help="allocate this many long videos")
    produce.add_argument("--shorts", type=_count, help="allocate this many Shorts")
    produce.add_argument("--documentary", action="append", default=[], metavar="CHANNEL/RUN",
                         help="produce a prepared archival episode; repeat to add more")
    produce.add_argument("--workers", type=int, choices=(1, 2, 3, 4),
                         help="default: 2 for mixed editions, 4 for documentary-only editions")
    produce.add_argument("--status", action="store_true", help="read progress without changing Studio")
    produce.set_defaults(func=command)


def _classify(error: BaseException) -> str:
    from .upload_dialog import ChecksPending

    if isinstance(error, ProductionBlocked):
        return error.code
    if isinstance(error, ChecksPending):
        return "studio_checks_pending"
    text = str(error).lower()
    if "session expired" in text or "manual verification" in text:
        return "login_required"
    if "channel identity mismatch" in text:
        return "identity_mismatch"
    return "stage_failed"


def _worker(id_: str, index: int, attempt: int, descriptor: int | None = None) -> None:
    config.configure_timezone()
    root = _edition(id_)
    lock_path = root / f"item-{index}.lock"
    lock = _exclusive(lock_path)
    if descriptor is not None:
        if not os.path.samestat(os.fstat(descriptor), lock_path.stat()):
            raise ValueError("worker did not inherit the edition item lock")
        lock = contextlib.nullcontext(descriptor)
    with lock:
        state = read_private(root / "edition.json")
        item = state["items"][index]
        if item["attempts"] != attempt or item["state"] != "running":
            return
        try:
            _adapter(item["kind"]).advance(item)
            code = "completed"
        except (Exception, SystemExit) as error:
            code = _classify(error)
            print(f"[produce] {code}: {error}", file=sys.stderr, flush=True)
        result = {"code": code}
        if code == "login_required":
            result["account"] = config.ACCOUNT_ID
        write_private(root / f"item-{index}-{attempt}.json", result)


if __name__ == "__main__":
    edition, raw_index, raw_attempt, *inherited = sys.argv[1:]
    _worker(edition, int(raw_index), int(raw_attempt), int(inherited[0]) if inherited else None)
