"""Validate recipe-only scene authoring and plan shots from real narration segments."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..assets.registry import stable_hash
from . import SACRED_LOOKS
from .motion import PRESETS

COMPOSITION_ASSET = "sacred_composition"
COMPOSITION_VERSION = 1
DEFAULT_FOCUS = (.44, .35)
MAX_LAYERS = 36
NAME = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]
FRACTION = Annotated[float, Field(strict=True, ge=0, le=1)]
COORD = Annotated[float, Field(strict=True, ge=-1, le=2)]
FOCUS = tuple[FRACTION, FRACTION]


class LayersBase(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Placement(LayersBase):
    component: NAME
    params: dict[str, Any] = Field(default_factory=dict, max_length=12)
    x: COORD = .5
    y: COORD = .6
    scale: float = Field(.5, strict=True, ge=.01, le=4.0)
    rotation: float = Field(0, strict=True, ge=-180, le=180)
    opacity: FRACTION = 1.0
    parallax: FRACTION = .65
    motion: NAME = "still"
    strength: FRACTION = 1.0
    seed: int = Field(0, strict=True, ge=0, le=2**31 - 1)
    mirror: bool = Field(False, strict=True)


class PlacementOverride(LayersBase):
    component: NAME | None = None
    params: dict[str, Any] | None = Field(None, max_length=12)
    x: COORD | None = None
    y: COORD | None = None
    scale: float | None = Field(None, strict=True, ge=.01, le=4.0)
    rotation: float | None = Field(None, strict=True, ge=-180, le=180)
    opacity: FRACTION | None = None
    parallax: FRACTION | None = None
    motion: NAME | None = None
    strength: FRACTION | None = None
    seed: int | None = Field(None, strict=True, ge=0, le=2**31 - 1)
    mirror: bool | None = Field(None, strict=True)

    @model_validator(mode="after")
    def _no_null(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("omit fields you want to inherit; null is not a slot value")
        return self


class Composition(LayersBase):
    """A recipe with optional slot changes, extra layers and focal point."""

    recipe: NAME | None = None
    slots: dict[NAME, PlacementOverride] = Field(default_factory=dict, max_length=MAX_LAYERS)
    layers: list[Placement] = Field(default_factory=list, max_length=MAX_LAYERS)
    focus: FOCUS | None = None

    @model_validator(mode="after")
    def _requires_content(self):
        if self.recipe is None and (self.slots or not self.layers):
            raise ValueError("give a recipe for slots, or supply at least one component layer")
        return self


class Recipe(LayersBase):
    description: str = Field(min_length=1, max_length=160)
    tags: list[str] = Field(min_length=1, max_length=16)
    focus: FOCUS = DEFAULT_FOCUS
    slots: dict[NAME, Placement] = Field(min_length=3, max_length=MAX_LAYERS)


@lru_cache(maxsize=1)
def recipes() -> dict[str, Recipe]:
    raw = json.loads(Path(__file__).with_name("recipes.json").read_text(encoding="utf-8"))
    return {name: Recipe.model_validate(recipe) for name, recipe in raw.items()}


def _unknown(kind: str, value: str, choices: Iterable[str]) -> str:
    options = sorted(choices)
    similar = get_close_matches(value, options, n=1, cutoff=.54)
    suggestion = f" did you mean {similar[0]!r}?" if similar else ""
    return f"unknown {kind} {value!r}.{suggestion} Valid {kind} IDs: {', '.join(options)}"


class CompositionError(ValueError):
    def __init__(self, issues: list[tuple[str, str]]):
        self.issues = issues
        super().__init__("\n".join(f"{path}: {message}" for path, message in issues))


def resolve_composition(source: Composition | dict, *, seed: int = 0) -> dict:
    """Expand recipe slots to explicit plain layers, validating all catalog references."""
    from .components import COMPONENTS, validate_params

    c = source if isinstance(source, Composition) else Composition.model_validate(source)
    catalog = recipes()
    recipe = catalog.get(c.recipe) if c.recipe else None
    issues: list[tuple[str, str]] = []
    if c.recipe and recipe is None:
        issues.append(("recipe", _unknown("recipe", c.recipe, catalog)))
    layers: list[tuple[str, Placement]] = []
    if recipe:
        issues.extend((f"slots.{k}", _unknown("slot", k, recipe.slots)) for k in c.slots if k not in recipe.slots)
        for slot_id, placement in recipe.slots.items():
            if slot_id in c.slots:
                changes = c.slots[slot_id].model_dump(exclude_unset=True)
                data = placement.model_dump()
                if changes.get("component", placement.component) == placement.component:
                    changes["params"] = data["params"] | changes.get("params", {})
                else:
                    changes.setdefault("params", {})
                placement = Placement.model_validate(data | changes)
            layers.append((f"slots.{slot_id}", placement))
    layers.extend((f"layers[{i}]", layer) for i, layer in enumerate(c.layers))
    if len(layers) > MAX_LAYERS:
        issues.append(("layers", f"a scene supports at most {MAX_LAYERS} layers after adding recipe slots"))
    baked = []
    for path, layer in layers:
        params = None
        if layer.component not in COMPONENTS:
            issues.append((f"{path}.component", _unknown("component", layer.component, COMPONENTS)))
        else:
            if layer.mirror and COMPONENTS[layer.component].accepts_label:
                issues.append((f"{path}.mirror", "leave mirror false for components that display text"))
            try:
                params = validate_params(layer.component, layer.params)
            except (TypeError, ValueError) as exc:
                valid = ", ".join(sorted(COMPONENTS[layer.component].params))
                issues.append((f"{path}.params", f"{exc}. Valid parameters: {valid}"))
        if layer.motion not in PRESETS:
            issues.append((f"{path}.motion", _unknown("motion", layer.motion, PRESETS)))
        if params is not None:
            component = COMPONENTS[layer.component]
            baked.append(layer.model_dump() | {
                "params": params,
                "seed": stable_hash(seed, path, layer.component, layer.seed) % (2**31),
                "art_fingerprint": f"{stable_hash(component.bounds, component.primitives):012x}",
            })
    if issues:
        raise CompositionError(issues)
    return {
        "focus": list(c.focus or (recipe.focus if recipe else DEFAULT_FOCUS)),
        "layers": baked,
        "look_version": COMPOSITION_VERSION,
    }


_STORIES = (
    (("bridesmaids", "ten virgins"), ("wedding_wait", "wedding_lamps", "wedding_unlit", "wedding_gate"),
     (("oil", "lamp", "flask"), ("going out", "buy", "discovered"), ("entered", "feast", "shut", "closed"))),
    (("shipwreck", "acts 27"), ("ship_before_storm", "ship_in_storm", "ship_breaking", "ship_arrival"),
     (("storm", "wind", "days", "dark"), ("reef", "sandbar", "break", "run aground"), ("shore", "land", "safe", "survived"))),
    (("hagar", "genesis 21"), ("wilderness_journey", "wilderness_shade", "wilderness_well", "well_in_the_wilderness"),
     (("water was gone", "shrub", "cried", "child"), ("opened", "well", "water"), ("drink", "heard", "cared", "hope"))),
    (("widow's oil", "widow’s oil", "2 kings 4"), ("widow_at_home", "widow_gathers_jars", "widow_pours_oil", "widow_full_jars"),
     (("borrow", "neighbor", "empty", "vessels"), ("poured", "pour", "filled", "flow"), ("sold", "debt", "left", "provided"))),
    (("storm on the lake", "mark 4"), ("boat_at_dusk", "storm_at_sea", "still_water", "dawn_over_hills"),
     (("storm", "waves", "wind"), ("rebuked", "quiet", "still", "calm"), ("peace", "afraid", "trust", "faith"))),
    (("empty tomb", "john 20"), ("garden_before_sun", "empty_tomb_morning", "garden_grief", "garden_recognition"),
     (("stone", "away", "tomb"), ("wept", "crying", "gardener"), ("called", "mary", "name", "seen"))),
)

_GENERIC = {
    "illuminated_glass": ("open_scroll_verse", "lamp_in_darkness", "prayer_in_silence", "dawn_over_hills"),
    "sacred_engraving": ("dawn_over_hills", "city_walls_at_night", "prayer_in_silence", "dawn_over_hills"),
    "paper_dawn": ("dawn_over_hills", "shepherd_and_flock", "prayer_in_silence", "dawn_over_hills"),
}
_PAUL_STORM_SEQUENCE = ("ship_in_storm", "ship_night_watch", "ship_courage", "ship_arrival")
_PAUL_STORM_CUES = (("cargo", "stars", "days", "sun"), ("paul", "bread", "eat", "angel", "courage"),
                    ("wreckage", "shore", "swim", "spared"))
_PAUL_EARLY_SEQUENCE = ("ship_in_storm", "ship_courage", "ship_breaking", "ship_arrival")
_PAUL_EARLY_CUES = (("paul", "courage"), ("broke apart", "storm continued", "reached shore"),
                   ("promise", "presence", "comfort"))
_GENERAL_RECIPES = tuple(dict.fromkeys((*(recipe for beats in _GENERIC.values() for recipe in beats),
                                       "storm_at_sea", "empty_tomb_morning", "well_in_the_wilderness")))


def _matching_recipe(text: str, default: str) -> str:
    text = text.casefold()
    matches = [(sum(bool(re.search(r"\b" + re.escape(tag) + r"\b", text)) for tag in recipes()[name].tags), name)
               for name in _GENERAL_RECIPES]
    score, match = max(matches, key=lambda pair: pair[0])
    return match if score else default


def _cuts(segments: list[dict], keys: tuple[tuple[str, ...], ...], duration: float) -> list[int]:
    """Choose contiguous shot boundaries on transcript starts, favouring nearby narrative cues."""
    origin = float(segments[0]["start"])
    count = min(4, len(segments), max(1, int((duration - origin) // 2)))
    if count == 1:
        return [0]
    # Use time bands around the edit beats. Each boundary remains tied to a real segment.
    cuts = [0]
    for shot in range(1, count):
        ratio = shot / count
        target = origin + (duration - origin) * ratio
        cues = keys[min(shot - 1, len(keys) - 1)] if keys else ()
        available = range(cuts[-1] + 1, len(segments) - (count - shot) + 1)
        min_time = float(segments[cuts[-1]]["start"]) + .45
        possible = [i for i in available if min_time <= float(segments[i]["start"]) <= duration - .45]
        if not possible:
            break

        def score(index: int) -> float:
            text = segments[index]["text"].casefold()
            ahead = segments[index + 1]["text"].casefold() if index + 1 < len(segments) else ""
            matches = sum(bool(re.search(r"\b" + re.escape(key) + r"\b", text)) for key in cues)
            nearby = sum(bool(re.search(r"\b" + re.escape(key) + r"\b", ahead)) for key in cues)
            previous_break = segments[index - 1]["text"].rstrip().endswith((".", "!", "?", "…"))
            return abs(float(segments[index]["start"]) - target) - min(matches, 2) * 1.75 - min(nearby, 2) * .45 - .65 * previous_break

        cuts.append(min(possible, key=score))
    return cuts


def plan_sacred(title: str, segments: list[dict], style: str, seed: int, *, audio_duration: float | None = None) -> dict:
    """Build an English sacred storyboard using only components, recipes and actual timestamps."""
    if style not in SACRED_LOOKS:
        raise ValueError(_unknown("look", style, SACRED_LOOKS))
    if not segments:
        raise ValueError("sacred composition needs a timestamped transcript")
    narration = [{"id": s.get("id", f"seg_{i + 1:03d}"), "start": s["start"], "end": s["end"],
                  "text": s.get("text", "")} for i, s in enumerate(segments)]
    duration = audio_duration if audio_duration is not None else float(narration[-1]["end"])
    title_key = title.casefold()
    sequence, cues = _GENERIC[style], ()
    for aliases, shots, words in _STORIES:
        if any(alias in title_key for alias in aliases):
            sequence, cues = shots, words
            break
    opening = " ".join(" ".join(s["text"] for s in narration[:2]).casefold().split()[:23])
    if sequence[0] == "ship_before_storm" and re.search(r"\b(storm|gale|spray|howling|waves crashed)\b", opening):
        sequence, cues = _PAUL_STORM_SEQUENCE, _PAUL_STORM_CUES
        if any(re.search(r"\bpaul\b", s["text"], re.IGNORECASE) and float(s["start"]) < duration * .35
               for s in narration):
            sequence, cues = _PAUL_EARLY_SEQUENCE, _PAUL_EARLY_CUES
    cuts = _cuts(narration, cues, duration)
    scenes = []
    for i, cut in enumerate(cuts):
        next_cut = cuts[i + 1] if i + 1 < len(cuts) else None
        camera = {"type": "slow_zoom_in", "amount": .065 if i % 2 else .09, "ease": "ease_in_out"}
        if style == "sacred_engraving" and i < 2:
            camera = {"type": "pan_right", "amount": .06, "ease": "ease_in_out"}
        transition = {"type": "fade", "duration": 1.05}
        if i == 0:
            transition = {"type": "cut", "duration": 0.0}
        elif style in ("illuminated_glass", "paper_dawn") and i == 2:
            transition = {"type": "dip", "duration": 1.25}
        recipe_index = round(i * (len(sequence) - 1) / (len(cuts) - 1)) if len(cuts) > 1 else 0
        recipe = sequence[recipe_index]
        if not cues:
            text = " ".join(s["text"] for s in narration[cut:next_cut])
            recipe = _matching_recipe(f"{title} {text}" if i == 0 else text, recipe)
        scenes.append({
            "id": f"shot_{i+1:02d}",
            "start": {"segment": narration[cut]["id"]},
            "end": {"segment": narration[next_cut]["id"]} if next_cut is not None else duration,
            "composition": {"recipe": recipe},
            "camera": camera,
            "transition": transition,
        })
    return {"schema_version": "1.0", "title": title, "style": style, "seed": seed, "duration": duration,
            "narration": {"segments": narration}, "scenes": scenes,
            "meta": {"language": "en", "director": "sacred"}}
