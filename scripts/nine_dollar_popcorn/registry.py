"""Registry of Receipt Noir props. A prop is a function returning the SVG body of a 512x512 box."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

CATEGORIES = ("brand", "money", "retail", "supply", "food", "everyday", "people", "symbol")


@dataclass(frozen=True)
class Prop:
    name: str
    category: str
    meaning: str
    draw: Callable[[], str]


PROPS: dict[str, Prop] = {}


def prop(name: str, category: str, meaning: str):
    if category not in CATEGORIES:
        raise ValueError(f"unknown prop category {category!r}")

    def register(draw: Callable[[], str]) -> Callable[[], str]:
        if name in PROPS:
            raise ValueError(f"duplicate prop {name!r}")
        PROPS[name] = Prop(name, category, meaning, draw)
        return draw

    return register
