"""Optional ``procedural`` visual mode: Shorts rendered by the local procedural-animation framework.

Glue only. The framework (``procedural_animation/``) stays independent of YoutubeBot; this module
supplies what the bot already owns: the channel profile, the narration audio, the Whisper transcript,
the ASS subtitle generator, narration loudness and the resumable run directory. It never uploads or
schedules anything and it never changes the static or ``ai-video`` modes.

Run artifacts (resumable, hash-keyed):
``transcript.json``, ``visual_bible.json``, ``storyboard.json``, ``compiled_timeline.json``,
``render_manifest.json``, ``narration.ass``, ``procedural/chunks/`` and the final ``video.mp4``.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

from procedural_animation.library import SACRED_LOOKS

from . import channels, config, logic, whispers_shorts

PROCEDURAL = "procedural"
SHORT_PRODUCTION = "procedural-production.json"
SHORT_SUBMISSION = "procedural-submission.json"
DEFAULT_STYLE = "minimalist_ink"
CHANNEL_STYLES = {"fallem-prince": "dark_ink", "vocal-pages": "minimalist_ink", whispers_shorts.CHANNEL: "sacred_engraving",
                  "reflection": "illuminated_glass", "story-and-prayer": "illuminated_glass"}
ILLUSTRATIVE_NOTE = "Illustrative animation. It is not archival or scientific footage."
ILLUSTRATIVE_NOTE_PT = "Animação ilustrativa. Não é registro documental nem científico."


class ProceduralPolicyError(ValueError):
    """The procedural mode is not allowed for this channel in this configuration."""


def log(message: str) -> None:
    print(f"[procedural] {message}", flush=True)


def default_style(channel_slug: str) -> str:
    return CHANNEL_STYLES.get(channel_slug, DEFAULT_STYLE)


def assert_allowed(channel_slug: str, allow_illustrative: bool = False) -> None:
    """Documentary/scientific channels never get procedural drawings unless explicitly requested.

    Even then the result is labelled illustrative (see ``render_procedural_short``)."""
    channels.get(channel_slug)
    if channel_slug in channels.DOCUMENTARY_CHANNELS and not allow_illustrative:
        raise ProceduralPolicyError(
            f"procedural animation is disabled by default for documentary channel '{channel_slug}': it needs authentic "
            "archival/scientific imagery. Pass --allow-illustrative to produce an explicitly illustrative reconstruction.")


def _language(channel_slug: str) -> str:
    return "pt" if channels.get(channel_slug).language.lower().startswith("pt") else "en"


def assert_style_allowed(channel_slug: str, style: str, *, existing: bool = False) -> None:
    if style in SACRED_LOOKS and (_language(channel_slug) != "en" or channel_slug in channels.DOCUMENTARY_CHANNELS):
        raise ProceduralPolicyError("sacred animation looks require an English non-documentary channel")
    if channel_slug == whispers_shorts.CHANNEL and style not in whispers_shorts.LOOKS and not existing:
        raise ProceduralPolicyError("Whispers Shorts use sacred_engraving or paper_dawn for new production")


def _sha(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()[:20]


def _file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:20]


def _transcript(run_dir: Path, narration: Path, language: str) -> list[dict]:
    """Whisper segments with stable ids, cached per audio file so a re-run never transcribes twice."""
    from . import render
    path = run_dir / "transcript.json"
    audio_hash = _file_sha(narration)
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("audio_sha") == audio_hash and data.get("segments"):
            return data["segments"]
    raw = render.transcribe_narration(narration)
    if not raw or not any(s.get("text", "").strip() for s in raw):
        raise RuntimeError("subtitle transcription produced no text; procedural rendering was stopped")
    segments = [{"id": f"seg_{i + 1:03d}", "start": float(s["start"]), "end": float(s["end"]),
                 "text": str(s["text"]).strip()} for i, s in enumerate(raw) if str(s.get("text", "")).strip()]
    path.write_text(json.dumps({"audio_sha": audio_hash, "segments": segments}, indent=1, ensure_ascii=False),
                    encoding="utf-8")
    return segments


def _check_language(segments: list[dict], language: str) -> None:
    if language == "pt":
        from . import chat
        text = " ".join(s["text"] for s in segments)
        if not chat.is_brazilian_portuguese(text):
            raise RuntimeError("Zaflas narration is not Brazilian Portuguese; rendering and upload were stopped")


_NUMBERS = dict(zip(map(str, range(11)),
                    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")))


def _script_words(text: str) -> list[str]:
    plain = text.casefold().replace("’", "'")
    contractions = {"can't": "can not", "won't": "will not", "shan't": "shall not"}
    for contracted, expanded in contractions.items():
        plain = plain.replace(contracted, expanded)
    plain = re.sub(r"n't\b", " not", plain)
    endings = {"re": "are", "ve": "have", "ll": "will", "m": "am"}
    plain = re.sub(r"'(re|ve|ll|m)\b", lambda match: " " + endings[match[1]], plain)
    words = re.findall(r"[^\W_]+(?:'[^\W_]+)?", plain)
    return [_NUMBERS.get(word, word) for word in words]


def verify_script_alignment(text: str, segments: list[dict], duration: float) -> list[dict]:
    """Reject obvious stray or truncated narration while tolerating ordinary ASR substitutions."""
    # ASR sometimes reports hallucinated text beyond the measured capture, where it cannot be heard.
    in_audio = [{**segment, "end": min(duration, segment["end"])} for segment in segments
                if segment["start"] < duration and segment["end"] <= duration + 1.0]
    expected = _script_words(text)
    observed = _script_words(" ".join(segment["text"] for segment in in_audio))
    if not expected or len(observed) > len(expected) * 2 + 20:
        raise RuntimeError("captured narration is empty or contains substantially more speech than the script")
    blocks = SequenceMatcher(None, expected, observed, autojunk=False).get_matching_blocks()
    matched = sum(block.size for block in blocks)
    anchors = [block for block in blocks if block.size >= 4]
    opening = max(anchors[0].a, anchors[0].b) if anchors else 0
    closing = max(len(expected) - anchors[-1].a - anchors[-1].size,
                  len(observed) - anchors[-1].b - anchors[-1].size) if anchors else 0
    coverage = matched / len(expected)
    unmatched = len(observed) - matched
    if coverage < 0.75 or max(opening, closing) >= 16 or unmatched >= max(25, round(len(expected) * .28)):
        raise RuntimeError(f"captured narration does not match the script ({coverage:.0%} words matched, "
                           f"{opening} opening and {closing} closing words before or after a clear match)")
    return in_audio


def verify_prepared_narration(run_dir: Path, channel_slug: str, text: str, duration: float) -> None:
    segments = _transcript(run_dir, run_dir / "narration.aac", _language(channel_slug))
    verify_script_alignment(text, segments, duration)


def _write_subtitles(path: Path, segments: list[dict], style, layout, *, safe_horizontal: bool = False) -> Path:
    from src.engine.subtitle_generator import generate_ass_content
    sub = style.subtitles
    caption_left, _, caption_right, _ = layout.subtitle_area
    content = generate_ass_content(
        segments, font_size=round(min(layout.width, layout.height) * sub.font_size_ratio), width=layout.width,
        height=layout.height, alignment=2, outline_width=sub.outline,
        margin_horizontal=round(layout.width * (caption_left if safe_horizontal else 0.07)),
        margin_right=round(layout.width * (1 - caption_right)) if safe_horizontal else None,
        margin_vertical=layout.subtitle_margin_v(), primary_color=sub.primary_color, outline_color=sub.outline_color)
    path.write_text(content, encoding="utf-8")
    return path


def render_procedural_short(run_dir: Path, channel_slug: str, topic: str, script_text: str, *,
                            style: str | None = None, allow_illustrative: bool = False,
                            complete: Callable[[str, str], str] | None = None, width: int = 1080,
                            height: int = 1920, fps: int = 30, internal_fps: int = 15,
                            verify_script: bool = False) -> dict:
    """Plan, compile and render one 9:16 Short. Resumable: unchanged inputs reuse every finished artifact."""
    from procedural_animation import RENDERER_VERSION, SCHEMA_VERSION, styles
    from procedural_animation.core.layout import make_layout
    from procedural_animation.director.llm import LLMDirector, build_visual_bible
    from procedural_animation.director.planner import DeterministicPlanner
    from procedural_animation.director.compiler import compile_storyboard
    from procedural_animation.library.composer import plan_sacred
    from procedural_animation.pipeline import RenderOptions, render_timeline

    from src.engine.audio_mixer import get_audio_duration

    assert_allowed(channel_slug, allow_illustrative)
    run_dir = Path(run_dir)
    narration = run_dir / "narration.aac"
    if not narration.is_file():
        raise FileNotFoundError(f"Short narration audio missing: {narration}")
    duration = get_audio_duration(narration)
    if duration <= 0:
        raise RuntimeError("short narration duration is unknown")
    language = _language(channel_slug)
    style_name = style or default_style(channel_slug)
    assert_style_allowed(channel_slug, style_name)
    style_obj = styles.load(style_name)
    palette = (json.dumps(whispers_shorts.art_direction(topic, style_name)[1], sort_keys=True)
               if channel_slug == whispers_shorts.CHANNEL else "")
    layout = make_layout(width, height, style_obj)
    seed = int(_sha(channel_slug, topic)[:7], 16) % (2 ** 31 - 1)

    segments = _transcript(run_dir, narration, language)
    if verify_script:
        segments = verify_script_alignment(script_text, segments, duration)
    _check_language(segments, language)
    subtitle = _write_subtitles(run_dir / "narration.ass", segments, style_obj, layout,
                                safe_horizontal=style_name in SACRED_LOOKS)

    bible = build_visual_bible(topic, style_name, language, seed)
    (run_dir / "visual_bible.json").write_text(json.dumps(bible, indent=1, ensure_ascii=False), encoding="utf-8")

    director_name = "llm" if complete else ("sacred" if style_name in SACRED_LOOKS else "deterministic")
    key = _sha(_file_sha(narration), json.dumps(segments, sort_keys=True), style_name, director_name, str(seed),
               SCHEMA_VERSION, RENDERER_VERSION, str(width), str(height), *((palette,) if palette else ()))
    board_path, meta_path = run_dir / "storyboard.json", run_dir / "procedural.json"
    stored = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    started = time.perf_counter()
    if board_path.is_file() and stored.get("key") == key:
        storyboard = json.loads(board_path.read_text(encoding="utf-8"))
        log(f"storyboard reused ({len(storyboard['scenes'])} scenes)")
    else:
        if director_name == "sacred":
            storyboard = plan_sacred(topic, segments, style_name, seed, audio_duration=duration)
        elif complete:
            storyboard = LLMDirector(complete, style=style_name, seed=seed, language=language, portrait=height > width) \
                .plan(topic, segments, bible=bible, audio_duration=duration)
        else:
            storyboard = DeterministicPlanner(style_name, seed, language, portrait=height > width).plan(topic, segments)
        if channel_slug in channels.DOCUMENTARY_CHANNELS:
            storyboard.setdefault("meta", {})["illustrative"] = "true"
        if palette:
            storyboard.setdefault("meta", {})[styles.STORY_PALETTE] = palette
        board_path.write_text(json.dumps(storyboard, indent=1, ensure_ascii=False), encoding="utf-8")
        meta_path.write_text(json.dumps({"key": key, "director": storyboard.get("meta", {}).get("director")}),
                             encoding="utf-8")
        log(f"storyboard planned by {storyboard.get('meta', {}).get('director')} ({len(storyboard['scenes'])} scenes)")
    plan_seconds = time.perf_counter() - started

    timeline = compile_storyboard(storyboard, audio_duration=duration)
    output = run_dir / "video.mp4"
    options = RenderOptions(width=width, height=height, fps=fps, internal_fps=internal_fps, audio=narration,
                            audio_volume=config.NARRATION_VOLUME, subtitles=subtitle,
                            cache_dir=run_dir / "procedural" / "chunks")
    result = render_timeline(timeline, output, options, run_dir=run_dir)
    log(f"video saved: {output} ({output.stat().st_size} bytes) in {result.timings['total_s']:.1f}s "
        f"[{result.encoder}, {result.cached_chunks} cached / {result.rendered_chunks} rendered chunks]")
    if not (run_dir / "thumbnail.png").is_file():
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss",
                        f"{max(1.0, duration * 0.4):.2f}", "-i", str(output), "-frames:v", "1",
                        str(run_dir / "thumbnail.png")], check=True)
    logic.record_event(run_dir, "procedural", "rendered",
                       f"{style_name}/{storyboard.get('meta', {}).get('director')}/{result.encoder}")
    illustrative = channel_slug in channels.DOCUMENTARY_CHANNELS
    return {"status": "completed", "visual_mode": PROCEDURAL, "style": style_name,
            "director": storyboard.get("meta", {}).get("director"), "video_path": str(output),
            "illustrative": illustrative, "plan_seconds": plan_seconds, "timings": result.timings,
            "description_note": (ILLUSTRATIVE_NOTE_PT if language == "pt" else ILLUSTRATIVE_NOTE) if illustrative else ""}


def apply_metadata(meta: dict, result: dict | None) -> dict:
    """Record the visual mode in the upload metadata; add the illustrative disclosure when required."""
    if not result or result.get("visual_mode") != PROCEDURAL:
        return meta
    meta["visual_mode"] = PROCEDURAL
    meta["animation_style"] = result["style"]
    if result.get("illustrative") and result.get("description_note"):
        meta["illustrative_reconstruction"] = True
        meta["description"] = meta.get("description", "").rstrip() + "\n\n" + result["description_note"]
    return meta
