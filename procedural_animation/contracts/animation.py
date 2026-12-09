"""Action catalog: the single source of truth for what an action may do.

The validator, the compiler, the documentation and the AI director prompt are all derived from this
table, so they can never disagree. To add an action: add its spec here, implement it in
``core/scene.py::resolve_actions`` and (for visual effects) in the evaluator.
"""

from __future__ import annotations

from dataclasses import dataclass

CHARACTER, OBJECT, GROUP = "character", "object", "group"
ANY = (CHARACTER, OBJECT, GROUP)

ATTACH_POINTS = ("back", "hands", "hand_r", "hand_l", "head")
EMOTIONS = ("neutral", "happy", "sad", "worried", "surprised", "tired", "relieved")
KEYFRAME_PROPERTIES = ("position", "rotation", "scale", "opacity")
PARAM_QUANT_STEPS = 48


@dataclass(frozen=True)
class ActionSpec:
    name: str
    targets: tuple[str, ...]
    channel: str                       # actions in the same channel cannot overlap on one target
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    default_duration: float = 0.5
    default_ease: str = "ease_in_out"
    description: str = ""


def _s(*args, **kwargs) -> ActionSpec:
    return ActionSpec(*args, **kwargs)


ACTIONS: dict[str, ActionSpec] = {a.name: a for a in (
    _s("walk", (CHARACTER,), "locomotion", ("to",), ("ease",), 4.0, "trapezoid",
       "Walk to a stage position at a constant pace; the gait phase follows the distance."),
    _s("run", (CHARACTER,), "locomotion", ("to",), ("ease",), 2.5, "trapezoid", "Run to a stage position."),
    _s("step", (CHARACTER,), "locomotion", ("to",), ("ease",), 0.9, "trapezoid",
       "Take one short walking step to a stage position with planted-foot gait."),
    _s("hesitate", (CHARACTER,), "locomotion", (), ("intensity",), 1.2, "ease_in_out",
       "Make a small forward step and back while glancing down."),
    _s("turn", (CHARACTER,), "locomotion", ("value",), (), 0.3, "ease_in_out", "Face `value`: left or right."),
    _s("sit", (CHARACTER,), "locomotion", (), ("on",), 1.4, "ease_in_out",
       "Sit down. With `on` (a chair/bench/stone entity id) the hips land on its seat; otherwise on the ground."),
    _s("stand", (CHARACTER,), "locomotion", (), (), 1.2, "ease_in_out", "Stand up from sitting."),
    _s("idle", (CHARACTER,), "none", (), (), 1.0, "linear", "Explicit pause; characters always breathe."),
    _s("look_down", (CHARACTER,), "head", (), ("hold", "intensity"), 1.5, "ease_in_out",
       "Lower the head and eyes. `hold` keeps the head down until look_forward."),
    _s("look_up", (CHARACTER,), "head", (), ("hold", "intensity"), 1.5, "ease_in_out", "Raise the head and eyes."),
    _s("look_forward", (CHARACTER,), "head", (), (), 0.5, "ease_in_out", "Return a held head pose to neutral."),
    _s("point", (CHARACTER,), "arm", ("at",), ("hold",), 1.5, "ease_in_out",
       "Point with the near arm at a stage position or an entity id."),
    _s("inspect", (CHARACTER,), "arm", ("at",), ("hold",), 1.8, "ease_in_out",
       "Lean and use both hands to examine an object or diagram."),
    _s("operate", (CHARACTER,), "arm", (), ("hold",), 1.6, "ease_in_out",
       "Work a control panel with both hands and a focused posture."),
    _s("present", (CHARACTER,), "arm", ("at",), ("hold",), 1.8, "ease_in_out",
       "Open both arms toward a diagram while addressing the audience."),
    _s("wave", (CHARACTER,), "arm", (), (), 1.8, "ease_in_out", "Wave with the near arm."),
    _s("emotion", (CHARACTER,), "emotion", ("value",), (), 0.6, "ease_in_out",
       "Change expression to one of: " + ", ".join(EMOTIONS) + "."),
    _s("receive", (CHARACTER,), "attach", ("object",), ("point",), 0.9, "ease_in",
       "An object drops/flies onto the character's `point` (default back) and stays attached; it adds load."),
    _s("carry", (CHARACTER,), "attach", ("object",), ("point",), 0.9, "ease_in_out",
       "Pick an object up into the hands (default point `hands`) and keep carrying it."),
    _s("put_down", (CHARACTER,), "attach", ("object",), ("to",), 0.9, "bounce_out",
       "Release an attached object onto the floor at `to` (default: just ahead of the character)."),
    _s("move", (OBJECT, GROUP), "position", ("to",), ("ease",), 1.0, "ease_in_out", "Move an object or group."),
    _s("rotate", (OBJECT, GROUP), "rotation", ("value",), (), 1.0, "ease_in_out", "Rotate to `value` degrees."),
    _s("scale", (OBJECT, GROUP, CHARACTER), "scale", ("value",), (), 1.0, "ease_in_out", "Scale to `value`."),
    _s("fade", ANY, "opacity", ("value",), (), 0.6, "ease_in_out", "Fade opacity to `value` (0..1)."),
    _s("appear", ANY, "opacity", (), (), 0.5, "ease_out", "Fade in from invisible."),
    _s("disappear", ANY, "opacity", (), (), 0.5, "ease_in", "Fade out to invisible."),
    _s("draw_on", (OBJECT,), "draw", (), (), 1.2, "ease_in_out", "Draw the object's outline progressively."),
    _s("param", (OBJECT,), "param", ("name", "value"), ("ease",), 1.0, "ease_in_out",
       "Animate a declared numeric object parameter; values are quantized to 48 steps for picture caching."),
    _s("keyframes", ANY, "keyframes", ("property", "keys"), (), 1.0, "linear",
       "Free keyframe track for position, rotation, scale or opacity. `keys` times are relative to the action start."),
)}

# Fields an action may carry. Everything else is rejected so hallucinated parameters fail loudly.
COMMON_FIELDS = ("id", "target", "type", "start", "duration", "end", "ease")
ALL_FIELDS = set(COMMON_FIELDS) | {f for a in ACTIONS.values() for f in (*a.required, *a.optional)}

CAMERA_TYPES = ("static", "pan_left", "pan_right", "pan_up", "pan_down", "zoom_in", "zoom_out",
                "slow_zoom_in", "slow_zoom_out", "follow", "focus", "frame")
EASING_NAMES = ("linear", "ease_in", "ease_out", "ease_in_out", "ease_out_back", "bounce_out", "trapezoid")
TRANSITION_TYPES = ("cut", "fade", "dip", "wipe_left", "wipe_right", "push_left", "push_right", "iris", "match_cut")


def catalog() -> dict:
    """Machine-readable action catalog for docs and the AI director prompt."""
    return {name: {"targets": list(a.targets), "channel": a.channel, "required": list(a.required),
                   "optional": list(a.optional), "default_duration": a.default_duration,
                   "default_ease": a.default_ease, "description": a.description}
            for name, a in ACTIONS.items()}
