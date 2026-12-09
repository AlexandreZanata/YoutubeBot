"""Procedural objects and environments, registered by name (see registry.py)."""

from . import environments, objects, technology  # noqa: F401  (importing registers the built-in assets)
from .registry import ENVIRONMENTS, OBJECTS, build_environment, build_object  # noqa: F401
