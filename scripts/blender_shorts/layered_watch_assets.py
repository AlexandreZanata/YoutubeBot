"""Separate the reference engraving into registered, editable 2D assets."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import cv2
import numpy as np

from layered_watch_sky import split_sky
from seated_weather_forest import PINES


W, H = 1672, 941


def outline(shape: list[tuple[int, int]]) -> np.ndarray:
    mask = np.zeros((H, W), dtype=np.uint8)
    cv2.fillPoly(mask, [np.asarray(shape, np.int32)], 1)
    return mask.astype(bool)


def matte(directory: Path, name: str) -> np.ndarray:
    pixels = cv2.imread(str(directory / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
    if pixels is None or pixels.shape != (H, W):
        raise ValueError(f"invalid reference-sized matte: {name}")
    return pixels > 127


def fill_hidden(source: np.ndarray, covered: np.ndarray) -> np.ndarray:
    if not covered.any():
        return source
    if np.count_nonzero(covered) < 26_000:
        return cv2.inpaint(source, covered.astype(np.uint8), 5, cv2.INPAINT_TELEA)
    # Patch large occlusions at two scales. The unoccluded reference pixels stay intact.
    size = (W // 4, H // 4)
    reduced = cv2.resize(source, size, interpolation=cv2.INTER_AREA)
    low_mask = cv2.resize(covered.astype(np.float32), size, interpolation=cv2.INTER_AREA)
    filled = cv2.inpaint(reduced, (low_mask > .03).astype(np.uint8), 4, cv2.INPAINT_TELEA)
    large = cv2.resize(filled, (W, H), interpolation=cv2.INTER_CUBIC)
    detail = source.astype(np.float32) - cv2.GaussianBlur(source.astype(np.float32), (0, 0), 1.2)
    # Sample a quiet patch of the engraving for continuous grain in normally hidden areas.
    grain = detail[48:144, 710:838]
    grain = np.tile(grain, (H // grain.shape[0] + 1, W // grain.shape[1] + 1, 1))[:H, :W]
    result = source.copy()
    result[covered] = np.rint(np.clip(large.astype(np.float32) + grain * .46, 0, 255))[covered].astype(np.uint8)
    return result


def recover_overlay(base: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Recover a straight-alpha sprite that reproduces the target over the base."""
    background = base.astype(np.float32)
    delta = target.astype(np.float32) - background
    needed = np.where(delta >= 0, delta / np.maximum(255 - background, 1),
                      -delta / np.maximum(background, 1))
    alpha = np.ceil(np.clip(needed.max(axis=2), 0, 1) * 255).astype(np.uint8)
    recovered = background + delta * (255 / np.maximum(alpha[..., None].astype(np.float32), 1))
    return np.dstack((np.rint(np.clip(recovered, 0, 255)).astype(np.uint8), alpha))


def foreground_mattes() -> dict[str, np.ndarray]:
    ground = outline([
        (0, 500), (99, 497), (189, 504), (268, 511), (411, 535), (544, 546), (590, 568),
        (622, 573), (653, 593), (681, 594), (706, 613), (740, 620), (758, 627), (786, 640),
        (820, 633), (849, 652), (881, 662), (915, 669), (949, 671), (974, 684), (1014, 686),
        (1052, 698), (1093, 712), (1135, 721), (1184, 733), (1221, 737), (1248, 754),
        (1277, 762), (1320, 788), (1368, 801), (1420, 818), (1473, 811), (1525, 828),
        (1574, 851), (1618, 874), (1672, 884), (1672, 941), (0, 941),
    ])
    rocks = outline([
        (951, 840), (959, 823), (976, 813), (1000, 804), (1022, 795), (1047, 789),
        (1061, 784), (1080, 786), (1099, 790), (1116, 800), (1121, 814), (1109, 823),
        (1085, 838), (1067, 844), (1054, 854), (1030, 862), (1009, 860), (987, 851),
    ]) | outline([
        (1061, 818), (1068, 797), (1079, 785), (1106, 780), (1121, 768), (1148, 758),
        (1173, 754), (1195, 756), (1205, 768), (1211, 784), (1210, 801), (1196, 812),
        (1168, 818), (1137, 829), (1107, 833), (1084, 824),
    ]) | outline([
        (1138, 760), (1150, 746), (1166, 739), (1190, 732), (1210, 727), (1231, 736),
        (1247, 751), (1246, 774), (1231, 792), (1197, 798), (1166, 785),
    ]) | outline([
        (1187, 932), (1208, 910), (1234, 891), (1261, 874), (1296, 860), (1316, 845),
        (1340, 841), (1370, 828), (1399, 824), (1421, 817), (1432, 821), (1461, 808),
        (1481, 810), (1504, 827), (1521, 852), (1529, 878), (1556, 890), (1577, 899),
        (1597, 921), (1617, 941), (1191, 941),
    ]) | outline([
        (795, 930), (814, 915), (846, 902), (865, 897), (888, 891), (905, 893),
        (928, 891), (942, 895), (962, 907), (980, 921), (989, 941), (789, 941),
    ])
    hearth = outline([
        (651, 818), (654, 799), (679, 788), (690, 773), (707, 771), (721, 766),
        (742, 773), (760, 779), (784, 775), (805, 770), (823, 762), (846, 759),
        (860, 762), (872, 763), (887, 775), (906, 788), (915, 808), (906, 820),
        (882, 826), (853, 833), (779, 838), (740, 838), (722, 832), (698, 838), (672, 828),
    ])
    # The narrow dark uprights are the exposed grass between the rock and the valley.
    grass_area = outline([
        (1362, 819), (1383, 758), (1410, 711), (1438, 718), (1451, 747), (1496, 769),
        (1524, 742), (1541, 706), (1567, 727), (1597, 774), (1640, 769), (1672, 755),
        (1672, 897), (1612, 890), (1515, 849), (1460, 834), (1384, 840),
    ])
    return {"ground": ground, "rocks": rocks, "campfire-stones": hearth, "grass-area": grass_area}


def mist_regions() -> tuple[np.ndarray, np.ndarray]:
    x, y = np.meshgrid(np.arange(W, dtype=np.float32) / W, np.arange(H, dtype=np.float32) / H)
    paths = (
        ([(.54, .492), (.64, .495), (.75, .458), (.84, .435), (.94, .420), (1, .426)], .030, .16),
        ([(.57, .532), (.67, .595), (.76, .615), (.84, .567), (.93, .529), (1, .493)], .041, .21),
    )
    regions = []
    for points, thickness, strength in paths:
        xx, yy = zip(*points)
        center = np.interp(x[0], xx, yy)[None, :]
        side = np.clip((x - xx[0]) / .14, 0, 1) * np.clip((1.0 - x) / .036, 0, 1)
        strength_mask = np.exp(-((y - center) / thickness) ** 2) * side * strength
        regions.append(strength_mask.astype(np.float32))
    return tuple(regions)


def divide_pines(mask: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
    # Include the original crowns from the scenic matte, grouped around the eight tips.
    ys, xs = np.indices((H, W), dtype=np.float32)
    regions = []
    for pine in PINES:
        top_x, top_y = pine.tip[0] * W / 1920, pine.tip[1] * H / 1080
        root_x, root_y = pine.trunk[0] * W / 1920, pine.trunk[1] * H / 1080
        rise = np.clip((ys - top_y) / (root_y - top_y), 0.0, 1.0)
        width = (4 + pine.half_width * W / 1920 * rise ** .80)
        dx = np.abs(xs - (top_x + (root_x - top_x) * rise))
        regions.append(mask & (ys >= top_y - 5) & (ys <= root_y) & (dx <= width))
    union = np.logical_or.reduce(regions)
    return regions, mask & ~union


def build(source_path: Path, mattes: Path, output: Path) -> None:
    source = cv2.imread(str(source_path), cv2.IMREAD_COLOR)
    if source is None or source.shape != (H, W, 3):
        raise ValueError("use the original 1672×941 engraving")
    output.mkdir(parents=True, exist_ok=False)
    (output / "layers").mkdir()
    foreground = foreground_mattes()
    grass_area = foreground.pop("grass-area")
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    close_ink = gray.astype(np.float32) < cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 4.5) - 11
    foreground["grass"] = grass_area & close_ink
    masks = {name: matte(mattes, name) for name in (
        "mountains", "distant-forest", "spire", "castle", "valley-pines", "cape", "knight", "twig",
    )}
    masks.update(foreground)
    pine_regions, masks["valley-pines"] = divide_pines(masks["valley-pines"])
    for i, region in enumerate(pine_regions, 1):
        masks[f"pine-{i:02d}"] = region
    pine_names = [f"pine-{i:02d}" for i in range(1, len(pine_regions) + 1)]
    scenic = ["mountains", "distant-forest", "spire", "castle"]
    near = ["valley-pines", *pine_names, "ground", "campfire-stones", "rocks", "grass", "cape", "knight", "twig"]
    land_cover = np.logical_or.reduce([masks[k] for k in (*scenic, *near)])
    if (mattes / "horizon.png").exists():
        extra = matte(mattes, "horizon") & ~land_cover
        if extra.any():
            masks["ridge-continuation"] = extra
            scenic.insert(0, "ridge-continuation")
            land_cover |= extra
    # Backfill the moving individual pines using the continuations of their lower planes.
    pine_cover = np.logical_or.reduce(pine_regions)
    masks["distant-forest"] |= cv2.dilate(pine_cover.astype(np.uint8), np.ones((17, 17), np.uint8)).astype(bool)
    masks["ground"] |= masks["campfire-stones"] | masks["rocks"] | masks["grass"]
    land_cover |= masks["distant-forest"] | masks["ground"]

    b, g, r = source.astype(np.int16).transpose(2, 0, 1)
    fire_zone = outline([(755, 794), (746, 767), (760, 720), (768, 693), (795, 669),
                         (846, 637), (863, 666), (840, 712), (842, 754), (816, 795)])
    fire = fire_zone & (r - b > 15) & (r > 112) & ~masks["twig"]
    if not fire.any():
        raise ValueError("the flame matte did not find any warm flame pixels")
    clean = fill_hidden(source, fire)
    flame_layer = recover_overlay(clean, source)
    y, x = np.indices((H, W), dtype=np.float32)
    smoke_path = np.interp(y[:, 0], [600, 651, 699, 734, 773], [886, 857, 820, 816, 795])[:, None]
    smoke_alpha = .13 * np.exp(-((x - smoke_path) / 20) ** 2)
    smoke_alpha *= np.clip((y - 607) / 60, 0, 1) * np.clip((775 - y) / 31, 0, 1) * ~fire
    smoke_alpha[smoke_alpha < .008] = 0
    behind_smoke = np.rint(clean.astype(np.float32) * (1.0 - smoke_alpha[..., None])).astype(np.uint8)
    smoke_layer = recover_overlay(behind_smoke, clean)

    sky_layers = split_sky(source, land_cover)
    distant_only = land_cover & ~np.logical_or.reduce([masks[k] for k in near + ["castle", "spire"]])
    mist_alpha = [f * distant_only for f in mist_regions()]
    haze_base = np.rint(behind_smoke.astype(np.float32) * (1.0 - np.add(*mist_alpha)[..., None])).astype(np.uint8)
    haze_middle = np.rint(behind_smoke.astype(np.float32) * (1.0 - mist_alpha[1][..., None])).astype(np.uint8)
    mist_a = recover_overlay(haze_base, haze_middle)
    mist_b = recover_overlay(haze_middle, behind_smoke)

    manifest = {"width": W, "height": H, "fps": 30, "duration_seconds": 120, "layers": []}

    def add(name: str, rgba: np.ndarray, motion: str = "hold", pivot: tuple[float, float] | None = None) -> None:
        bbox = cv2.boundingRect(rgba[..., 3])
        x, y, width, height = bbox
        if width <= 0 or height <= 0:
            # Tiny details can be fully covered by nearer layers in this composition.
            return
        left, top, right, bottom = max(0, x - 2), max(0, y - 2), min(W, x + width + 2), min(H, y + height + 2)
        path = f"layers/{name}.png"
        cv2.imwrite(str(output / path), rgba[top:bottom, left:right])
        manifest["layers"].append({
            "id": name, "path": path, "motion": motion, "x": left, "y": top,
            "width": right - left, "height": bottom - top,
            "pivot": list(pivot or ((x + width / 2), (y + height / 2))),
        })

    for name, sprite in sky_layers:
        if name == "sky-base":
            sprite = np.dstack((fill_hidden(sprite[..., :3], masks["cape"] | masks["knight"]), sprite[..., 3]))
        add(name, sprite, "cloud" if "cloud" in name else "hold")
    order = scenic + near
    for index, name in enumerate(order):
        if name == "valley-pines":
            add("high-valley-mist", mist_a, "mist")
            add("low-valley-mist", mist_b, "mist")
        coverage = masks[name]
        if not coverage.any():
            continue
        obscured = np.logical_or.reduce([masks[key] for key in order[index + 1:]], initial=False, axis=0)
        pixels = fill_hidden(haze_base, coverage & obscured)
        if name in pine_names:
            pine = PINES[pine_names.index(name)]
            pivot = pine.trunk[0] * W / 1920, pine.trunk[1] * H / 1080
            add(name, np.dstack((pixels, coverage.astype(np.uint8) * 255)), "pine", pivot)
        else:
            add(name, np.dstack((pixels, coverage.astype(np.uint8) * 255)))
    add("smoke", smoke_layer, "smoke", (790, 782))
    add("flame-and-light", flame_layer, "flame", (785, 790))
    ember = np.zeros((H, W, 4), dtype=np.uint8)
    yy, xx = np.indices((11, 11), dtype=np.float32)
    ember[768:779, 780:791, :3] = (68, 173, 246)
    ember[768:779, 780:791, 3] = np.rint(235 * np.exp(-((xx - 5) ** 2 + (yy - 5) ** 2) / 3.7)).astype(np.uint8)
    add("embers", ember, "ember", (785, 773))
    (output / "scene.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(source_path, output / "reference.png")
    print(f"Built {len(manifest['layers'])} editable layers in {output}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--mattes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.reference, args.mattes, args.output)


if __name__ == "__main__":
    main()
