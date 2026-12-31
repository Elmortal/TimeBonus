#!/usr/bin/env python3
"""Compatibility + realism audit for the generated emotes (v3, FK-based).

Run:  python3 emotes/check_compat.py     (exit 0 = PASS)

Checks every shipped file pair (legacy JSON + PAL JSON + PNG):
  * structure/timing: infinite seamless A/B bounce on the shared tick grid
  * FK from the FILE values: waist connected (leg pivots exactly on the
    torso hip point), shoulders follow the torso transform
  * contacts: limbs with a "plant" target in the pose tables actually end
    at the target (bed/floor) in both poses, and planted feet/hands do not
    slide between A and B (>1.6 units = fail, >0.8 = warning)
  * no feet/hands sink through the support surface (dangling-feet poses
    excepted, see DANGLING_OK)
  * PAL flavour FK-matches the legacy flavour (joints within 0.35 units)
  * role zips contain exactly the primary files + INSTALL.txt, byte-equal
"""
import json
import math
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate_emotes as g  # noqa: E402  (pose tables + FK helpers)

FAIL = []
WARN = []


def fail(msg):
    FAIL.append(msg)


def warn(msg):
    WARN.append(msg)


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


# --------------------------------------------------------------------- stems
SPECIALS = {
    "bed-scene-top": ("bed_scene_top", g.TOP_A, g.TOP_B),
    "bed-scene-bottom": ("bed_scene_bottom", g.BOTTOM_A, g.BOTTOM_B),
    "couple-boyfriend-top": ("couple_boyfriend_top", g.BOY_A, g.BOY_B),
    "couple-girlfriend-bottom": ("couple_girlfriend_bottom", g.GIRL_A, g.GIRL_B),
}
STEMS = dict(SPECIALS)
for stem, _name, _color, pose_a, pose_b, _sym in g.POSITIONS:
    STEMS[stem] = (stem.replace("-", "_"), pose_a, pose_b)

PARTS = ("torso", "head", "rightArm", "leftArm", "rightLeg", "leftLeg")
LEG_DEF = {"rightArm": (-5, 2, 0), "leftArm": (5, 2, 0),
           "rightLeg": (-1.9, 12, 0.1), "leftLeg": (1.9, 12, 0.1),
           "torso": (0, 0, 0), "head": (0, 0, 0)}
PIVOT = {"rightArm": (5, 22, 0), "leftArm": (-5, 22, 0),
         "rightLeg": (2, 12, 0), "leftLeg": (-2, 12, 0),
         "torso": (0, 24, 0), "head": (0, 24, 0)}
PAL_NAME = {"rightArm": "right_arm", "leftArm": "left_arm",
            "rightLeg": "right_leg", "leftLeg": "left_leg",
            "torso": "torso", "head": "head"}
DANGLING_OK = {"pos-edge-her", "pos-edgechair-her", "pos-standver-her",
               "pos-lap-her", "pos-lap-him"}


def legacy_internal(move):
    """File values -> PAL-unit internal pose (inverse loader conversion)."""
    out = {}
    for part in PARTS:
        v = move.get(part, {})
        ex, ey, ez = LEG_DEF[part]
        out[part] = {
            "pos": (v.get("x", ex) - ex, -(v.get("y", ey) - ey),
                    v.get("z", ez) - ez),
            "pitch": v.get("pitch", 0), "yaw": v.get("yaw", 0),
            "roll": v.get("roll", 0), "bend": v.get("bend", 0),
        }
    return out


def pal_internal(pal, anim_id, seconds):
    anim = pal["animations"][anim_id]
    t = f"{seconds:.2f}"
    out = {}
    for part in PARTS:
        bone = anim["bones"].get(PAL_NAME[part], {})
        pos = bone.get("position", {}).get(t, {}).get("vector", [0, 0, 0])
        rot = bone.get("rotation", {}).get(t, {}).get("vector", [0, 0, 0])
        bend = bone.get("bend", {}).get(t, {}).get("value", 0)
        out[part] = {"pos": tuple(v * 16 for v in pos),
                     "pitch": rot[0], "yaw": rot[1], "roll": rot[2],
                     "bend": bend}
    return out


def joints(ip):
    """World joint positions from an internal pose (FK)."""
    torso = ip["torso"]
    Rt = g._rot(torso["pitch"], torso["yaw"], torso["roll"])
    pivot = g._add((0, 24, 0), torso["pos"])
    hip = g._add(pivot, g._mv(Rt, (0, -12, 0)))
    res = {"H": hip, "pivot": pivot}
    for side, sgn in (("right", 1), ("left", -1)):
        lp = ip[side + "Leg"]
        root = g._add(PIVOT[side + "Leg"], lp["pos"])
        R = g._rot(lp["pitch"], lp["yaw"], lp["roll"])
        knee = g._add(root, g._mv(R, (0, -6, 0)))
        foot = g._add(knee, g._mv(g._mm(R, g._rx(lp["bend"])), (0, -6, 0)))
        res[side + "Leg"] = (root, knee, foot)
        ap = ip[side + "Arm"]
        aroot = g._add(PIVOT[side + "Arm"], ap["pos"])
        shoulder = g._add(pivot, g._mv(Rt, (5 * sgn, -2, 0)))
        R = g._rot(ap["pitch"], ap["yaw"], ap["roll"])
        elbow = g._add(aroot, g._mv(R, (0, -6, 0)))
        hand = g._add(elbow, g._mv(g._mm(R, g._rx(ap["bend"])), (0, -6, 0)))
        res[side + "Arm"] = (aroot, shoulder, elbow, hand)
    return res


def check_stem(stem):
    anim_id, pose_a, pose_b = STEMS[stem]
    legacy = json.loads((HERE / f"{stem}.json").read_text())
    pal = json.loads((HERE / f"{stem}_pal.json").read_text())
    em = legacy["emote"]
    # --- structure / timing -------------------------------------------------
    if legacy.get("version") != 3 or not em.get("isLoop") \
            or em.get("beginTick") != 12 or em.get("returnTick") != 12 \
            or em.get("endTick") != 140 or em.get("stopTick") != 152 \
            or not em.get("degrees"):
        fail(f"{stem}: bad legacy timing header")
    moves = {m["tick"]: m for m in em["moves"]}
    expect_ticks = [0] + list(range(12, 141, 8))
    if sorted(moves) != expect_ticks:
        fail(f"{stem}: move ticks {sorted(moves)} != {expect_ticks}")
    def strip(m):
        return {k: v for k, v in (m or {}).items() if k != "tick"}
    if strip(moves.get(12)) != strip(moves.get(140)):
        fail(f"{stem}: tick12 != tick140 (loop not seamless)")
    anim = pal["animations"][anim_id]
    if anim.get("animation_length") != 7.0 or anim.get("loop") is not True:
        fail(f"{stem}: bad PAL loop/length")
    for bone in anim["bones"].values():
        for t in ("0.00", "0.60", "1.00", "7.00"):
            if t not in bone.get("rotation", {}):
                fail(f"{stem}: PAL rotation keyframe {t} missing")
                break
    # --- FK: neutral rest, waist, shoulders ---------------------------------
    j0 = joints(legacy_internal(moves[0]))
    if dist(j0["H"], (0, 12, 0)) > 0.3 or dist(j0["rightLeg"][2], (2, 0, 0)) > 0.3:
        fail(f"{stem}: tick0 is not the neutral rest pose")
    ja = joints(legacy_internal(moves[12]))
    jb = joints(legacy_internal(moves[20]))
    pa = joints(pal_internal(pal, anim_id, 0.6))
    pb = joints(pal_internal(pal, anim_id, 1.0))
    for lbl, j in (("A", ja), ("B", jb)):
        for side in ("rightLeg", "leftLeg"):
            root = j[side][0]
            if abs(root[1] - j["H"][1]) > 0.25 or abs(root[2] - j["H"][2]) > 0.25 \
                    or abs(abs(root[0]) - 2) > 0.25:
                fail(f"{stem} {lbl}: {side} pivot detached from hip "
                     f"(gap y={root[1]-j['H'][1]:+.2f} z={root[2]-j['H'][2]:+.2f})")
        for side in ("rightArm", "leftArm"):
            if dist(j[side][0], j[side][1]) > 0.25:
                fail(f"{stem} {lbl}: {side} pivot detached from shoulder "
                     f"({dist(j[side][0], j[side][1]):.2f} units)")
    # --- PAL parity ------------------------------------------------------------
    for lbl, jl, jp in (("A", ja, pa), ("B", jb, pb)):
        for key in ("rightLeg", "leftLeg"):
            if dist(jl[key][2], jp[key][2]) > 0.35:
                fail(f"{stem} {lbl}: PAL foot drift {dist(jl[key][2], jp[key][2]):.2f}")
        for key in ("rightArm", "leftArm"):
            if dist(jl[key][3], jp[key][3]) > 0.35:
                fail(f"{stem} {lbl}: PAL hand drift {dist(jl[key][3], jp[key][3]):.2f}")
    # bend parity at A/B
    for tick, secs in ((12, "0.60"), (20, "1.00")):
        for part in PARTS:
            lv = moves[tick].get(part, {}).get("bend", 0)
            pv = anim["bones"].get(PAL_NAME[part], {}).get("bend", {}) \
                .get(secs, {}).get("value", 0)
            if abs(lv - pv) > 0.6:
                fail(f"{stem} tick{tick}: {part} bend legacy {lv} != PAL {pv}")
    # --- plants: contact + no slide -------------------------------------------
    for limb, idx in (("rightLeg", 2), ("leftLeg", 2),
                      ("rightArm", 3), ("leftArm", 3)):
        pa_plant = pose_a.get(limb, {}).get("plant")
        pb_plant = pose_b.get(limb, {}).get("plant")
        if pa_plant:
            r = dist(ja[limb][idx], pa_plant)
            if r > 1.6:
                fail(f"{stem} A: {limb} misses plant by {r:.2f} (plant {pa_plant})")
            elif r > 0.8:
                warn(f"{stem} A: {limb} plant residual {r:.2f}")
        if pb_plant:
            r = dist(jb[limb][idx], pb_plant)
            if r > 1.6:
                fail(f"{stem} B: {limb} misses plant by {r:.2f} (plant {pb_plant})")
            elif r > 0.8:
                warn(f"{stem} B: {limb} plant residual {r:.2f}")
        if pa_plant and pb_plant and tuple(pa_plant) == tuple(pb_plant):
            s = dist(ja[limb][idx], jb[limb][idx])
            if s > 1.6:
                fail(f"{stem}: planted {limb} slides {s:.2f} units A->B")
            elif s > 0.8:
                warn(f"{stem}: planted {limb} slides {s:.2f} units A->B")
    # --- support-surface clipping ----------------------------------------------
    for lbl, j in (("A", ja), ("B", jb)):
        for side in ("rightLeg", "leftLeg"):
            if j[side][2][1] < -1.7 and stem not in DANGLING_OK:
                fail(f"{stem} {lbl}: {side} foot under floor y={j[side][2][1]:.1f}")
        for side in ("rightArm", "leftArm"):
            if j[side][3][1] < -1.7:
                fail(f"{stem} {lbl}: {side} hand under floor y={j[side][3][1]:.1f}")


def check_png(stem):
    data = (HERE / f"{stem}.png").read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{stem}.png: not a PNG")
        return
    w, h = struct.unpack(">II", data[16:24])
    if (w, h) != (256, 256):
        fail(f"{stem}.png: {w}x{h}, expected 256x256")


def check_zip(which):
    path = HERE.parent / "zips" / f"emotes-for-{which}.zip"
    if not path.exists():
        fail(f"missing {path}")
        return
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        expect = []
        for stem in STEMS:
            is_her = ("-her" in stem) or stem.endswith("bottom") \
                or stem.endswith("girlfriend-bottom")
            if (which == "her") == is_her:
                expect += [f"{stem}.json", f"{stem}.png"]
        if sorted(names) != sorted(expect + ["INSTALL.txt"]):
            fail(f"zip {which}: entry set mismatch "
                 f"({len(names)} entries, expect {len(expect)+1})")
            return
        for stem in STEMS:
            fn = f"{stem}.json"
            if fn in names and z.read(fn) != (HERE / fn).read_bytes():
                fail(f"zip {which}: {fn} differs from file")


def main():
    for stem in sorted(STEMS):
        check_stem(stem)
        check_png(stem)
    check_zip("her")
    check_zip("him")
    print(f"checked {len(STEMS)} emotes (legacy+PAL+PNG), zips her/him")
    for w in WARN:
        print("  WARN:", w)
    if FAIL:
        print(f"FAIL ({len(FAIL)} problems):")
        for f in FAIL:
            print("  ", f)
        return 1
    print("PASS: structure, FK contacts, no planted-limb slide, PAL parity, zips")
    return 0


if __name__ == "__main__":
    sys.exit(main())
