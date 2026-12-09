"""Art direction and timing targets for new Whispers From Heaven Shorts."""

from __future__ import annotations

import hashlib
from colorsys import hls_to_rgb

CHANNEL = "whispers-from-heaven"
DURATION_TARGET = (35, 120)
SCRIPT_MAX_WORDS = 330
LOOKS = ("sacred_engraving", "paper_dawn")
MATERIALS = {
    "sacred_engraving": "Sacred engraving with drawn intaglio lines, stipple and strong silhouettes",
    "paper_dawn": "Layered cut-paper relief with bevelled edges, paper fibres and soft cast shadows",
}
PREVIEW_TOPICS = (
    "Elijah and the Quiet Voice: When God Speaks After the Fire",
    "Ruth and the Grain Left Behind: When Kindness Makes Room",
)


def check_upload_duration(seconds: float) -> None:
    """Keep an overlength new Short local for editorial review."""
    maximum = DURATION_TARGET[1]
    if not 0 < seconds <= maximum:
        raise ValueError(f"Whispers Shorts require a valid duration of at most {maximum} s; got {seconds:.2f} s")

# Color families pair the dominant tones with a smaller, readable accent.
_COLOUR_PAIRS = ((222, 32), (151, 47), (306, 38), (174, 17), (26, 192), (253, 54))


def _color(hue: float, lightness: float, saturation: float) -> str:
    red, green, blue = hls_to_rgb((hue % 360) / 360, lightness, saturation)
    return f"#{round(red * 255):02X}{round(green * 255):02X}{round(blue * 255):02X}"


def art_direction(topic: str, look: str | None = None) -> tuple[str, dict[str, str]]:
    """Choose a reproducible material and episode palette from its topic."""
    story = " ".join(topic.casefold().split())
    digest = hashlib.sha256(story.encode("utf-8")).digest()
    pilot = next((index for index, name in enumerate(PREVIEW_TOPICS) if name.casefold() == story), None)
    look = look or LOOKS[pilot if pilot is not None else digest[0] % len(LOOKS)]
    if look not in LOOKS:
        raise ValueError(f"unknown Whispers Shorts look: {look}")
    shade, accent = _COLOUR_PAIRS[pilot if pilot is not None else digest[1] % len(_COLOUR_PAIRS)]
    shade += (digest[2] - 128) / 14
    accent += (digest[3] - 128) / 13
    paper = look == "paper_dawn"
    return look, {
        "bg": _color(shade, 0.13 if paper else 0.10, 0.38),
        "paper": _color(accent + 4, 0.80, 0.45),
        "ink": _color(shade - 3, 0.08, 0.34),
        "ink_soft": _color(shade - 6, 0.25, 0.31),
        "accent": _color(accent, 0.63, 0.66),
        "shade": _color(shade + 3, 0.52 if paper else 0.42, 0.26),
        "highlight": _color(accent + 5, 0.90, 0.55),
        "ground": _color(shade + 12, 0.31, 0.36),
    }


def palette_brief(palette: dict[str, str]) -> str:
    return (f"{palette['bg']} background and {palette['ink_soft']} shadows, {palette['shade']} midtones, "
            f"{palette['accent']} focal accent and {palette['highlight']} highlights")


def image_brief(topic: str) -> str:
    look, palette = art_direction(topic)
    return (f"Episode art direction: {MATERIALS[look]}. Palette: {palette_brief(palette)}. "
            "Give this story its own setting, focal object and composition. Keep period detail reverent. "
            "Use faceless figures or back views, and communicate divine presence through scenery or light.")
