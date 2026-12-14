"""Paper Diorama Short specs per channel (see tools/paper_film/shorts_gen.py for the format)."""

from __future__ import annotations

import importlib

SPEC_CHANNELS = {"reflection": "reflection"}


def load(channel_slug: str) -> list[dict]:
    """Every spec written for the channel, in production order."""
    if channel_slug not in SPEC_CHANNELS:
        return []
    return list(importlib.import_module(f"{__name__}.{SPEC_CHANNELS[channel_slug]}").SPECS)
