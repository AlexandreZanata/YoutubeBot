"""Language-model director with validation, repair rounds and a deterministic fallback.

``complete(system, user) -> str`` is any callable (a local model, a browser chat, a test double);
the framework imposes no provider, key or cost. The model's JSON goes through the same validator as a
hand-written storyboard; invalid output is sent back with the exact error list, and after
``max_repairs`` the deterministic planner takes over, so a bad model response never stops a video.
"""

from __future__ import annotations

from typing import Callable

from ..contracts.validation import ValidationReport
from ..library.composer import SACRED_LOOKS, plan_sacred
from . import prompts
from .planner import CHARACTER_ID, DeterministicPlanner
from .validator import check_director_output


def build_visual_bible(title: str, style: str, language: str, seed: int, motifs: list[str] | None = None) -> dict:
    """Global look and identity for the whole video; passed to every chapter prompt."""
    if style in SACRED_LOOKS and language == "en":
        return {"title": title, "style": style, "language": language, "seed": seed,
                "motifs": motifs or ["period artifacts", "distant silhouettes", "motivated light"],
                "rules": ["faithful biblical illustration", "use the named scene recipes",
                          "clear space for captions", "divine presence shown without a face"]}
    return {"title": title, "style": style, "language": language, "seed": seed,
            "characters": {CHARACTER_ID: {"type": "stickman", "appearance": {"body_scale": 1.0}}},
            "motifs": motifs or ["stones for burdens", "lamp for ideas", "bench for rest"],
            "rules": ["one persistent protagonist", "no photographic or documentary claims",
                      "camera follows the protagonist when it travels"]}


def split_chapters(segments: list[dict], target_seconds: float = 150.0) -> list[list[dict]]:
    """Group segments into chapters of about ``target_seconds`` for long videos."""
    chapters, current = [], []
    for seg in segments:
        current.append(seg)
        if seg["end"] - current[0]["start"] >= target_seconds:
            chapters.append(current)
            current = []
    if current:
        if chapters and current[-1]["end"] - current[0]["start"] < target_seconds / 3:
            chapters[-1].extend(current)
        else:
            chapters.append(current)
    return chapters


class LLMDirector:
    def __init__(self, complete: Callable[[str, str], str], *, style: str = "minimalist_ink", seed: int = 1,
                 language: str = "en", portrait: bool = True, max_repairs: int = 2):
        self.complete, self.style, self.seed, self.language = complete, style, seed, language
        self.portrait, self.max_repairs = portrait, max_repairs
        self.log: list[dict] = []

    def plan(self, title: str, segments: list[dict], *, bible: dict | None = None, audio_duration: float | None = None,
             state: dict | None = None, chapter: tuple[int, int] | None = None) -> dict:
        sacred = self.style in SACRED_LOOKS and self.language == "en"
        system = prompts.system_prompt(self.language, style=self.style)
        user = prompts.user_prompt(title, segments, style=self.style, aspect="portrait" if self.portrait else "landscape",
                                   bible=bible, state=state, chapter=chapter)
        text, report = "", ValidationReport()
        for attempt in range(self.max_repairs + 1):
            try:
                text = self.complete(system, user if attempt == 0 else prompts.repair_prompt(
                    text, [str(i) for i in report.errors]))
            except Exception as exc:  # noqa: BLE001 - a failing model must not stop the pipeline
                self.log.append({"attempt": attempt, "error": f"model call failed: {exc}"})
                break
            data, report = check_director_output(text, segments, audio_duration, self.language)
            if sacred and data is not None and (data.get("style") != self.style or any(
                    not scene.get("composition") for scene in data["scenes"])):
                report.error("scenes", "composition_required", f"use style {self.style!r} and a composition in every scene")
                data = None
            self.log.append({"attempt": attempt, "errors": [str(i) for i in report.errors]})
            if data is not None:
                data.setdefault("meta", {})["director"] = "llm"
                return data
        if sacred:
            fallback = plan_sacred(title, segments, self.style, self.seed, audio_duration=audio_duration)
            fallback["meta"]["director"] = "sacred-fallback"
        else:
            fallback = DeterministicPlanner(self.style, self.seed, self.language, self.portrait).plan(title, segments)
            fallback["meta"]["director"] = "deterministic-fallback"
        return fallback

    def plan_chapters(self, title: str, segments: list[dict], chapter_seconds: float = 150.0,
                      audio_duration: float | None = None) -> dict:
        """Plan a long video chapter by chapter under one visual bible, then merge into one storyboard."""
        bible = build_visual_bible(title, self.style, self.language, self.seed)
        chapters = split_chapters(segments, chapter_seconds)
        merged: dict | None = None
        for i, chapter in enumerate(chapters):
            part = self.plan(title, chapter, bible=bible, chapter=(i + 1, len(chapters)),
                             state=_end_state(merged) if merged else None)
            for scene in part["scenes"]:
                scene["id"] = f"c{i + 1:02d}_{scene['id']}"
            if merged is None:
                merged = part
            else:
                merged["scenes"].extend(part["scenes"])
                merged["narration"]["segments"].extend(part["narration"]["segments"])
        if self.style in SACRED_LOOKS and self.language == "en":
            merged["duration"] = audio_duration if audio_duration is not None else segments[-1]["end"]
        merged["meta"]["chapters"] = str(len(chapters))
        return merged


def _end_state(storyboard: dict) -> dict:
    """Entities of the last scene, as a hint for the next chapter's prompt."""
    last = storyboard["scenes"][-1]
    return {"scene": last["id"], "entities": [{k: e.get(k) for k in ("id", "character", "asset", "label") if e.get(k)}
                                              for e in last.get("entities", [])],
            "last_actions": [f"{a['target']}:{a['type']}" for a in last.get("actions", [])[-4:]]}
