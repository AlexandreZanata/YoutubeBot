"""Skia (skia-python) CPU raster renderer.

Static vector content (environments, objects) is recorded once into ``skia.Picture`` objects and
replayed natively each frame; only characters, which change every frame, are drawn from Python.
The paper grain and vignette are baked once into a screen-fixed overlay bitmap.
"""

from __future__ import annotations

import math
import random
from collections import OrderedDict

import numpy as np

from .. import styles
from ..animations import easing
from ..assets import registry
from ..assets.registry import DisplayList, RadialGlow, Text
from ..core import camera as cam
from ..core import transforms as T
from ..core.layout import FrameLayout, make_layout
from ..core.scene import SceneRuntime, blend_entity_states
from ..core.scene_graph import GraphBuilder, RenderNode
from ..core.timeline import CompiledTimeline
from ..library.composer import COMPOSITION_ASSET
from .base import RendererUnavailable

try:  # pragma: no cover - exercised only where skia is missing
    import skia
except ImportError as exc:  # pragma: no cover
    raise RendererUnavailable(
        "skia-python is required for rendering (pip install skia-python==144.1); "
        "validation, planning and compilation work without it") from exc


def _color(hex_color: str, alpha: float = 1.0) -> int:
    return (max(0, min(255, round(alpha * 255))) << 24) | int(hex_color[1:], 16)


def _mat(m: T.Mat) -> "skia.Matrix":
    a, b, c, d, e, f = m
    return skia.Matrix.MakeAll(a, c, e, b, d, f, 0.0, 0.0, 1.0)


def _alpha8(alpha: float) -> int:
    return max(0, min(255, round(alpha * 255)))


def _tint(color: str, target: str, mix: float, alpha: float = 1.0) -> int:
    rgb = [round(int(color[i:i + 2], 16) * (1.0 - mix) + int(target[i:i + 2], 16) * mix) for i in (1, 3, 5)]
    return (_alpha8(alpha) << 24) | (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]


COMPONENT_CACHE_BYTES = 80 * 1024 * 1024


class SkiaRenderer:
    def __init__(self, timeline: CompiledTimeline, width: int, height: int):
        self.timeline = timeline
        self.width, self.height = width, height
        self.style = styles.load_compiled(timeline.style, timeline.meta)
        self.layout: FrameLayout = make_layout(width, height, self.style)
        self.runtimes = [SceneRuntime(s, timeline.characters) for s in timeline.scenes]
        self.graphs = [GraphBuilder(rt, self.layout, self.style) for rt in self.runtimes]
        self.surface = skia.Surface(width, height)
        self.canvas = self.surface.getCanvas()
        self._info = skia.ImageInfo.MakeN32Premul(width, height)
        self._buffer = np.zeros((height, width, 4), dtype=np.uint8)
        self._paints: dict = {}
        self._pictures: dict = {}
        self._paths: dict = {}
        self._env: dict = {}
        self._fonts: dict = {}
        self._camera_final_cache: dict[int, cam.CameraState] = {}
        self._node_cache: dict[int, tuple[float, list]] = {}
        self._state_cache: dict[int, tuple[float, dict]] = {}
        self.bg = _color(self.style.color("bg"))
        self._overlay = self._build_overlay()
        self._sacred_backdrops: OrderedDict = OrderedDict()
        self._sacred_components: OrderedDict = OrderedDict()
        self._sacred_component_bytes = 0
        self._sacred_sampling = skia.SamplingOptions(skia.FilterMode.kLinear)
        self._sacred_scrim = self._caption_scrim() if self.style.sacred else None

    # ------------------------------------------------------------------ frame
    def render_frame(self, t: float, pose_t: float | None = None) -> memoryview:
        self.draw(t, pose_t)
        self.surface.readPixels(self._info, self._buffer, self.width * 4, 0, 0)
        return memoryview(self._buffer)

    def draw(self, t: float, pose_t: float | None = None) -> None:
        pose_t = t if pose_t is None else pose_t
        canvas = self.canvas
        canvas.resetMatrix()
        canvas.clear(self.bg)
        scenes = self.timeline.scenes
        i = self.timeline.scene_at(t)
        # A transition into scene b straddles b.t0: [t0 - d/2, t0 + d/2].
        for b in (i, i + 1):
            if b >= len(scenes):
                continue
            tr = scenes[b].transition
            d = float(tr["duration"])
            if tr["type"] == "cut" or d <= 0.0:
                continue
            t0 = scenes[b].t0
            if b == 0:
                if t < t0 + d:
                    self._draw_scene(0, t, easing.smoothstep(easing.clamp01((t - t0) / d)), pose_t)
                    self._draw_overlay()
                    return
            elif t0 - d / 2.0 <= t <= t0 + d / 2.0:
                raw = easing.clamp01((t - (t0 - d / 2.0)) / d)
                self._transition(b - 1, b, t, tr, raw, pose_t)
                self._draw_overlay()
                return
        self._draw_scene(i, t, 1.0, pose_t)
        self._draw_overlay()

    def _local_t(self, index: int, t: float) -> float:
        scene = self.timeline.scenes[index]
        return max(scene.t0, min(t, scene.t1 + 1.0))

    def _camera_state(self, index: int, t: float) -> cam.CameraState:
        scene = self.timeline.scenes[index]
        local_t = self._local_t(index, t)
        runtime = self.runtimes[index]
        start = None
        if index > 0 and scene.camera_start == "continue":
            if index - 1 not in self._camera_final_cache:
                previous = self.timeline.scenes[index - 1]
                self._camera_final_cache[index - 1] = cam.camera_at(
                    previous.camera, previous.t1, self.layout,
                    self.runtimes[index - 1].position_of, self.style.motion.camera_intensity)
            start = self._camera_final_cache[index - 1]
        return cam.camera_at(scene.camera, local_t, self.layout, runtime.position_of,
                             self.style.motion.camera_intensity, start)

    @staticmethod
    def _blend_camera(a: cam.CameraState, b: cam.CameraState, p: float) -> cam.CameraState:
        return cam.CameraState(a.pan_x + (b.pan_x - a.pan_x) * p,
                               a.pan_y + (b.pan_y - a.pan_y) * p,
                               a.zoom + (b.zoom - a.zoom) * p)

    def _transition_at(self, t: float) -> tuple[int, dict, float] | None:
        scenes = self.timeline.scenes
        current = self.timeline.scene_at(t)
        for b in (current, current + 1):
            if b >= len(scenes):
                continue
            scene = scenes[b]
            tr = scene.transition
            d = float(tr["duration"])
            if tr["type"] == "cut" or d <= 0.0:
                continue
            if b == 0 and 0.0 <= t <= d:
                return b, tr, easing.clamp01(t / d)
            if b > 0 and scene.t0 - d / 2.0 <= t <= scene.t0 + d / 2.0:
                return b, tr, easing.clamp01((t - (scene.t0 - d / 2.0)) / d)
        return None

    def full_rate(self, t: float, fps: int = 30) -> bool:
        """True when camera or transition pixels must be sampled at the output rate."""
        if self._transition_at(t) is not None:
            return True
        index = self.timeline.scene_at(t)
        if self.timeline.scenes[index].environment["asset"] == COMPOSITION_ASSET:
            return True
        a = self._camera_state(index, t)
        b = self._camera_state(index, min(self.timeline.scenes[index].t1, t + 1.0 / fps))
        return (abs(a.pan_x - b.pan_x) + abs(a.pan_y - b.pan_y) + abs(a.zoom - b.zoom)) > 1e-5

    def _shared_ids(self, a: int, b: int) -> list[str]:
        left = {entity.id for entity in self.timeline.scenes[a].entities}
        return [entity.id for entity in self.timeline.scenes[b].entities if entity.id in left]

    def _nodes(self, index: int, pose_t: float) -> list:
        key = round(pose_t, 6)
        cached = self._node_cache.get(index)
        if cached is not None and cached[0] == key:
            return cached[1]
        nodes = self.graphs[index].build(self._local_t(index, pose_t), pose_t)
        self._node_cache[index] = (key, nodes)
        return nodes

    def _states(self, index: int, pose_t: float) -> dict:
        key = round(pose_t, 6)
        cached = self._state_cache.get(index)
        if cached is not None and cached[0] == key:
            return cached[1]
        states = self.runtimes[index].evaluate(self._local_t(index, pose_t), self.layout, pose_t)
        self._state_cache[index] = (key, states)
        return states

    def _draw_shared(self, a: int, b: int, t: float, p: float, camera: cam.CameraState,
                     pose_t: float | None = None) -> None:
        pose_t = t if pose_t is None else pose_t
        shared = self._shared_ids(a, b)
        if not shared:
            return
        states_a = self._states(a, pose_t)
        states_b = self._states(b, pose_t)
        states = {eid: blend_entity_states(states_a[eid], states_b[eid], p) for eid in shared}
        nodes = self.graphs[b].build_states(states, pose_t, pose_t, shared)
        self.canvas.save()
        self.canvas.concat(_mat(cam.camera_matrix(camera, self.layout, 1.0)))
        for node in nodes:
            self._draw_node(node)
        self.canvas.restore()

    def _draw_environment(self, index: int, camera: cam.CameraState, alpha: float) -> None:
        layered = alpha < 0.999
        if layered:
            self.canvas.saveLayerAlpha(None, _alpha8(alpha))
            self.canvas.clear(self.bg)
        for picture, parallax in self._env_layers(index):
            self.canvas.save()
            self.canvas.concat(_mat(cam.camera_matrix(camera, self.layout, parallax)))
            self.canvas.drawPicture(picture)
            self.canvas.restore()
        if layered:
            self.canvas.restore()

    def _draw_entities(self, index: int, t: float, camera: cam.CameraState, alpha: float,
                       exclude: set[str] | None = None, pose_t: float | None = None) -> None:
        pose_t = t if pose_t is None else pose_t
        layered = alpha < 0.999
        if layered:
            self.canvas.saveLayerAlpha(None, _alpha8(alpha))
        self.canvas.save()
        self.canvas.concat(_mat(cam.camera_matrix(camera, self.layout, 1.0)))
        for node in self._nodes(index, pose_t):
            if exclude is None or node.entity_id not in exclude:
                self._draw_node(node)
        self.canvas.restore()
        if layered:
            self.canvas.restore()

    def _wipe_path(self, kind: str, edge: float) -> tuple["skia.Path", "skia.Path"]:
        clip = skia.Path()
        line = skia.Path()
        amplitude = 7.0 * self.layout.stroke_scale
        points = []
        steps = 18
        for i in range(steps + 1):
            y = self.height * i / steps
            x = edge + amplitude * math.sin(i * 1.7) * math.sin(math.pi * i / steps)
            points.append((x, y))
        line.moveTo(*points[0])
        for point in points[1:]:
            line.lineTo(*point)
        if kind == "wipe_right":
            clip.moveTo(*points[0])
            for point in points[1:]:
                clip.lineTo(*point)
            clip.lineTo(self.width + amplitude, self.height)
            clip.lineTo(self.width + amplitude, 0)
        else:
            clip.moveTo(*points[0])
            for point in points[1:]:
                clip.lineTo(*point)
            clip.lineTo(-amplitude, self.height)
            clip.lineTo(-amplitude, 0)
        clip.close()
        return clip, line

    def _iris_center(self, b: int, t: float, transition: dict) -> tuple[float, float]:
        at = transition.get("at")
        if isinstance(at, str):
            position = self.runtimes[b].position_of(at, self._local_t(b, t))
            if position is not None:
                return self.layout.stage_to_px(*position)
        if isinstance(at, (list, tuple)) and len(at) == 2:
            return self.layout.stage_to_px(float(at[0]), float(at[1]))
        return self.width / 2.0, self.height / 2.0

    def _transition(self, a: int, b: int, t: float, transition: dict, raw_p: float,
                    pose_t: float | None = None) -> None:
        pose_t = t if pose_t is None else pose_t
        kind = transition["type"]
        p = easing.apply(transition.get("ease") or "smoothstep", raw_p) if transition.get("ease") else easing.smoothstep(raw_p)
        if any(self.timeline.scenes[i].environment["asset"] == COMPOSITION_ASSET for i in (a, b)):
            self._sacred_transition(a, b, t, p, kind, pose_t)
            return
        camera_a = self._camera_state(a, t)
        camera_b = self._camera_state(b, t)
        shared = set(self._shared_ids(a, b))
        canvas = self.canvas

        if kind == "fade":
            self._draw_environment(a, camera_a, 1.0)
            self._draw_entities(a, t, camera_a, 1.0, shared, pose_t)
            self._draw_environment(b, camera_b, p)
            self._draw_entities(b, t, camera_b, p, shared, pose_t)
        elif kind == "dip":
            if p < 0.5:
                alpha = 1.0 - p * 2.0
                self._draw_environment(a, camera_a, alpha)
                self._draw_entities(a, t, camera_a, alpha, shared, pose_t)
            else:
                alpha = (p - 0.5) * 2.0
                self._draw_environment(b, camera_b, alpha)
                self._draw_entities(b, t, camera_b, alpha, shared, pose_t)
        elif kind in ("wipe_left", "wipe_right"):
            self._draw_environment(a, camera_a, 1.0)
            self._draw_entities(a, t, camera_a, 1.0, shared, pose_t)
            edge = p * self.width if kind == "wipe_right" else (1.0 - p) * self.width
            clip, line = self._wipe_path(kind, edge)
            canvas.save()
            canvas.clipPath(clip)
            self._draw_environment(b, camera_b, 1.0)
            self._draw_entities(b, t, camera_b, 1.0, shared, pose_t)
            canvas.restore()
            canvas.drawPath(line, self._paint("ink", 2.4 * self.layout.stroke_scale, "stroke", 1.0))
        elif kind in ("push_left", "push_right"):
            direction = -1.0 if kind == "push_left" else 1.0
            canvas.save()
            canvas.translate(direction * p * self.width, 0)
            self._draw_environment(a, camera_a, 1.0)
            self._draw_entities(a, t, camera_a, 1.0, shared, pose_t)
            canvas.restore()
            canvas.save()
            canvas.translate(-direction * (1.0 - p) * self.width, 0)
            self._draw_environment(b, camera_b, 1.0)
            self._draw_entities(b, t, camera_b, 1.0, shared, pose_t)
            canvas.restore()
        elif kind == "iris":
            self._draw_environment(a, camera_a, 1.0)
            self._draw_entities(a, t, camera_a, 1.0, shared, pose_t)
            cx, cy = self._iris_center(b, t, transition)
            radius = p * math.hypot(self.width, self.height) * 0.55
            oval = skia.Path()
            oval.addOval(skia.Rect.MakeLTRB(cx - radius, cy - radius, cx + radius, cy + radius))
            canvas.save()
            canvas.clipPath(oval)
            self._draw_environment(b, camera_b, 1.0)
            self._draw_entities(b, t, camera_b, 1.0, shared, pose_t)
            canvas.restore()
            if 0.0 < radius < math.hypot(self.width, self.height):
                canvas.drawCircle(cx, cy, radius, self._paint("ink", 2.4 * self.layout.stroke_scale, "stroke", 1.0))
        else:  # match_cut: the environment changes while persistent entities stay fixed
            index, camera = (a, camera_a) if p < 0.5 else (b, camera_b)
            self._draw_environment(index, camera, 1.0)
            self._draw_entities(index, t, camera, 1.0, shared, pose_t)

        self._draw_shared(a, b, t, p, self._blend_camera(camera_a, camera_b, p), pose_t)

    def _draw_scene(self, index: int, t: float, alpha: float, pose_t: float | None = None) -> None:
        pose_t = t if pose_t is None else pose_t
        if self.timeline.scenes[index].environment["asset"] == COMPOSITION_ASSET:
            self._sacred_scene(index, t, alpha)
            return
        canvas = self.canvas
        state = self._camera_state(index, t)
        layered = alpha < 0.999
        if layered:
            canvas.saveLayerAlpha(None, _alpha8(alpha))
            canvas.clear(self.bg)
        canvas.save()
        for picture, parallax in self._env_layers(index):
            canvas.save()
            canvas.concat(_mat(cam.camera_matrix(state, self.layout, parallax)))
            canvas.drawPicture(picture)
            canvas.restore()
        canvas.concat(_mat(cam.camera_matrix(state, self.layout, 1.0)))
        for node in self._nodes(index, pose_t):
            self._draw_node(node)
        canvas.restore()
        if layered:
            canvas.restore()

    # ------------------------------------------------------------------ sacred compositions
    def _caption_scrim(self):
        _, top, _, bottom = self.layout.subtitle_area
        color = "#0E1219"
        alpha = self.style.sacred.caption_scrim
        ramp_start = max(0.0, top - 0.085)
        offsets = [0.0, (top - ramp_start) / (1 - ramp_start), (bottom - ramp_start) / (1 - ramp_start), 1.0]
        shader = skia.GradientShader.MakeLinear(
            [(0, ramp_start * self.height), (0, self.height)],
            [_color(color, 0), _color(color, alpha), _color(color, alpha), _color(color, 0.49)], offsets)
        return skia.Paint(Shader=shader)

    def _sacred_transition(self, a: int, b: int, t: float, progress: float, kind: str, pose_t: float) -> None:
        if kind == "match_cut":
            self._draw_scene(a if progress < 0.5 else b, t, 1.0, pose_t)
            return
        canvas = self.canvas
        if kind in ("push_left", "push_right"):
            direction = -1 if kind == "push_left" else 1
            for index, fraction in ((a, progress), (b, progress - 1.0)):
                canvas.save()
                canvas.translate(direction * fraction * self.width, 0)
                canvas.clipRect(skia.Rect.MakeWH(self.width, self.height))
                self._draw_scene(index, t, 1.0, pose_t)
                canvas.restore()
            return
        self._draw_scene(a, t, 1.0, pose_t)
        if kind in ("wipe_left", "wipe_right", "iris"):
            canvas.save()
            if kind == "iris":
                focus = (self.timeline.scenes[b].environment.get("params") or {}).get("focus", (0.5, 0.45))
                x, y = self.width * focus[0], self.height * focus[1]
                radius = progress * math.hypot(self.width, self.height)
                clip = skia.Path()
                clip.addCircle(x, y, radius)
            else:
                edge = progress * self.width if kind == "wipe_right" else (1.0 - progress) * self.width
                clip, _ = self._wipe_path(kind, edge)
            canvas.clipPath(clip, doAntiAlias=True)
            self._draw_scene(b, t, 1.0, pose_t)
            canvas.restore()
            return
        self._draw_scene(b, t, progress, pose_t)
        if kind == "dip" and self.style.sacred:
            look = self.style.sacred
            env = self.timeline.scenes[b].environment
            x, y = (env.get("params") or {}).get("focus", (0.5, 0.45))
            strength = 0.31 * math.sin(math.pi * progress) ** 2
            shader = skia.GradientShader.MakeRadial((self.width * x, self.height * y),
                                                    max(self.width, self.height) * 0.74,
                                                    [_color(look.light, strength), _color(look.light, 0.0)])
            self.canvas.drawPaint(skia.Paint(Shader=shader))

    def _sacred_scene(self, index: int, t: float, alpha: float) -> None:
        from ..library.motion import motion_at

        if alpha <= 0.0:
            return
        scene = self.timeline.scenes[index]
        params = scene.environment["params"]
        duration = scene.t1 - scene.t0
        time = max(0.0, min(t - scene.t0, duration))
        state = self._camera_state(index, t)
        canvas = self.canvas
        faded = alpha < 0.999
        if faded:
            canvas.saveLayerAlpha(None, _alpha8(alpha))
        bg = self._sacred_backdrop(tuple(params["focus"]), self.timeline.seed)
        canvas.drawImage(bg, 0, 0)
        unit = min(self.width, self.height)
        for layer in params["layers"]:
            motion = motion_at(layer["motion"], time, duration, layer["seed"], layer["strength"])
            opacity = layer["opacity"] * motion.opacity
            if opacity < 0.004 or motion.reveal <= 0.0:
                continue
            scale = unit * layer["scale"]
            canvas.save()
            canvas.concat(_mat(cam.camera_matrix(state, self.layout, layer["parallax"])))
            canvas.translate(self.width * layer["x"] + motion.dx * unit,
                             self.height * layer["y"] + motion.dy * unit)
            canvas.rotate(layer["rotation"] + motion.rotation)
            canvas.scale(-motion.scale if layer["mirror"] else motion.scale, motion.scale)
            self._draw_sacred_component(layer["component"], layer["seed"], layer["params"],
                                        scale, opacity, motion.reveal)
            canvas.restore()
        canvas.drawPaint(self._sacred_scrim)
        if faded:
            canvas.restore()

    def _sacred_backdrop(self, focus: tuple[float, float], seed: int):
        key = (focus, seed)
        if key in self._sacred_backdrops:
            self._sacred_backdrops.move_to_end(key)
            return self._sacred_backdrops[key]
        w, h = self.width, self.height
        look = self.style.sacred
        surface = skia.Surface(w, h)
        canvas = surface.getCanvas()
        sky = skia.GradientShader.MakeLinear([(0, 0), (0, h)], [_color(color) for color in look.sky], [0, 0.53, 1])
        canvas.drawPaint(skia.Paint(Shader=sky, Dither=True))
        x, y = focus[0] * w, focus[1] * h
        halo = skia.GradientShader.MakeRadial((x, y), max(w, h) * 0.58,
                                              [_color(look.light, 0.56), _color(look.light, 0.14), _color(look.light, 0.)],
                                              [0., 0.47, 1.])
        canvas.drawPaint(skia.Paint(Shader=halo, Dither=True))
        if look.material == "leaded_glass":
            self._glass_window(canvas, focus, seed)
        noise = skia.PerlinNoiseShader.MakeFractalNoise(0.57, 0.71, 2, float(seed % 997), None)
        canvas.drawPaint(skia.Paint(Shader=noise, Alphaf=look.texture, BlendMode=skia.BlendMode.kSoftLight))
        image = surface.makeImageSnapshot()
        self._sacred_backdrops[key] = image
        if len(self._sacred_backdrops) > 2:
            self._sacred_backdrops.popitem(last=False)
        return image

    def _glass_window(self, canvas, focus: tuple[float, float], seed: int) -> None:
        w, h = self.width, self.height
        x, y = focus[0] * w, min(focus[1], 0.41) * h
        panel = skia.Path()
        apex = 0.045 * h
        left, right = 0.105 * w, 0.895 * w
        center = (left + right) / 2
        shoulder = 0.32 * h
        panel.moveTo(left, h * 0.79)
        panel.lineTo(left, shoulder)
        panel.cubicTo(left, 0.18 * h, center - 0.09 * w, 0.14 * h, center, apex)
        panel.cubicTo(center + 0.09 * w, 0.14 * h, right, 0.18 * h, right, shoulder)
        panel.lineTo(right, h * 0.79)
        panel.close()
        canvas.save()
        canvas.clipPath(panel, doAntiAlias=True)
        rng = random.Random(registry.stable_hash(seed, "stained-window"))
        palette = [self.style.color(role) for role in ("ground", "ink_soft", "shade", "accent", "paper")]
        lead = skia.Paint(Color=_color(self.style.color("ink"), 0.6), AntiAlias=True,
                           Style=skia.Paint.kStroke_Style, StrokeWidth=max(0.65, w * 0.0032))
        step = min(w, h) * 0.135
        rows = [
            [(j * step - step + rng.uniform(-0.19, 0.19) * step, i * step + rng.uniform(-0.2, 0.2) * step)
             for j in range(math.ceil(w / step) + 3)]
            for i in range(math.ceil(h / step) + 2)
        ]
        for upper, lower in zip(rows, rows[1:]):
            for j in range(len(upper) - 1):
                for vertices in ((upper[j], upper[j + 1], lower[j]), (upper[j + 1], lower[j + 1], lower[j])):
                    cx = sum(px for px, _ in vertices) / 3
                    cy = sum(py for _, py in vertices) / 3
                    distance = math.hypot(cx - x, (cy - y) * 0.82) / max(w, h)
                    base = rng.choices(palette, weights=(4, 5, 2, 1, 1))[0]
                    corners = [skia.Point(px, py) for px, py in vertices]
                    facet = skia.Path.Polygon(corners, True)
                    colors = [_tint(base, self.style.sacred.light, max(0.0, 0.29 - distance), 0.80),
                              _color(base, 0.54)]
                    positions = [corners[0], corners[2]]
                    shader = skia.GradientShader.MakeLinear(positions, colors)
                    canvas.drawPath(facet, skia.Paint(Shader=shader, AntiAlias=True))
                    canvas.drawPath(facet, lead)
        canvas.restore()
        for role, width, opacity in (("ink", 0.013, 0.88), ("accent", 0.0038, 0.67)):
            pen = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w * width,
                             Color=_color(self.style.color(role), opacity))
            canvas.drawPath(panel, pen)

    def _draw_sacred_component(self, component: str, seed: int, params: dict, scale: float,
                                opacity: float, reveal: float) -> None:
        from ..library.components import COMPONENTS, build_component

        # Assets are painted once at their display size. Continuous camera and motion reuse the raster.
        x0, y0, x1, y1 = COMPONENTS[component].bounds
        size = params.get("size", 1.0)
        width, height = (x1 - x0) * size + 0.14, (y1 - y0) * size + 0.14
        area_limit = math.sqrt(2_800_000 / (width * height))
        raster_scale = max(1, min(round(scale * 1.08), int(area_limit), int(2600 / max(width, height)), 1440))
        key = (component, seed, tuple(sorted(params.items())), raster_scale)
        cached = self._sacred_components.get(key)
        if cached is None:
            display = build_component(component, seed=seed, params=params)
            x0, y0, x1, y1 = display.bounds
            pad = 0.07
            left, top = x0 - pad, -y1 - pad
            sw = math.ceil((x1 - x0 + 2 * pad) * raster_scale)
            sh = math.ceil((y1 - y0 + 2 * pad) * raster_scale)
            surface = skia.Surface(sw, sh)
            art = surface.getCanvas()
            art.clear(skia.ColorTRANSPARENT)
            art.translate(-left * raster_scale, -top * raster_scale)
            art.scale(raster_scale, -raster_scale)
            self._paint_sacred_art(art, display, raster_scale)
            cost = sw * sh * 4
            cached = (surface.makeImageSnapshot(), left, top, cost, display)
            if cost <= COMPONENT_CACHE_BYTES:
                while self._sacred_component_bytes + cost > COMPONENT_CACHE_BYTES:
                    _, entry = self._sacred_components.popitem(last=False)
                    self._sacred_component_bytes -= entry[3]
                self._sacred_components[key] = cached
                self._sacred_component_bytes += cost
        else:
            self._sacred_components.move_to_end(key)
        image, left, top, _, display = cached
        canvas = self.canvas
        if reveal < 0.999:
            canvas.scale(scale, -scale)
            if opacity < 0.999:
                canvas.saveLayerAlpha(skia.Rect.MakeLTRB(*display.bounds), _alpha8(opacity))
            self._paint_sacred_art(canvas, display, scale, reveal)
            if opacity < 0.999:
                canvas.restore()
            return
        ratio = scale / raster_scale
        canvas.scale(ratio, ratio)
        dx, dy = left * raster_scale, top * raster_scale
        canvas.drawImage(image, dx, dy, self._sacred_sampling, skia.Paint(Alphaf=min(opacity, 1.0)))

    def _paint_sacred_art(self, canvas, display: DisplayList, scale: float, reveal: float = 1.0) -> None:
        look = self.style.sacred
        ink = self.style.color("ink")
        trace = self.style.stroke.base * self.layout.stroke_scale / scale
        embossed = {"cut_paper", "leaded_glass"}
        for item in display.items:
            if isinstance(item, Text):
                if reveal > 0.96:
                    self._draw_text(canvas, item, scale, True)
                continue
            if isinstance(item, RadialGlow):
                self._draw_radial(canvas, item, reveal)
                continue
            path = self._path(item.cmds)
            if item.fill is not None:
                base = self.style.color(item.fill)
                opacity = item.alpha * reveal ** 2
                bounds = path.getBounds()
                high, low = (bounds.left(), bounds.bottom()), (bounds.right(), bounds.top())
                broad = bounds.width() > 0.11 and bounds.height() > 0.11 and item.alpha >= 0.55
                if broad and look.paper_shadow:
                    shadow = skia.Paint(AntiAlias=True, Color=_color(ink, look.paper_shadow * opacity),
                                        MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 0.008))
                    canvas.save()
                    canvas.translate(0.012, -0.014)
                    canvas.drawPath(path, shadow)
                    canvas.restore()
                if broad:
                    shader = skia.GradientShader.MakeLinear([high, low],
                        [_tint(base, look.light, look.edge_light, opacity), _color(base, opacity),
                         _tint(base, ink, 0.42, opacity)], [0., 0.42, 1.])
                    canvas.drawPath(path, skia.Paint(AntiAlias=True, Shader=shader, Dither=True))
                    if look.material == "engraved_ink":
                        self._hatch(canvas, path, bounds, trace, reveal)
                    elif look.material in embossed:
                        bevel = skia.GradientShader.MakeLinear([high, low],
                            [_color(look.light, look.edge_light * 0.73 * reveal), _color(look.light, 0.0)])
                        canvas.drawPath(path, skia.Paint(AntiAlias=True, Shader=bevel,
                            Style=skia.Paint.kStroke_Style, StrokeWidth=max(trace * 0.64, 0.0018)))
                else:
                    canvas.drawPath(path, self._paint(item.fill, 0, "fill", opacity))
            if item.stroke is not None:
                canvas.drawPath(path if reveal >= 1.0 else self._trim(path, reveal),
                                self._paint(item.stroke, item.width * trace, "stroke", item.alpha, item.cap, item.dash))

    def _hatch(self, canvas, path, bounds, trace: float, reveal: float) -> None:
        pen = skia.Paint(AntiAlias=True, Color=_color(self.style.color("ink"), 0.25 * reveal),
                         Style=skia.Paint.kStroke_Style, StrokeWidth=max(0.0008, trace * 0.47))
        lines = skia.Path()
        x = bounds.left() - bounds.height() * 0.61
        spacing = max(0.022, trace * 3.5)
        while x < bounds.right():
            lines.moveTo(x, bounds.top())
            lines.lineTo(x + bounds.height() * 0.61, bounds.bottom())
            x += spacing
        canvas.save()
        canvas.clipPath(path, doAntiAlias=True)
        canvas.drawPath(lines, pen)
        canvas.restore()

    def _draw_radial(self, canvas, item: RadialGlow, alpha: float) -> None:
        color = self.style.color(item.role)
        shader = skia.GradientShader.MakeRadial((0., 0.), 1.0,
            [_color(color, item.alpha * alpha), _color(color, item.alpha * alpha * 0.28), _color(color, 0.0)],
            [0.0, .48, 1.0])
        canvas.save()
        canvas.translate(item.x, item.y)
        canvas.scale(item.rx, item.ry)
        canvas.drawCircle(0, 0, 1, skia.Paint(AntiAlias=True, Dither=True, Shader=shader))
        canvas.restore()

    # ------------------------------------------------------------------ environments & overlay
    def _env_layers(self, index: int) -> list:
        env = self.timeline.scenes[index].environment
        key = (env["asset"], repr(sorted((env.get("params") or {}).items())))
        if key in self._env:
            return self._env[key]
        layers = registry.build_environment(env["asset"], env.get("params"), width=self.width, height=self.height,
                                            unit=self.layout.unit, stroke_scale=self.layout.stroke_scale,
                                            area=self.layout.area, seed=self.timeline.seed)
        out = []
        for layer in layers:
            recorder = skia.PictureRecorder()
            canvas = recorder.beginRecording(skia.Rect.MakeLTRB(-2 * self.width, -self.height, 3 * self.width, 3 * self.height))
            self._draw_display(canvas, layer.display, 1.0, 1.0)
            out.append((recorder.finishRecordingAsPicture(), layer.parallax))
        self._env[key] = out
        return out

    def _build_overlay(self):
        st = self.style
        if st.texture.paper_grain <= 0 and st.texture.vignette <= 0:
            return None
        h, w = self.height, self.width
        alpha = np.zeros((h, w), dtype=np.float32)
        if st.texture.vignette > 0:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            r = np.sqrt(((xx - w / 2) / (w * 0.72)) ** 2 + ((yy - h / 2) / (h * 0.72)) ** 2)
            alpha += np.clip((r - 0.55) / 0.6, 0.0, 1.0) ** 2 * st.texture.vignette
        if st.texture.paper_grain > 0:
            tile = np.random.default_rng(7).random((256, 256)).astype(np.float32)
            alpha += np.tile(tile, (h // 256 + 1, w // 256 + 1))[:h, :w] * st.texture.paper_grain * 0.6
        alpha = np.clip(alpha, 0.0, 0.85)
        tint = np.array([int(st.color("bg")[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32) * 0.5
        out = np.zeros((h, w, 4), dtype=np.uint8)
        out[..., 0] = (tint[2] * alpha).astype(np.uint8)   # premultiplied BGRA
        out[..., 1] = (tint[1] * alpha).astype(np.uint8)
        out[..., 2] = (tint[0] * alpha).astype(np.uint8)
        out[..., 3] = (alpha * 255).astype(np.uint8)
        # Image.fromarray(copy=True) owns its pixels. Image.MakeRasterData(Data.MakeWithCopy(...)) read freed
        # memory in skia-python 144 and tinted whole frames with garbage once the heap was reused.
        return skia.Image.fromarray(out, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType, copy=True)

    def _draw_overlay(self) -> None:
        if self._overlay is not None:
            self.canvas.resetMatrix()
            self.canvas.drawImage(self._overlay, 0, 0)

    # ------------------------------------------------------------------ nodes
    def _draw_node(self, node: RenderNode) -> None:
        canvas = self.canvas
        if node.shadow is not None:
            cx, cy, rx, ry, a = node.shadow
            if a > 0.004:
                canvas.drawOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry),
                                skia.Paint(AntiAlias=True, Color=_color(self.style.color("ink"), a)))
        for item in node.behind:
            self._draw_node(item)
        canvas.save()
        canvas.concat(_mat(node.matrix))
        faded = node.alpha < 0.999
        if faded:
            canvas.saveLayerAlpha(None, _alpha8(node.alpha))
        if node.kind == "character":
            self._draw_display(canvas, node.display, math.hypot(node.matrix[2], node.matrix[3]), 1.0)
        else:
            self._draw_object(node)
        if faded:
            canvas.restore()
        canvas.restore()
        for item in node.front:
            self._draw_node(item)

    def _draw_object(self, node: RenderNode) -> None:
        key = (node.asset, repr(sorted(node.params.items())), node.label, node.seed_key, round(self.layout.unit, 2))
        entry = self._pictures.get(key)
        if entry is None:
            display = registry.build_object(node.asset, node.params, node.label, node.seed_key)
            shapes = DisplayList(display.space, [i for i in display.items if not isinstance(i, Text)], display.bounds)
            texts = [i for i in display.items if isinstance(i, Text)]
            recorder = skia.PictureRecorder()
            x0, y0, x1, y1 = display.bounds
            rec = recorder.beginRecording(skia.Rect.MakeLTRB(x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3))
            self._draw_display(rec, shapes, self.layout.unit, 1.0)   # y-up body units, flipped by the node matrix
            entry = (recorder.finishRecordingAsPicture(), shapes, texts)
            self._pictures[key] = entry
        picture, shapes, texts = entry
        if node.draw >= 0.999:
            self.canvas.drawPicture(picture)
        elif node.draw > 0.0:
            self._draw_display(self.canvas, shapes, self.layout.unit, node.draw)
        if node.draw >= 0.999:
            for text in texts:  # live, so the mirror state of the final matrix is known and glyphs stay readable
                self._draw_text(self.canvas, text, self.layout.unit, True)

    # ------------------------------------------------------------------ display lists
    def _paint(self, role: str, width: float, style: str, alpha: float, cap: str = "round", dash=None):
        # Nearby values must not share whichever paint happened to warm a sacred cache first.
        dimensions = (width, alpha) if self.style.sacred else (round(width, 4), round(alpha, 3))
        key = (role, style, cap, dash, *dimensions)
        paint = self._paints.get(key)
        if paint is None:
            paint = skia.Paint(AntiAlias=True, Color=_color(self.style.color(role), alpha))
            if style == "stroke":
                paint.setStyle(skia.Paint.kStroke_Style)
                paint.setStrokeWidth(width)
                paint.setStrokeCap(skia.Paint.kRound_Cap if cap == "round" else skia.Paint.kButt_Cap)
                paint.setStrokeJoin(skia.Paint.kRound_Join)
                if dash:
                    paint.setPathEffect(skia.DashPathEffect.Make(list(dash), 0.0))
            self._paints[key] = paint
        return paint

    def _path(self, cmds) -> "skia.Path":
        cached = self._paths.get(id(cmds))
        if cached is not None and cached[0] is cmds:
            return cached[1]
        path = skia.Path()
        for c in cmds:
            op = c[0]
            if op == "M":
                path.moveTo(c[1], c[2])
            elif op == "L":
                path.lineTo(c[1], c[2])
            elif op == "Q":
                path.quadTo(c[1], c[2], c[3], c[4])
            elif op == "C":
                path.cubicTo(c[1], c[2], c[3], c[4], c[5], c[6])
            elif op == "Z":
                path.close()
        self._paths[id(cmds)] = (cmds, path)
        return path

    def _draw_display(self, canvas, display: DisplayList, scale: float, progress: float) -> None:
        """Draw ``display``. ``scale`` is px per display unit (1.0 for pixel-space lists); stroke widths are
        divided by it so lines keep a constant pixel width under the caller's matrix."""
        base = self.style.stroke.base * self.layout.stroke_scale
        for item in display.items:
            if isinstance(item, Text):
                self._draw_text(canvas, item, scale, display.space == registry.SPACE_BODY)
                continue
            if isinstance(item, RadialGlow):
                self._draw_radial(canvas, item, progress)
                continue
            path = self._path(item.cmds)
            if item.fill is not None:
                canvas.drawPath(path, self._paint(item.fill, 0, "fill", item.alpha * (1.0 if progress >= 1.0 else progress ** 2)))
            if item.stroke is not None:
                paint = self._paint(item.stroke, item.width * base / scale, "stroke", item.alpha, item.cap, item.dash)
                canvas.drawPath(path if progress >= 1.0 else self._trim(path, progress), paint)

    @staticmethod
    def _trim(path: "skia.Path", progress: float) -> "skia.Path":
        measure = skia.PathMeasure(path, False)
        out = skia.Path()
        while True:
            length = measure.getLength()
            if length > 0:
                measure.getSegment(0.0, length * max(progress, 0.0), out, True)
            if not measure.nextContour():
                break
        return out

    def _draw_text(self, canvas, item: Text, scale: float, body: bool) -> None:
        size_px = item.size * scale
        key = (size_px if self.style.sacred else round(size_px, 2), item.italic)
        font = self._fonts.get(key)
        if font is None:
            style = skia.FontStyle.Italic() if item.italic else skia.FontStyle.Normal()
            typeface = skia.Typeface.MakeFromName("DejaVu Serif", style) or skia.Typeface.MakeDefault()
            font = skia.Font(typeface, size_px)
            self._fonts[key] = font
        dx = {"center": -font.measureText(item.text) / 2.0, "left": 0.0, "right": -font.measureText(item.text)}[item.align]
        paint = skia.Paint(AntiAlias=True, Color=_color(self.style.color(item.role), item.alpha))
        canvas.save()
        if body:
            m = canvas.getTotalMatrix()
            mirrored = m.getScaleX() * m.getScaleY() - m.getSkewX() * m.getSkewY() > 0
            canvas.translate(item.x, item.y)
            canvas.scale((-1.0 if mirrored else 1.0) / scale, -1.0 / scale)  # upright, un-mirrored glyphs
        else:
            canvas.translate(item.x, item.y)
        canvas.drawString(item.text, dx, 0.0, font, paint)
        canvas.restore()
