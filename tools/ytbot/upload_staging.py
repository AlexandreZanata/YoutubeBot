"""Keep Chrome's upload handoff files valid across concurrent batches."""

from __future__ import annotations

import fcntl
import os
import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import config


@contextmanager
def staging_lock(*, cleanup: bool = False):
    config.DATA.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(
        config.DATA / "upload-staging.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600,
    )
    try:
        try:
            mode = fcntl.LOCK_EX | fcntl.LOCK_NB if cleanup else fcntl.LOCK_SH
            fcntl.flock(descriptor, mode)
        except BlockingIOError:
            yield False
        else:
            yield True
    finally:
        os.close(descriptor)


@contextmanager
def staged_upload(run_dir: Path):
    with staging_lock():
        staging = config.DATA / "upload-tmp"
        staging.mkdir(parents=True, exist_ok=True)
        path = staging / f"upload-{run_dir.name}-{uuid.uuid4().hex}.mp4"
        source = run_dir / "video.mp4"
        try:
            try:
                os.link(source, path)
            except OSError:
                shutil.copy2(source, path)
            yield path
        finally:
            path.unlink(missing_ok=True)
