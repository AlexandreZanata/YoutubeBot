"""Procedural 2D animation framework driven by a declarative storyboard.

The AI (or a human) writes a versioned JSON storyboard; this package validates it,
compiles it to an absolute-time timeline and renders it locally, frame by frame,
as a pure function of the timeline time. No generative video model is involved.
"""

SCHEMA_VERSION = "1.0"
# Bump whenever a change alters rendered pixels: it invalidates every cached chunk.
RENDERER_VERSION = "1.2.1"
__version__ = "0.1.0"
