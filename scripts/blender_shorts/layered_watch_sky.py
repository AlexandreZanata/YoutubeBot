"""Extract the watch engraving's sky and independently movable cloud tones."""

from __future__ import annotations

import cv2
import numpy as np


# Hand-traced clear-sky tones in the attached 1672 × 941 engraving. The grid
# follows its illumination towards the valley while omitting individual clouds.
_SOURCE_WIDTH, _SOURCE_HEIGHT = 1672, 941
_X_GUIDES = (0, 250, 470, 665, 850, 1040, 1230, 1450, 1671)
_Y_GUIDES = (0, 58, 122, 185, 254, 328, 424, 940)
_TONE_GUIDES = (
    (50, 72, 98, 115, 127, 143, 150, 168, 176),
    (59, 106, 143, 144, 143, 160, 161, 174, 188),
    (70, 155, 191, 182, 173, 187, 190, 201, 206),
    (85, 190, 219, 209, 202, 203, 200, 210, 219),
    (111, 212, 230, 225, 222, 221, 216, 219, 234),
    (146, 225, 238, 236, 233, 232, 229, 231, 239),
    (181, 228, 238, 240, 239, 239, 236, 236, 240),
    (192, 232, 240, 241, 240, 240, 239, 239, 240),
)


def _smoothstep(value: np.ndarray) -> np.ndarray:
    phase = np.clip(value, 0.0, 1.0)
    return phase * phase * (3.0 - 2.0 * phase)


def _tone_field(width: int, height: int) -> np.ndarray:
    x = np.linspace(0, _SOURCE_WIDTH - 1, width)
    y = np.linspace(0, _SOURCE_HEIGHT - 1, height)
    rows = np.array([np.interp(x, _X_GUIDES, values) for values in _TONE_GUIDES], dtype=np.float32)
    base = np.column_stack([np.interp(y, _Y_GUIDES, column) for column in rows.T]).astype(np.float32)
    return cv2.GaussianBlur(base, (0, 0), height * 0.024, borderType=cv2.BORDER_REFLECT_101)


def _drawn_grain(source: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    # Sample the exposed upper-left border, where the plate has strokes and no
    # cloud contours. Two warped samples suppress the seams of a repeated clip.
    height, width = source.shape[:2]
    donor = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)[
        round(height * 0.008):round(height * 0.127),
        round(width * 0.01):round(width * 0.161),
    ].astype(np.float32)
    etched = donor - cv2.GaussianBlur(donor, (0, 0), 3.2)
    passage_a = cv2.remap(etched, x * .89 + y * .16, y * .91 - x * .083,
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    passage_b = cv2.remap(etched, x * 1.04 - y * .081 + 48.7, y * .84 + x * .104 + 27.3,
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    mix = 0.52 + 0.26 * np.sin(x * 0.013 + y * 0.021)
    taper = 0.52 - 0.23 * _smoothstep(x / width) + 0.08 * _smoothstep((height * 0.25 - y) / (height * 0.25))
    return (passage_a * mix + passage_b * (1.0 - mix)) * taper


def _reflection_map(covered: np.ndarray, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # Reflect texture into the occluded margin so translating it over a peak
    # reveals more engraving. The nearest sky sample is a fallback for curves
    # where a straight reflection reaches another part of the silhouette.
    distance, labels = cv2.distanceTransformWithLabels(
        covered.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    available = ~covered
    nearest = np.empty((int(labels.max()) + 1, 2), dtype=np.float32)
    nearest[labels[available], 0] = x[available]
    nearest[labels[available], 1] = y[available]
    nearest_x, nearest_y = nearest[labels].transpose(2, 0, 1)
    reflected_x = nearest_x + 0.79 * (nearest_x - x)
    reflected_y = nearest_y + 0.79 * (nearest_y - y)
    through_ground = cv2.remap(covered.astype(np.float32), reflected_x, reflected_y, cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT_101) > 0.01
    reflected_x = np.where(through_ground, nearest_x, reflected_x)
    reflected_y = np.where(through_ground, nearest_y, reflected_y)
    fade = 1.0 - _smoothstep((distance - 72.0) / 106.0)
    return reflected_x, reflected_y, fade


def _continued_delta(delta: np.ndarray, covered: np.ndarray,
                     reflection: tuple[np.ndarray, np.ndarray, np.ndarray]) -> np.ndarray:
    reflect_x, reflect_y, fade = reflection
    extension = cv2.remap(delta, reflect_x, reflect_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return np.where(covered[..., None], extension * fade[..., None], delta)


def _cloud_layer(base: np.ndarray, wanted: np.ndarray, use_pixel: np.ndarray) -> np.ndarray:
    """Encode an exact byte-domain source-over match with the least usable opacity."""
    delta = np.where(use_pixel[..., None], wanted - base, 0.0)
    room = np.where(delta >= 0.0, 255.0 - base, base)
    minimum = np.divide(np.abs(delta), room, out=np.zeros_like(delta), where=room > 0).max(axis=-1)
    alpha8 = np.clip(np.ceil(minimum * 255.0), 0, 255).astype(np.uint8)
    alpha = alpha8[..., None].astype(np.float32) / 255.0
    color_shift = np.divide(delta, alpha, out=np.zeros_like(delta), where=alpha > 0)
    foreground = np.rint(np.clip(base + color_shift, 0, 255)).astype(np.uint8)
    foreground[alpha8 == 0] = 0
    return np.dstack((foreground, alpha8))


def split_sky(source: np.ndarray, land_cover: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """Return the clean sky, cloud shadows and cloud banks as straight-alpha BGRA."""
    if source.dtype != np.uint8 or source.ndim != 3 or source.shape[2] != 3:
        raise ValueError("source must be a BGR uint8 engraving")
    if land_cover.dtype != np.bool_ or land_cover.shape != source.shape[:2]:
        raise ValueError("land_cover must be a boolean mask matching the engraving")
    height, width = source.shape[:2]
    if height < 64 or width < 64 or land_cover.all():
        raise ValueError("the engraving must have a visible sky region")
    y, x = np.mgrid[:height, :width].astype(np.float32)
    source_float = source.astype(np.float32)
    tone = _tone_field(width, height) + _drawn_grain(source, x, y)
    tone_sky = tone[..., None] + np.array([-3.4, 0.0, 2.5], dtype=np.float32)

    # Keep the unbroken graphite at the edge of the plate anchored. Only the
    # band leading into the first billowing clouds is gradually separated.
    cloud_region = _smoothstep((x / width - 0.222) / 0.133)
    reflection = _reflection_map(land_cover, x, y)
    anchored_ink = np.where(land_cover[..., None], 0.0, source_float - tone_sky) * (1.0 - cloud_region[..., None])
    mixed = tone_sky + _continued_delta(anchored_ink, land_cover, reflection)
    clean8 = np.rint(np.clip(mixed, 0, 255)).astype(np.uint8)
    base = clean8.astype(np.float32)
    delta = np.where(land_cover[..., None], 0.0, source_float - base)
    delta = _continued_delta(delta, land_cover, reflection)
    wanted = np.rint(np.clip(base + delta, 0, 255))
    brightness = ((wanted - base) @ np.array([0.114, 0.587, 0.299], dtype=np.float32)) >= 0.0
    return [
        ("sky-base", np.dstack((clean8, np.full((height, width), 255, dtype=np.uint8)))),
        ("cloud-shadows", _cloud_layer(base, wanted, ~brightness)),
        ("cloud-banks", _cloud_layer(base, wanted, brightness)),
    ]
