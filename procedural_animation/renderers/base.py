"""Renderer contract. Any backend (Skia/Python now, Rust later) implements ``Renderer``.

A renderer is a pure function of ``(timeline, t)``: it never keeps state between frames other than
caches that do not change the output, so frames can be rendered in any order, in parallel, or alone.
"""

from __future__ import annotations

from typing import Protocol

from ..core.timeline import CompiledTimeline


class Renderer(Protocol):
    width: int
    height: int

    def render_frame(self, t: float) -> memoryview:
        """Return the frame at absolute time ``t`` as tightly packed BGRA bytes (opaque)."""
        ...


class RendererUnavailable(RuntimeError):
    pass


def create_renderer(timeline: CompiledTimeline, width: int, height: int, backend: str = "skia") -> Renderer:
    if backend == "skia":
        from .skia_renderer import SkiaRenderer
        return SkiaRenderer(timeline, width, height)
    raise ValueError(f"unknown renderer backend {backend!r}; available: skia")
