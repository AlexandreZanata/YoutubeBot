"""Resolution- and aspect-independent composition.

Storyboard coordinates are *stage* coordinates inside the style's action area for the output aspect
(0,0 top-left, 1,1 bottom-right of that area). Sizes are *body units*: 1.0 is a standing character.
``FrameLayout`` maps both to pixels, so the same storyboard re-composes for 16:9, 9:16 and 1:1
instead of being cropped; each aspect has its own action and subtitle areas in the style.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..styles import Style

Vec = tuple[float, float]


def classify_aspect(width: int, height: int) -> str:
    ratio = width / height
    if ratio >= 1.2:
        return "landscape"
    if ratio <= 0.83:
        return "portrait"
    return "square"


@dataclass(frozen=True)
class FrameLayout:
    width: int
    height: int
    aspect: str
    area: tuple[float, float, float, float]       # action area as fractions of the frame
    subtitle_area: tuple[float, float, float, float]
    unit: float                                    # pixels per body unit at body_scale 1
    stroke_scale: float                            # px multiplier relative to a 1080 px short side

    @property
    def area_px(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = self.area
        return x0 * self.width, y0 * self.height, x1 * self.width, y1 * self.height

    def stage_to_px(self, sx: float, sy: float) -> Vec:
        x0, y0, x1, y1 = self.area_px
        return x0 + sx * (x1 - x0), y0 + sy * (y1 - y0)

    def px_to_stage(self, px: float, py: float) -> Vec:
        x0, y0, x1, y1 = self.area_px
        return (px - x0) / (x1 - x0), (py - y0) / (y1 - y0)

    def body_per_stage(self, body_scale: float = 1.0) -> Vec:
        """Body units per stage unit horizontally and vertically (for distances and gaits)."""
        x0, y0, x1, y1 = self.area_px
        unit = self.unit * body_scale
        return (x1 - x0) / unit, (y1 - y0) / unit

    def subtitle_margin_v(self) -> int:
        """Bottom margin in pixels for a bottom-centred caption inside the subtitle area."""
        return round((1.0 - self.subtitle_area[3]) * self.height)


def make_layout(width: int, height: int, style: Style) -> FrameLayout:
    if width < 64 or height < 64 or width % 2 or height % 2:
        raise ValueError(f"frame size must be even and at least 64 px, got {width}x{height}")
    aspect = classify_aspect(width, height)
    area = style.area(aspect)
    ay0, ay1 = area.action_area[1], area.action_area[3]
    unit = area.character_height * (ay1 - ay0) * height
    return FrameLayout(width, height, aspect, tuple(area.action_area), tuple(area.subtitle_area), unit,
                       min(width, height) / 1080.0)
