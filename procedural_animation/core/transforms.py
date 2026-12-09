"""Small 2D affine algebra independent of any renderer.

A matrix is ``(a, b, c, d, e, f)`` mapping ``x' = a*x + c*y + e`` and ``y' = b*x + d*y + f``.
"""

from __future__ import annotations

import math

Mat = tuple[float, float, float, float, float, float]
IDENTITY: Mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def translate(tx: float, ty: float) -> Mat:
    return (1.0, 0.0, 0.0, 1.0, tx, ty)


def scale(sx: float, sy: float | None = None) -> Mat:
    return (sx, 0.0, 0.0, sx if sy is None else sy, 0.0, 0.0)


def rotate(degrees: float) -> Mat:
    """Rotation by ``degrees`` (clockwise on a y-down screen)."""
    r = math.radians(degrees)
    c, s = math.cos(r), math.sin(r)
    return (c, s, -s, c, 0.0, 0.0)


def compose(outer: Mat, inner: Mat) -> Mat:
    """Matrix applying ``inner`` first and then ``outer``."""
    a1, b1, c1, d1, e1, f1 = outer
    a2, b2, c2, d2, e2, f2 = inner
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def chain(*mats: Mat) -> Mat:
    """Compose left-to-right as outermost-to-innermost."""
    result = IDENTITY
    for mat in mats:
        result = compose(result, mat)
    return result


def apply(m: Mat, x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def local(tx: float, ty: float, rotation: float = 0.0, sx: float = 1.0, sy: float | None = None) -> Mat:
    """Translate * rotate * scale, the usual node-local transform."""
    return chain(translate(tx, ty), rotate(rotation), scale(sx, sy))
