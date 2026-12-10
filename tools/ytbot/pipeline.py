"""Batch orchestration: catalog, assets, render, upload and scheduling."""

from __future__ import annotations

import json
from pathlib import Path

from . import assets, audio_tools, chat, config, logic, render, upload_reconcile, video_details, youtube


def log(message: str) -> None:
    print(f"[pipeline] {message}", flush=True)


def _open_conversation(context, run_dir: Path):
    record_path = run_dir / "record.json"
    record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.is_file() else {}
    url = record.get("conversation")
    if not url:
        return None
    page = context.new_page()
    page.goto(url, timeout=90000)
    page.wait_for_timeout(8000)
    return page


def article_stage(context, topic: str) -> Path:
    run_dir = logic.run_path(topic)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "topic.txt").write_text(topic, encoding="utf-8")
    logic.set_run_field(run_dir, topic=topic)
    article = run_dir / "article.txt"
    if (article.is_file() and article.stat().st_size >= config.MIN_ARTICLE_CHARS
            and (not config.MAX_ARTICLE_CHARS or article.stat().st_size <= config.MAX_ARTICLE_CHARS)):
        return run_dir
    page = context.new_page()
    try:
        text = chat.generate_article(page, topic, run_dir)
        if len(text) < config.MIN_ARTICLE_CHARS:
            page.close()
            page = context.new_page()
            chat.generate_article(page, topic, run_dir, config.ARTICLE_RETRY)
        logic.set_run_field(run_dir, conversation=page.url)
        logic.record_event(run_dir, "article", "ok", f"{(run_dir / 'article.txt').stat().st_size} bytes")
    finally:
        page.close()
    return run_dir


def _check_audio(run_dir: Path) -> None:
    """Fail when the captured audio cannot belong to the saved article."""
    from src.engine.audio_mixer import get_audio_duration

    article = run_dir / "article.txt"
    audio = run_dir / "narration.aac"
    if not article.is_file() or not audio.is_file():
        return
    chars = len(article.read_text(encoding="utf-8"))
    if chars < 2000:
        return
    expected = chars / 6 / 150 * 60
    actual = get_audio_duration(audio)
    # A calm channel can legitimately take much longer than the 150 wpm estimate;
    # only a truncated capture (far shorter than the article) is a mismatch.
    if expected >= 60 and actual > 0 and actual < expected * 0.5:
        raise RuntimeError(
            f"narration does not match the article (audio {actual / 60:.1f} min, "
            f"expected about {expected / 60:.1f} min)")


def _article_audio(context, topic: str, run_dir: Path) -> None:
    narration = next((run_dir / f"narration{ext}" for ext in (".aac", ".webm") if (run_dir / f"narration{ext}").is_file()), None)
    need_article = not (run_dir / "article.txt").is_file()
    if (not need_article and config.MAX_ARTICLE_CHARS
            and (run_dir / "article.txt").stat().st_size > config.MAX_ARTICLE_CHARS):
        (run_dir / "article.txt").rename(run_dir / "article.too-long.txt")
        need_article = True
    need_audio = narration is None
    if not need_article and not need_audio:
        _check_audio(run_dir)
        return
    page = context.new_page() if need_article else None
    try:
        if need_article:
            chat.generate_article(page, topic, run_dir)
            logic.set_run_field(run_dir, conversation=page.url)
            logic.record_event(run_dir, "article", "ok", f"{(run_dir / 'article.txt').stat().st_size} bytes")
        if need_audio:
            logic.require_free_space(run_dir, 0.8, "audio stage")
            # Local ZONOS3-Mini narration (owner-approved voices); web services only write text/images now.
            from . import zonos
            article_text = (run_dir / "article.txt").read_text(encoding="utf-8")
            slug = config.CHANNEL.slug if config.CHANNEL else None
            zonos.narrate(article_text, run_dir / "narration.aac", channel_slug=slug, kind="long")
            logic.record_event(run_dir, "audio", "ok")
            _check_audio(run_dir)
    finally:
        if page is not None:
            page.close()


def _extra_assets(context, topic: str, run_dir: Path) -> None:
    if not (run_dir / "metadata.json").is_file():
        assets.generate_metadata(context, run_dir, topic)
        logic.record_event(run_dir, "metadata", "ok")
    if not (run_dir / "thumbnail.png").is_file():
        try:
            style = json.loads((run_dir / "record.json").read_text(encoding="utf-8")).get("thumbnail_style", "dense")
        except (OSError, ValueError):
            style = "dense"
        if style == "classic" and not (config.PROMPTS / "thumbnail-classic.txt").is_file():
            style = "dense"
        assets.generate_thumbnail(context, run_dir, style)
        logic.record_event(run_dir, "thumbnail", "ok")
    if not (run_dir / "video.mp4").is_file():
        logic.require_free_space(run_dir, 0.8, "render stage")
        fitted = audio_tools.fit_narration(run_dir)
        logic.record_event(run_dir, "duration", "ok", fitted.name)
        render.render_video(run_dir)
        logic.record_event(run_dir, "render", "ok")


def asset_stage(context, topic: str, *, visual_mode: str = "static") -> Path:
    if visual_mode != "static":
        from .shorts_video.models import assert_shorts_scope
        assert_shorts_scope("long-form", visual_mode=visual_mode)
    run_dir = logic.run_path(topic)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "topic.txt").write_text(topic, encoding="utf-8")
    logic.set_run_field(run_dir, topic=topic)
    logic.record_event(run_dir, "topic", "ok", topic)
    _article_audio(context, topic, run_dir)
    _extra_assets(context, topic, run_dir)
    return run_dir


def _repair_details(context, run_dir: Path, data: dict) -> None:
    """Apply title, description, tags and thumbnail to a draft that was found, not uploaded, by this run."""
    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    page = youtube.open_edit(context, data["videoId"])
    try:
        video_details.apply_details(page, run_dir, meta, custom_thumbnail=True)
        data["detailsApplied"] = True
        youtube.write_result(run_dir, data)
    except Exception as error:
        log(f"details repair deferred for {data['videoId']}: {error}")
    finally:
        page.close()


def _finish_end_screen(context, run_dir: Path, data: dict) -> None:
    page = youtube.open_edit(context, data["videoId"])
    try:
        youtube.wait_for_checks(page)
        youtube.add_end_screen(page)
    finally:
        page.close()
    data["endScreen"] = True
    youtube.write_result(run_dir, data)


def upload_stage(context, topic: str, slot) -> None:
    run_dir = logic.run_path(topic)
    upload_path = run_dir / "upload.json"
    if not upload_path.is_file() and (run_dir / "upload-attempt.json").is_file():
        meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
        if upload_reconcile.reconcile_attempt(context, run_dir, topic, meta) == "found":
            return upload_stage(context, topic, slot)
    if upload_path.is_file():
        data = json.loads(upload_path.read_text(encoding="utf-8"))
        if data.get("detailsApplied") is False:
            _repair_details(context, run_dir, data)
        if not data.get("endScreen"):
            _finish_end_screen(context, run_dir, data)
        if not data.get("scheduled"):
            data = youtube.schedule_existing(context, run_dir, data, logic.slot_from_label(data.get("slot", ""), slot))
        logic.set_run_field(run_dir, slot=data.get("slot", ""), video=data.get("url", ""))
        logic.record_event(run_dir, "upload", "ok", data.get("url", "") + " at " + data.get("slot", ""))
        return
    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    result = youtube.upload_and_schedule_with_context(context, run_dir, meta, slot)
    logic.set_run_field(run_dir, slot=logic.slot_label(slot), video=result["url"])
    logic.record_event(run_dir, "upload", "ok", result["url"] + " at " + result["slot"])
