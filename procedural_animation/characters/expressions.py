"""Facial expressions as blendable numeric parameters.

Blending two expressions is a linear mix of their parameters, so emotion changes animate smoothly
and any pair of emotions has a valid in-between face.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Expression:
    brow_raise: float = 0.0   # -1 lowered ... 1 raised
    brow_tilt: float = 0.0    # 0 flat ... 1 inner ends raised (sad / worried)
    eye_open: float = 1.0     # 0 closed ... 1 normal ... 1.3 wide
    eye_smile: float = 0.0    # 0 round eyes ... 1 happy arcs
    mouth_curve: float = 0.0  # -1 frown ... 1 smile
    mouth_open: float = 0.0   # 0 closed ... 1 round "oh"
    droop: float = 0.0        # degrees added to the neck bend
    posture: float = 0.0      # degrees added to the torso lean (slump)

    def mix(self, other: "Expression", u: float) -> "Expression":
        return Expression(**{f.name: getattr(self, f.name) + (getattr(other, f.name) - getattr(self, f.name)) * u
                             for f in fields(self)})


EXPRESSIONS: dict[str, Expression] = {
    "neutral": Expression(),
    "happy": Expression(brow_raise=0.25, eye_open=0.9, eye_smile=0.75, mouth_curve=0.95, droop=-2.0, posture=-2.0),
    "sad": Expression(brow_raise=-0.1, brow_tilt=0.9, eye_open=0.75, mouth_curve=-0.8, droop=9.0, posture=4.0),
    "worried": Expression(brow_raise=0.45, brow_tilt=0.65, eye_open=1.1, mouth_curve=-0.3, droop=3.0, posture=1.5),
    "surprised": Expression(brow_raise=1.0, eye_open=1.3, mouth_open=1.0, droop=-3.0, posture=-2.0),
    "tired": Expression(brow_raise=-0.3, brow_tilt=0.25, eye_open=0.4, mouth_curve=-0.25, droop=7.0, posture=6.0),
    "relieved": Expression(brow_raise=0.1, eye_open=0.35, eye_smile=0.8, mouth_curve=0.55, droop=-1.0, posture=-3.0),
}


def blend(from_name: str, to_name: str, u: float) -> Expression:
    return EXPRESSIONS[from_name].mix(EXPRESSIONS[to_name], u)
