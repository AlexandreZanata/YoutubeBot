"""Flex the pines painted into the seated-knight engraving with a periodic gust."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Pine:
    """Tip, fixed trunk and crown width in the reference 1920-by-1080 frame."""

    tip: tuple[int, int]
    trunk: tuple[int, int]
    half_width: int
    sway: float


PINES = (
    Pine((890, 515), (886, 708), 57, 12.1),
    Pine((1118, 578), (1115, 747), 54, 11.5),
    Pine((1198, 621), (1200, 760), 40, 10.0),
    Pine((1270, 680), (1269, 800), 32, 8.7),
    Pine((1317, 720), (1309, 828), 28, 7.2),
    Pine((1361, 754), (1360, 842), 23, 5.0),
    Pine((1464, 738), (1463, 852), 30, 8.0),
    Pine((1505, 764), (1504, 878), 26, 6.4),
)

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080


def ease(values):
    t = np.clip(values, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Crown:
    """Guide a local inverse warp with a feathered crown and an anchored trunk."""

    def __init__(self, spec: Pine, width: int, height: int, offset: float):
        sx, sy = width / REFERENCE_WIDTH, height / REFERENCE_HEIGHT
        tx, ty = spec.tip[0] * sx, spec.tip[1] * sy
        bx, by = spec.trunk[0] * sx, spec.trunk[1] * sy
        radius = spec.half_width * sx
        feather = (12.0 + spec.sway * 1.35) * sx
        top_feather = (13.0 + spec.sway * .45) * sy
        padding = radius + feather + 6.0 * sx
        left, right = math.floor(min(tx, bx) - padding), math.ceil(max(tx, bx) + padding)
        top, bottom = math.floor(ty - top_feather - 4.0 * sy), math.ceil(by + 5.0 * sy)
        self.crop = (slice(top, bottom), slice(left, right))

        self.y, self.x = np.indices((bottom - top, right - left), dtype=np.float32)
        height_fraction = np.clip((self.y + top - ty) / (by - ty), 0.0, 1.0)
        centerline = tx + (bx - tx) * height_fraction
        core_width = (3.5 * sx + radius * height_fraction ** .81)
        horizontal = np.abs(self.x + left - centerline)
        edge = ease((core_width + feather - horizontal) / feather)
        rising = (1.0 - height_fraction) ** 1.62
        above_tip = ease((self.y + top - ty + top_feather) / top_feather)
        self.flex = rising * edge * above_tip
        lateral = ease((horizontal - 3.0 * sx) / np.maximum(core_width, 1.0))
        self.branch = self.flex * lateral * (.72 + .28 * np.cos((self.y + top - ty) * .17 / sy))
        self.map_x = np.empty_like(self.x)
        self.map_y = np.empty_like(self.y)
        self.warped = np.empty((*self.x.shape, 3), dtype=np.uint8)
        self.sway = spec.sway * sx
        self.drop = spec.sway * .13 * sy
        self.delay = (spec.tip[0] - PINES[0].tip[0]) / REFERENCE_WIDTH * .042
        self.offset = offset
        self.horizontal = np.empty_like(self.x)

    def apply(self, frame: np.ndarray, phase: float) -> None:
        clock = math.tau * (phase - self.delay)
        # Slow changes in wind strength carry a rolling gust and a quicker branch response.
        swell = .73 + .27 * (.5 + .5 * math.sin(3 * clock - .42))
        gust = swell * (.61 * math.sin(10 * clock + self.offset)
                        + .26 * math.sin(7 * clock + .83)
                        + .13 * math.sin(17 * clock - .39))
        flutter = .125 * self.sway * (.77 * math.sin(25 * clock - self.offset)
                                      + .23 * math.sin(33 * clock + .6))
        # Remap the existing art once per crown, including its finely engraved edges.
        np.multiply(self.flex, -self.sway * gust, out=self.map_x)
        np.multiply(self.branch, flutter, out=self.horizontal)
        self.map_x -= self.horizontal
        self.map_x += self.x
        np.multiply(self.flex, -self.drop * gust * gust, out=self.map_y)
        self.map_y += self.y
        region = frame[self.crop]
        cv2.remap(region, self.map_x, self.map_y, cv2.INTER_CUBIC,
                  dst=self.warped, borderMode=cv2.BORDER_REFLECT_101)
        region[:] = self.warped


class ForestWind:
    """Apply repeatable in-place background wind to the artwork's original pines."""

    def __init__(self, plate: np.ndarray):
        if plate.ndim != 3 or plate.shape[2] != 3 or plate.dtype != np.uint8:
            raise ValueError("expected a uint8 BGR engraving")
        height, width = plate.shape[:2]
        if width < 64 or height < 64:
            raise ValueError("the engraving must be at least 64 pixels on each axis")
        offsets = (.04, -.12, .23, -.09, .12, -.18, .17, -.07)
        self.crowns = tuple(Crown(pine, width, height, offset) for pine, offset in zip(PINES, offsets))
        self.shape = plate.shape

    def apply(self, frame: np.ndarray, phase: float) -> None:
        if frame.shape != self.shape or frame.dtype != np.uint8:
            raise ValueError("the frame must match the BGR engraving")
        phase %= 1.0
        for crown in self.crowns:
            crown.apply(frame, phase)
