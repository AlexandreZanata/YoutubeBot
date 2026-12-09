"""Turn raw model output into a validated storyboard dict, with a precise error list for repair."""

from __future__ import annotations

import json
import re

from ..contracts.validation import ValidationReport, validate_storyboard

_ENGLISH = {"the", "and", "of", "to", "is", "was", "with", "his", "her", "this", "that", "for", "you"}


def extract_json(text: str) -> dict:
    """First JSON object in ``text`` (plain, fenced, or surrounded by prose). Raises ValueError."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates = [fenced.group(1)] if fenced else []
    start = text.find("{")
    if start >= 0:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                esc = (not esc and ch == "\\")
                if ch == '"' and not esc:
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidates.append(text[start:i + 1])
                    break
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise ValueError("no JSON object found in the model output")


def looks_english(text: str) -> bool:
    words = re.findall(r"[a-zA-Z']+", text.lower())
    return sum(w in _ENGLISH for w in words) >= 2 or (len(words) == 1 and words[0] in _ENGLISH)


def check_language(data: dict, language: str, report: ValidationReport) -> None:
    """Portuguese channels never accept English visible text (title or object labels)."""
    if language != "pt":
        return
    texts = [("title", data.get("title", ""))]
    for i, scene in enumerate(data.get("scenes", [])):
        for j, entity in enumerate(scene.get("entities", [])):
            if entity.get("label"):
                texts.append((f"scenes[{i}].entities[{j}].label", entity["label"]))
    for path, value in texts:
        if looks_english(str(value)):
            report.error(path, "wrong_language", f"visible text {value!r} must be Brazilian Portuguese")


def check_director_output(text: str, segments: list[dict], audio_duration: float | None = None,
                          language: str = "en") -> tuple[dict | None, ValidationReport]:
    report = ValidationReport()
    try:
        data = extract_json(text)
    except ValueError as exc:
        report.error("$", "no_json", str(exc))
        return None, report
    data.setdefault("narration", {"segments": [{"id": s["id"], "start": s["start"], "end": s["end"],
                                                "text": s.get("text", "")} for s in segments]})
    board, rep = validate_storyboard(data, segments=segments, audio_duration=audio_duration)
    report.issues.extend(rep.issues)
    check_language(data, language, report)
    used = {sid for scene in data.get("scenes", []) for sid in (scene.get("narration") or {}).get("segments", [])}
    missing = [s["id"] for s in segments if s["id"] not in used]
    if board is not None and missing and not any("start" in sc for sc in data.get("scenes", [])):
        report.warn("scenes", "uncovered_segments", f"segments not used by any scene: {', '.join(missing[:8])}")
    return (data if report.ok else None), report
