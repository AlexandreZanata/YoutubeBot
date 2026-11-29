"""Advect the engraved sky over an immobile mountain and seated watchman."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np


# The upper silhouette of the spire and distant ranges on the locked 1672×941 artwork.
# The render matte remains on the sky side of this trace, including over the gaps.
_SKYLINE = (
    (0, 331), (560, 315), (573, 305), (585, 296), (598, 294), (610, 279), (622, 281),
    (630, 291), (636, 307), (644, 316), (652, 327), (675, 339), (704, 338),
    (725, 339), (749, 338), (771, 329), (791, 321), (804, 313), (824, 309),
    (840, 303), (853, 307), (868, 296), (883, 288), (897, 302), (908, 308),
    (930, 304), (950, 293), (967, 307), (982, 299), (996, 297), (1006, 304),
    (1024, 284), (1041, 283), (1058, 277), (1076, 274), (1088, 285), (1101, 279),
    (1117, 277), (1133, 267), (1148, 257), (1162, 250), (1176, 242), (1190, 236),
    (1204, 230), (1217, 215), (1231, 205), (1244, 218), (1260, 217), (1276, 204),
    (1294, 214), (1309, 224), (1324, 218), (1340, 211), (1351, 219), (1368, 235),
    (1385, 242), (1403, 252), (1422, 260), (1440, 261), (1462, 266), (1486, 263),
    (1502, 271), (1518, 275), (1540, 261), (1555, 251), (1572, 260), (1589, 267),
    (1607, 274), (1627, 274), (1652, 282), (1672, 287),
)


@dataclass(frozen=True)
class Transport:
    """One moving spatial-frequency band, in normalized sky coordinates."""

    travel: float
    pitch: float
    turbulence: float
    renew_from: float
    renew_for: float
    opacity: float
    pattern: float


_BODY = Transport(.282, .038, .0130, .558, .350, .93, .16)
_RELIEF = Transport(.418, .026, .0085, .650, .291, .72, 2.57)


def _float(values):
    return np.asarray(values, dtype=np.float32)


def _skyline(width, height, columns):
    x, y = np.asarray(_SKYLINE, dtype=np.float64).T
    return np.interp(columns / width, x / 1672.0, y / 941.0).astype(np.float32) * height


def _ease(value):
    fraction = np.clip(value, 0, 1)
    return fraction * fraction * (3.0 - 2.0 * fraction)


def _clean_strip(plate, width, height, crop, left):
    """Continue ink texture across the concealed side of the mountain contour."""
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
    reduced = cv2.resize(gray, (width, height), interpolation=cv2.INTER_AREA)
    x, y = np.meshgrid(_float(np.arange(left, width)), _float(np.arange(crop)))
    boundary = _skyline(width, height, x[0])[None, :] - height * .020
    reflected = np.where(y < boundary, y, boundary - .84 * (y - boundary)).astype(np.float32)
    return cv2.remap(reduced, x, reflected, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)


def _prepared_atlas(clean, width, height, pad):
    """Overscan with woven strips of the source clouds beyond both screen edges."""
    crop, visible = clean.shape
    y, x = np.mgrid[:crop, :pad].astype(np.float32)
    u = x / max(1, pad - 1)
    backfilling, rightfilling = [], []
    for offset, bias, scale in ((.15, 1.15, .94), (.34, 3.85, 1.08)):
        twist = height * .025 * np.sin(u * 6.3 + bias) + height * .013 * np.sin(y / height * 17.0)
        from_far = visible * (offset + .66 * u + .036 * np.sin(u * 8.1 + bias))
        far = cv2.remap(clean, from_far, y * scale + twist, cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REFLECT_101)
        backfilling.append(far)
        from_near = visible * (.70 - offset * .8 + .32 * u - .027 * np.sin(u * 8.0 + bias))
        near = cv2.remap(clean, from_near, y / scale + twist * .71, cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REFLECT_101)
        rightfilling.append(near)

    overlap = _ease(x / (width * .087))
    # The nearest sky outside the plate mirrors a short natural boundary. The farther
    # portion uses independent donors, so an identifiable cloud cannot appear as a pair.
    left_margin = pad - 1 - x
    near_left = cv2.remap(clean, left_margin, y - .056 * left_margin, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT_101)
    near_right = cv2.remap(clean, visible - 1 - x, y + .039 * x, cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REFLECT_101)
    blend = _ease(.36 + .36 * np.sin(u * 3.1 + .9) + .22 * np.cos(y / height * 13.2))
    left_donors = backfilling[0] * (1 - blend) + backfilling[1] * blend
    right_donors = rightfilling[0] * blend + rightfilling[1] * (1 - blend)
    return np.ascontiguousarray(np.hstack((near_left * overlap + left_donors * (1 - overlap), clean,
                                            near_right * (1 - overlap) + right_donors * overlap)))


class _MovingInk:
    def __init__(self, texture, x, y, width, height, atlas_left, spec: Transport):
        self.texture = texture
        self.x = x + atlas_left
        self.y = y
        self.spec = spec
        self.origin = cv2.remap(texture, self.x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        height_ratio = y / height
        width_ratio = x / width
        self.horizontal = spec.travel * width * (.82 + .47 * _ease((.34 - height_ratio) / .32))
        self.vertical = self.horizontal * spec.pitch
        cells = math.tau * (1.41 * width_ratio + 2.6 * height_ratio) + spec.pattern
        cross = math.tau * (2.36 * width_ratio - .93 * height_ratio) + spec.pattern * .6
        finer = math.tau * (3.91 * width_ratio - 4.04 * height_ratio) - spec.pattern * .3
        strength = spec.turbulence * width * (.43 + .57 * _ease((.34 - height_ratio) / .22))
        self.drift_x = (np.sin(cells) * strength, np.cos(cells) * strength)
        self.drift_y = (np.sin(cross) * strength * .48, np.cos(cross) * strength * .48)
        self.torsion = (np.sin(finer) * strength * .47, np.cos(finer) * strength * .47)
        self.renew_start = spec.renew_from + .022 * np.sin(cells) + .016 * np.sin(cross + .883)
        self.earliest = spec.renew_from - .039
        self.latest = spec.renew_from + spec.renew_for + .039

    @staticmethod
    def _gust(field, angle):
        sine, cosine = field
        return sine * (math.cos(angle) - 1.0) - cosine * math.sin(angle)

    def _sample(self, time, x, y):
        # Movement through the seam stays in the same direction after the outgoing
        # sheet fades out. Neither the primary nor incoming trajectory reverses.
        return cv2.remap(self.texture, x - self.horizontal * time, y + self.vertical * time,
                         cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    def move(self, phase):
        clock = math.tau * phase
        fold = self._gust(self.torsion, clock * 5)
        x = self.x + self._gust(self.drift_x, clock * 2) + fold
        y = self.y + self._gust(self.drift_y, clock * 3) + fold * .24
        if phase <= self.earliest:
            motion = self._sample(phase, x, y)
        elif phase >= self.latest:
            motion = self._sample(phase - 1.0, x, y)
        else:
            passing = self._sample(phase, x, y)
            arriving = self._sample(phase - 1.0, x, y)
            renewal = _ease((phase - self.renew_start) / self.spec.renew_for)
            motion = passing + (arriving - passing) * renewal
        return (motion - self.origin) * self.spec.opacity


class SkyMotion:
    """Move the sky's engraved cloud mass and relief bands without moving the plate."""

    def __init__(self, plate: np.ndarray):
        if plate.dtype != np.uint8 or plate.ndim != 3 or plate.shape[2] != 3:
            raise ValueError("SkyMotion requires a BGR uint8 plate")
        self.shape = plate.shape
        height, width = plate.shape[:2]
        self.left = int(.33 * width)
        self.bottom = math.ceil(.363 * height)
        full_x = _float(np.arange(self.left, width))[None, :]
        full_y = _float(np.arange(self.bottom))[:, None]
        ridge = _skyline(width, height, full_x[0])[None, :]
        self.matte = (_ease((full_x / width - .340) / .065)
                      * _ease((ridge - full_y - .0105 * height) / (.0385 * height)))

        reduced_width = min(width, 960)
        reduced_height = round(height * reduced_width / width)
        visible_left = round(reduced_width * self.left / width)
        visible_bottom = math.ceil(reduced_height * self.bottom / height)
        cropped_bottom = math.ceil(.446 * reduced_height)
        # The foreground left of the knight can never enter the texture atlas.
        strip_left = int(.306 * reduced_width)
        padding = math.ceil(.55 * reduced_width)
        clean = _clean_strip(plate, reduced_width, reduced_height, cropped_bottom, strip_left)
        atlas = _prepared_atlas(clean, reduced_width, reduced_height, padding)
        broad = cv2.GaussianBlur(atlas, (0, 0), sigmaX=max(.80, reduced_height * .0102))
        dense = cv2.GaussianBlur(atlas, (0, 0), sigmaX=max(.59, reduced_height * .0029))
        x, y = np.meshgrid(_float(np.arange(visible_left, reduced_width)), _float(np.arange(visible_bottom)))
        origin = padding - strip_left
        self.fields = (_MovingInk(broad, x, y, reduced_width, reduced_height, origin, _BODY),
                       _MovingInk(dense - broad, x, y, reduced_width, reduced_height, origin, _RELIEF))

    def apply(self, frame: np.ndarray, phase: float) -> None:
        """Apply the phase in place. Values separated by one cycle give the same sky."""
        if frame.shape != self.shape or frame.dtype != np.uint8:
            raise ValueError("frame must match the original BGR uint8 plate")
        phase %= 1.0
        if phase == 0.0:
            return
        crop = frame[:self.bottom, self.left:]
        change = self.fields[0].move(phase) + self.fields[1].move(phase)
        change = cv2.resize(change, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_LINEAR)
        change *= self.matte
        delta = np.rint(change).astype(np.int16)
        np.copyto(crop, np.clip(crop.astype(np.int16) + delta[..., None], 0, 255), casting="unsafe")
