"""Faceless robed paper puppets: kinds (who), poses (how they stand) and small life."""

import math

from stage import asset, blob, curve, empty, oval, paper, place, rect, rng, stroke


# who: (robe, mantle, head cloth or hair, band or sash, beard, head style, skin, size)
# head styles: cloth (shepherd head cloth), veil (women), hair (bare head), crown, helmet, turban, hood
KINDS = {
    "elder": ("plum", "plum_dark", "linen", "ochre", "beard", "cloth", "skin_dark", 1.04),
    "middle": ("russet", "sage_dark", "camel", "russet_dark", "hair", "cloth", "skin_dark", 1.0),
    "youth": ("camel", "terracotta", "cream", "teal", None, "cloth", "skin", 0.84),
    "fourth": ("teal", "teal_dark", "linen", "ochre", "hair", "cloth", "skin_dark", 0.97),
    "joseph": ("joseph", "joseph_dark", "ochre", "wood_dark", "hair", "cloth", "skin_dark", 1.03),
    "mary": ("mary_blue_dark", "mary_blue", "cream", None, None, "veil", "skin", 0.90),
    "shadow": ("earth_dark", "earth_dark", "earth_dark", None, None, "cloth", "earth_dark", 1.0),
    # the teacher from Nazareth: always faceless, never mocked, usually seen from a little distance
    "jesus": ("white_robe", "crimson", "brown_hair", "crimson_dark", "brown_hair", "hair", "skin", 1.05),
    "peter": ("blue_robe", "brown_robe_dark", "hair", "leather", "hair", "hair", "skin_dark", 1.03),
    "john": ("green_robe", "green_robe_dark", "brown_hair", "ochre", None, "hair", "skin", 0.95),
    "disciple": ("brown_robe", "grey_robe_dark", "camel", "ochre", "hair", "cloth", "skin_dark", 1.0),
    "disciple_b": ("grey_robe", "blue_robe_dark", "linen", "russet_dark", "brown_hair", "cloth", "skin", 0.98),
    "disciple_c": ("yellow_robe", "brown_robe_dark", "hair", "teal", "hair", "hair", "skin_dark", 1.0),
    "woman": ("rose_robe", "rose_robe_dark", "cream", None, None, "veil", "skin", 0.90),
    "woman_b": ("green_robe", "green_robe_dark", "linen", None, None, "veil", "skin_dark", 0.92),
    "widow": ("grey_robe", "grey_robe_dark", "grey_robe", None, None, "veil", "skin", 0.88),
    "child": ("yellow_robe", "terracotta", "brown_hair", "teal", None, "hair", "skin", 0.56),
    "king": ("royal", "crimson", "hair", "temple_gold", "hair", "crown", "skin_dark", 1.06),
    "queen": ("crimson", "royal", "cream", None, None, "crown_veil", "skin", 0.93),
    "priest": ("white_robe", "blue_robe", "white_robe", "temple_gold", "white_hair", "turban", "skin", 1.02),
    "prophet": ("brown_robe", "leather", "brown_robe_dark", "leather", "white_hair", "hood", "skin_dark", 1.02),
    "moses": ("russet", "grey_robe_dark", "linen", "leather", "white_hair", "cloth", "skin_dark", 1.05),
    "soldier": ("roman_red", "crimson_dark", "steel", "leather", None, "helmet", "skin", 1.04),
    "pharisee": ("grey_robe_dark", "white_robe", "white_robe", "blue_robe", "white_hair", "cloth", "skin", 1.0),
    "servant": ("camel", "camel_dark", "linen", None, None, "cloth", "skin_dark", 0.94),
    "rich_man": ("yellow_robe", "royal", "royal_dark", "temple_gold", "hair", "cloth", "skin", 1.02),
    "magus": ("teal", "royal", "temple_gold", "temple_gold", "white_hair", "turban", "skin_dark", 1.03),
    # Goliath or any champion: bronze armour, half as tall again
    "giant": ("brown_robe_dark", "crimson_dark", "bronze", "leather", "hair", "helmet", "skin_dark", 1.5),
    # a body wrapped for burial (Lazarus coming out, the widow's son)
    "wrapped": ("white_robe", "white_robe_shade", "white_robe", None, None, "cloth", "skin", 1.0),
    # Joseph in the coat of many colours
    "dreamer": ("yellow_robe", "royal", "brown_hair", "teal", None, "hair", "skin", 0.92),
    # John the Baptist: camel hair and a leather belt
    "baptist": ("camel_dark", "leather", "brown_hair", "leather", "brown_hair", "hair", "skin_dark", 1.03),
    "david": ("camel", "russet_dark", "brown_hair", "teal", None, "hair", "skin", 0.86),
}
SIZES = {kind: spec[7] for kind, spec in KINDS.items()}

# pose: (robe outline, mantle outline, neck position, head tilt, shoulder, front arm angle, back arm angle)
STAND_ROBE = [(-0.27, 0.0), (0.0, -0.02), (0.25, 0.0), (0.23, 0.5), (0.20, 1.0), (0.17, 1.34), (0.0, 1.44),
              (-0.19, 1.36), (-0.24, 0.9), (-0.28, 0.4)]
STAND_MANTLE = [(-0.30, 1.38), (-0.42, 1.0), (-0.47, 0.5), (-0.42, 0.14), (-0.10, 0.10), (0.02, 0.6),
                (0.10, 1.36), (-0.08, 1.48)]
KNEEL_ROBE = [(-0.34, 0.0), (0.0, -0.02), (0.50, 0.0), (0.52, 0.13), (0.22, 0.24), (0.17, 0.62), (0.15, 0.98),
              (0.0, 1.08), (-0.20, 1.02), (-0.27, 0.5)]
KNEEL_MANTLE = [(-0.30, 1.04), (-0.44, 0.6), (-0.50, 0.10), (-0.16, 0.06), (-0.04, 0.5), (0.07, 1.02), (-0.09, 1.12)]
BOW_ROBE = [(-0.27, 0.0), (0.0, -0.02), (0.25, 0.0), (0.26, 0.5), (0.34, 0.95), (0.46, 1.24), (0.30, 1.36),
            (0.06, 1.26), (-0.14, 0.9), (-0.27, 0.4)]
BOW_MANTLE = [(-0.02, 1.34), (-0.30, 1.05), (-0.44, 0.5), (-0.40, 0.14), (-0.10, 0.10), (0.06, 0.6), (0.30, 1.22), (0.20, 1.38)]
POSES = {
    "stand": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), 0.0, (0.05, 1.30), 0.15, None),
    "walk": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), -0.06, (0.05, 1.30), 0.55, -0.45),
    "praise": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), -0.22, (0.05, 1.30), 2.55, 2.95),
    "point": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), 0.05, (0.05, 1.30), 1.45, None),
    # arm half lifted, palm open: teaching, blessing, calling
    "teach": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), 0.04, (0.05, 1.30), 1.05, 0.35),
    # arm stretched forward and a little down: touching, healing, giving, receiving
    "reach": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), 0.16, (0.05, 1.30), 1.15, None),
    # both arms forward and low, as if cradling or carrying
    "carry": (STAND_ROBE, STAND_MANTLE, (0.0, 1.40), 0.14, (0.05, 1.30), 0.95, 0.85),
    "bow": (BOW_ROBE, BOW_MANTLE, (0.34, 1.26), 0.75, (0.30, 1.14), 0.35, None),
    "sit": ([(-0.40, 0.0), (0.0, -0.02), (0.60, 0.0), (0.64, 0.16), (0.50, 0.40), (0.34, 0.52), (0.16, 0.50),
             (0.13, 0.92), (0.0, 1.02), (-0.22, 0.96), (-0.34, 0.5)],
            [(-0.30, 0.98), (-0.46, 0.6), (-0.52, 0.12), (-0.20, 0.06), (-0.06, 0.5), (0.06, 0.96), (-0.10, 1.06)],
            (-0.02, 0.98), -0.10, (0.03, 0.88), 1.05, None),
    "kneel": (KNEEL_ROBE, KNEEL_MANTLE, (0.0, 1.04), -0.22, (0.05, 0.94), 1.00, 1.20),
    # kneeling with the head bowed and the hands together
    "pray": (KNEEL_ROBE, KNEEL_MANTLE, (0.02, 1.04), 0.42, (0.05, 0.94), 1.25, 1.35),
    "cower": ([(-0.52, 0.0), (0.0, -0.02), (0.56, 0.0), (0.62, 0.22), (0.50, 0.52), (0.22, 0.70), (-0.14, 0.72),
               (-0.42, 0.52), (-0.55, 0.24)],
              [(-0.50, 0.50), (-0.62, 0.20), (-0.56, 0.02), (-0.10, 0.04), (0.10, 0.50), (0.02, 0.76), (-0.28, 0.76)],
              (0.34, 0.56), -0.95, (0.22, 0.60), 2.35, None),
    # face to the ground, arms stretched forward: worship, grief, pleading
    "prostrate": ([(-0.70, 0.0), (0.0, -0.02), (0.62, 0.0), (0.72, 0.12), (0.52, 0.34), (0.10, 0.52), (-0.36, 0.50),
                   (-0.66, 0.30)],
                  [(-0.60, 0.34), (-0.70, 0.12), (-0.56, 0.02), (0.0, 0.04), (0.30, 0.34), (0.06, 0.56), (-0.34, 0.56)],
                  (0.56, 0.30), 1.25, (0.44, 0.34), 1.70, 1.55),
    "lie": ([(-0.95, 0.0), (0.0, -0.02), (0.95, 0.0), (0.99, 0.10), (0.82, 0.24), (0.48, 0.30), (0.22, 0.44),
             (-0.14, 0.38), (-0.50, 0.50), (-0.80, 0.36), (-0.99, 0.14)],
            [(-0.62, 0.02), (-0.58, 0.40), (-0.30, 0.50), (0.0, 0.42), (0.26, 0.50), (0.60, 0.34), (0.88, 0.22),
             (0.94, 0.02)],
            (-0.90, 0.16), 1.25, None, None, None),
}
UPRIGHT = ("stand", "walk", "praise", "point", "teach", "reach", "carry")


STAFF_KINDS = ("elder", "middle", "youth", "fourth", "joseph", "moses", "prophet", "disciple", "magus")


@asset("people", "Faceless robed paper puppet. ``kind`` chooses who it is (clothes, head, size); ``pose`` chooses the body.",
       "Feet, mantle, robe, fold strokes and sash; a head group (cloth, veil, hair, crown, helmet, turban or hood over a plain "
       "face oval, optional beard); one or two arm groups that pivot at the shoulder; staff or spear. No eyes, no mouth, ever.",
       {"standard": False})
def person(name, x, z, depth, scale=1.0, kind="middle", pose="stand", flip=1, staff=None, silhouette=None):
    """About 1.85 units tall when standing (before ``scale`` and the kind's own size)."""
    robe_role, mantle_role, cloth_role, band_role, beard_role, head_style, skin, size = KINDS[kind]
    if silhouette:
        robe_role = mantle_role = cloth_role = skin = silhouette
        band_role = beard_role = None
        if head_style in ("crown", "crown_veil", "helmet", "turban"):
            head_style = "cloth"
    if staff is None:
        staff = kind in STAFF_KINDS or kind in ("soldier", "giant")
    robe, mantle, neck, tilt, shoulder, front, back = POSES[pose]
    root = empty(name, x, z, depth, scale * size)
    root.scale.x *= flip
    parts = {"root": root, "pose": pose, "kind": kind}
    if pose not in ("lie", "prostrate"):
        paper(name + " feet", [oval(-0.10, 0.02, 0.10, 0.04, steps=10), oval(0.13, 0.02, 0.11, 0.04, steps=10)],
              -0.02, silhouette or "hair", 0.02, parent=root)
    # asleep, the cloak is a blanket drawn over the sleeper
    parts["mantle"] = paper(name + " mantle", [blob(mantle)], 0.045 if pose == "lie" else 0.0, mantle_role, 0.035,
                            parent=root)
    if back is not None and shoulder:
        parts["arm_back"] = _arm(name + " back arm", root, (shoulder[0] - 0.10, shoulder[1]), 0.015, robe_role,
                                 skin, back)
    parts["robe"] = paper(name + " robe", [blob(robe)], 0.03, robe_role, 0.04, parent=root)
    veiled = head_style in ("veil", "crown_veil")
    if pose in UPRIGHT + ("kneel", "pray") and not silhouette:
        zz = neck[1] - 0.44
        folds = [stroke(curve([(-0.10, zz), (-0.13, zz * 0.5), (-0.14, 0.06)]), 0.014),
                 stroke(curve([(0.07, zz), (0.10, zz * 0.5), (0.12, 0.06)]), 0.014)]
        paper(name + " folds", folds, 0.045, mantle_role, 0.006, parent=root)
        if band_role:
            paper(name + " sash", [stroke(curve([(-0.24, zz + 0.03), (0.0, zz - 0.01), (0.21, zz + 0.04)]), 0.07)],
                  0.05, band_role, 0.02, parent=root)
        if kind in ("soldier", "giant"):
            plate = blob([(-0.21, zz - 0.02), (0.20, zz - 0.02), (0.19, neck[1] - 0.06), (0.0, neck[1] + 0.02),
                          (-0.20, neck[1] - 0.05)], 4)
            paper(name + " cuirass", [plate], 0.055, "steel" if kind == "soldier" else "bronze", 0.03, parent=root)
            strips = [rect(-0.2 + k * 0.105, zz - 0.26, -0.12 + k * 0.105, zz - 0.02) for k in range(4)]
            paper(name + " straps", strips, 0.056, "leather", 0.012, parent=root)
        if kind == "dreamer":
            stripes = [stroke([(-0.19 + k * 0.095, 0.05), (-0.15 + k * 0.08, neck[1] - 0.12)], 0.045) for k in range(5)]
            for k, role in enumerate(("crimson", "teal", "royal", "green_robe", "terracotta")):
                paper(f"{name} stripe {k}", [stripes[k]], 0.047, role, 0.006, parent=root)
        if kind == "wrapped":
            bands = [stroke(curve([(-0.25, 0.2 + k * 0.2), (0.0, 0.16 + k * 0.2), (0.23, 0.22 + k * 0.2)]), 0.03)
                     for k in range(6)]
            paper(name + " bands", bands, 0.047, "white_robe_shade", 0.006, parent=root)
        if kind == "priest":
            paper(name + " breastpiece", [rect(-0.1, zz + 0.12, 0.1, zz + 0.36)], 0.056, "temple_gold", 0.012, parent=root)
    if veiled and not silhouette:
        veil = [(-0.26, neck[1] + 0.02), (-0.40, neck[1] - 0.5), (-0.44, max(0.1, neck[1] - 1.1)),
                (-0.18, max(0.06, neck[1] - 1.2)), (-0.02, neck[1] - 0.6), (0.14, neck[1] - 0.04), (-0.05, neck[1] + 0.1)]
        paper(name + " mantle front", [blob(veil)], 0.052, mantle_role, 0.03, parent=root)
    # ---- head
    head = empty(name + " head", neck[0], neck[1], 0.06, 1.0, parent=root)
    head.rotation_euler = (0.0, tilt, 0.0)
    cover = cloth_role
    if veiled:
        drape = [(-0.19, 0.38), (-0.02, 0.47), (0.14, 0.40), (0.17, 0.20), (0.10, 0.02), (-0.04, -0.06),
                 (-0.30, -0.22), (-0.36, 0.0), (-0.27, 0.22)]
        cover = mantle_role
    elif head_style == "hood":
        drape = [(-0.21, 0.38), (-0.02, 0.50), (0.15, 0.42), (0.18, 0.20), (0.08, 0.06), (-0.05, -0.04), (-0.28, -0.16),
                 (-0.35, 0.02), (-0.29, 0.24)]
    elif head_style in ("hair", "crown"):
        drape = [(-0.16, 0.36), (-0.02, 0.44), (0.11, 0.39), (0.13, 0.26), (0.02, 0.18), (-0.06, 0.02), (-0.20, -0.06),
                 (-0.26, 0.08), (-0.23, 0.24)]
    elif head_style in ("helmet", "turban"):
        drape = [(-0.13, 0.30), (0.0, 0.36), (0.10, 0.30), (0.08, 0.14), (-0.04, 0.04), (-0.14, 0.1)]
        cover = skin
    else:
        drape = [(-0.17, 0.38), (-0.02, 0.46), (0.12, 0.40), (0.15, 0.22), (0.05, 0.10), (-0.05, 0.0), (-0.24, -0.12),
                 (-0.31, 0.04), (-0.25, 0.22)]
    paper(name + " headcloth", [blob(drape)], 0.0, cover, 0.035, parent=head)
    if veiled and not silhouette:
        paper(name + " inner veil", [blob([(-0.10, 0.36), (0.03, 0.42), (0.14, 0.34), (0.16, 0.18), (0.06, 0.06),
                                           (-0.06, 0.10), (-0.12, 0.22)])], 0.015, cloth_role, 0.02, parent=head)
    paper(name + " face", [oval(0.055, 0.21, 0.092, 0.118, steps=20)], 0.03, skin, 0.02, parent=head)
    if beard_role and not silhouette:
        paper(name + " beard", [blob([(-0.03, 0.17), (0.06, 0.13), (0.15, 0.17), (0.155, 0.07), (0.08, -0.04),
                                      (-0.01, 0.05)])], 0.04, beard_role, 0.015, parent=head)
    if head_style in ("cloth", "hood"):
        paper(name + " brow cloth", [blob([(-0.17, 0.36), (-0.01, 0.45), (0.13, 0.39), (0.155, 0.29), (0.03, 0.31),
                                           (-0.11, 0.27)])], 0.045, cloth_role, 0.02, parent=head)
        if band_role and not silhouette and head_style == "cloth":
            paper(name + " band", [stroke(curve([(-0.15, 0.31), (0.0, 0.335), (0.15, 0.305)]), 0.035)], 0.055,
                  band_role, 0.012, parent=head)
    elif head_style in ("hair", "crown"):
        paper(name + " fringe", [blob([(-0.16, 0.33), (-0.01, 0.43), (0.12, 0.38), (0.15, 0.30), (0.04, 0.33),
                                       (-0.09, 0.28)])], 0.045, cloth_role, 0.02, parent=head)
    elif head_style == "helmet":
        paper(name + " helmet", [blob([(-0.17, 0.22), (-0.16, 0.38), (-0.02, 0.47), (0.13, 0.42), (0.17, 0.30), (0.16, 0.24),
                                       (0.0, 0.28), (-0.10, 0.24)])], 0.045, "bronze" if kind == "giant" else "steel", 0.03,
              parent=head)
        paper(name + " crest", [stroke(curve([(-0.17, 0.40), (-0.02, 0.56), (0.13, 0.47)]), 0.08, 0.05)], 0.04, "roman_red",
              0.02, parent=head)
        paper(name + " cheek", [blob([(-0.12, 0.24), (-0.04, 0.24), (-0.02, 0.08), (-0.10, 0.06)], 3)], 0.05, "steel_dark",
              0.012, parent=head)
    elif head_style == "turban":
        paper(name + " turban", [blob([(-0.20, 0.27), (-0.17, 0.45), (0.0, 0.54), (0.16, 0.47), (0.20, 0.30), (0.03, 0.33),
                                       (-0.10, 0.29)])], 0.045, cloth_role, 0.03, parent=head)
        paper(name + " wraps", [stroke(curve([(-0.17, 0.36), (0.0, 0.46), (0.17, 0.38)]), 0.02),
                                stroke(curve([(-0.19, 0.30), (0.0, 0.39), (0.19, 0.32)]), 0.02)], 0.06, "wool_shade", 0.004,
              parent=head)
        if band_role and not silhouette:
            paper(name + " plate", [rect(0.02, 0.33, 0.13, 0.385)], 0.065, band_role, 0.01, parent=head)
    if head_style in ("crown", "crown_veil") and not silhouette:
        paper(name + " crown", [[(-0.15, 0.37), (0.14, 0.37), (0.165, 0.54), (0.07, 0.45), (0.0, 0.56), (-0.07, 0.45),
                                 (-0.175, 0.54)]], 0.07, "temple_gold", 0.02, parent=head)
    parts["head"] = head
    if front is not None and shoulder:
        parts["arm"] = _arm(name + " arm", root, shoulder, 0.075, robe_role, skin, front,
                            sleeve_shade=robe_role if veiled else mantle_role)
    if staff and pose in ("stand", "walk", "point", "teach"):
        if kind in ("soldier", "giant"):
            shaft = [stroke([(0.0, 0.0), (0.0, 2.15)], 0.04), [(-0.07, 2.15), (0.07, 2.15), (0.0, 2.5)]]
        else:
            shaft = [stroke(curve([(0.0, 0.0), (0.0, 1.9), (-0.03, 2.03), (-0.12, 2.09), (-0.20, 2.02), (-0.19, 1.90)], 6),
                            0.045, 0.035)]
        parts["staff"] = paper(name + " staff", shaft, 0.09, silhouette or ("steel_dark" if kind in ("soldier", "giant") else "wood"),
                               0.03, parent=root, origin=(0.0, 0.0))
        parts["staff"].location.x = 0.34
        parts["staff"].rotation_euler = (0.0, -0.04, 0.0)
    return parts


@asset("people", "A crowd as one sheet of dark heads and shoulders (the five thousand, Palm Sunday, a city street).",
       "Rows of head ovals on shoulder blobs in two dark tones; no single person can be picked out.",
       {"standard": False})
def crowd(name, x, z, depth, width=8.0, rows=2, seed=1, roles=("earth_dark", "earth_near"), scale=1.0):
    random = rng(seed * 37 + 2)
    made = []
    for row in range(rows):
        shapes = []
        count = int(width / (0.42 * scale))
        for i in range(count):
            cx = x - width / 2 + i * 0.42 * scale + random.uniform(-0.08, 0.08) * scale
            h = (0.9 + random.uniform(-0.12, 0.14)) * scale
            base = z + row * 0.28 * scale
            shapes.append(blob([(cx - 0.24 * scale, base), (cx - 0.22 * scale, base + h * 0.6), (cx, base + h * 0.74),
                                (cx + 0.22 * scale, base + h * 0.6), (cx + 0.24 * scale, base)], 4))
            shapes.append(oval(cx + random.uniform(-0.02, 0.02) * scale, base + h * 0.9, 0.12 * scale, 0.14 * scale, steps=12))
        made.append(paper(f"{name} row {row}", shapes, depth + row * 0.3, roles[row % len(roles)], 0.03))
    return made


def _arm(name, root, shoulder, depth, role, skin, angle, sleeve_shade=None):
    """A sleeve hanging from the shoulder pivot; ``angle`` swings it forward and up (radians)."""
    arm = empty(name, shoulder[0], shoulder[1], depth, 1.0, parent=root)
    sleeve = blob([(-0.09, 0.05), (0.07, 0.06), (0.11, -0.20), (0.10, -0.50), (-0.03, -0.53), (-0.10, -0.25)])
    paper(name + " sleeve", [sleeve], 0.0, role, 0.03, parent=arm)
    paper(name + " cuff", [stroke([(-0.04, -0.50), (0.11, -0.47)], 0.05)], 0.012, sleeve_shade or role, 0.012,
          parent=arm)
    paper(name + " hand", [oval(0.035, -0.58, 0.05, 0.065, steps=12)], -0.005, skin, 0.02, parent=arm)
    arm.rotation_euler = (0.0, -angle, 0.0)
    arm["rest"] = angle
    return arm


def set_arm(arm, angle):
    arm.rotation_euler = (0.0, -angle, 0.0)


def breathe(parts, seconds, seed=0.0, amount=1.0):
    """Barely visible life: a slow sway of head and arm."""
    from stage import wobble
    if "head" in parts:
        base = POSES[parts["pose"]][3]
        parts["head"].rotation_euler = (0.0, base + 0.025 * amount * wobble(seconds, seed, 0.5), 0.0)
    arm = parts.get("arm")
    if arm is not None:
        set_arm(arm, arm["rest"] + 0.03 * amount * wobble(seconds, seed + 0.4, 0.45))
