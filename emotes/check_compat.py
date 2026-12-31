#!/usr/bin/env python3
"""
Compatibility audit for the whole emote library ("ровно" check).

Verifies, for every generated emote and every her/him pair:
  1. Timing signature is IDENTICAL across all emotes (same begin/return/end/
     stop ticks, same 8-tick A/B grid, same easing) -> partners stay in sync.
  2. Loop is seamless: pose at tick 140 == pose at tick 12 (pose A), and the
     tick-20 bounce pose (B) actually differs from A for both partners.
  3. Every emote has its partner (30 complete pairs, 60 emotes).
  4. Geometric anchors at tick 12 (torso pitch / y) match the design table
     below within tolerance, so paired bodies share the intended planes:
     supine bottom y ~ -3.8, stacked top y ~ +1.2, kneeling y ~ -1.6,
     sitting y ~ -5, standing y ~ 0 (see generate_emotes.py).
  5. Relational checks: stacked pairs keep a 3.5-6.5 unit body gap at A
     (3.5-7.0 at B); sitting-on-supine pairs keep the lying partner's plane
     0-4.2 units above the sitter's hip (see SIT_ON_SUPINE below).
  6. zips/emotes-for-her.zip and emotes-for-him.zip contain exactly their
     own gender's primary files (+INSTALL.txt), CRC-clean.

Run:  python3 check_compat.py     (exit code 0 = all compatible)
Expected anchors were derived from the pose tables in generate_emotes.py;
tolerances: pitch +/-8 deg, torso y +/-2.0 units (1/8 block).
"""
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

PITCH_TOL = 8
Y_TOL = 2.0

# pair key -> (her_pitch, her_y, him_pitch, him_y) at tick 12 (pose A)
EXPECTED = {
    "bed-scene":        (-89, -3.6, -88, -3.0),
    "couple":           (-94, -4.2, -82,  0.8),
    "pos-doggy":        ( 52, -1.6, -14, -1.6),
    "pos-cowgirl":      ( -6, -4.5, -89, -3.6),
    "pos-reversecowgirl": (14, -4.5, -89, -3.6),
    "pos-spoon":        (-88, -3.2, -88, -3.0),
    "pos-lotus":        (  2, -4.6,  -6, -6.0),
    "pos-standing":     ( 48, -1.0, -16,  0.0),
    "pos-legsup":       (-89, -3.8, -82,  0.6),
    "pos-face2face":    (-88, -3.2, -88, -3.0),
    "pos-lap":          ( 12, -5.2,  -4, -4.0),
    "pos-edge":         (-89, -3.8, -24,  0.0),
    "pos-prone":        ( 88, -2.6,  28, -1.8),
    "pos-wall":         ( -6, -0.6, -10,  0.0),
    "pos-deep":         (-90, -3.8, -80,  1.2),
    "pos-scissors":     (-89, -3.8, -82,  1.2),
    "pos-standingdoggy": (58, -0.8, -18,  0.0),
    "pos-cowgirllean":  ( 38, -5.0, -89, -3.8),
    "pos-revlean":      (-28, -5.0, -89, -3.8),
    "pos-spoonrev":     (-88, -3.2, -88, -3.4),
    "pos-recline":      ( 14, -5.0, -48, -3.0),
    "pos-edgechair":    ( -6, -4.8, -20, -3.2),
    "pos-bridge":       (-38,  1.5, -16, -1.6),
    "pos-carry":        ( -8,  5.0, -12,  0.0),
    "pos-oneleg":       (-12, -0.5, -14,  0.0),
    "pos-sidescissor":  (-88, -3.2, -88, -3.0),
    "pos-standver":     ( 52, -1.0,  -4, -4.0),
    "pos-onshoulders":  (-89, -3.8, -82,  1.2),
    "pos-kneelback":    (-10, -1.6, -18, -1.6),
    "pos-pronebone":    ( 89, -3.4,  84,  1.0),
}

STACKED = {"couple", "pos-legsup", "pos-deep", "pos-scissors",
           "pos-onshoulders", "pos-pronebone"}          # him plane = hers + ~5
SIT_ON_SUPINE = {"pos-cowgirl", "pos-reversecowgirl",
                 "pos-cowgirllean", "pos-revlean"}       # her sits on lying him


def pair_of(stem):
    """(pair_key, role) for a legacy stem."""
    if stem == "bed-scene-bottom":
        return "bed-scene", "her"
    if stem == "bed-scene-top":
        return "bed-scene", "him"
    if stem == "couple-girlfriend-bottom":
        return "couple", "her"
    if stem == "couple-boyfriend-top":
        return "couple", "him"
    if stem.endswith("-her"):
        return stem[:-4], "her"
    if stem.endswith("-him"):
        return stem[:-4], "him"
    return stem, "?"


def torso_at(data, tick):
    """Torso pose at a tick, converted to HIP INTENT.

    Stored legacy torso y/z include the pitch-arc compensation (see
    fix_pose in generate_emotes.py): hip = torso + 12*(cos, sin)(pitch).
    This returns {"pitch":..., "y": hip_offset_from_rest, "z": hip_z}
    so it can be compared against the EXPECTED anchor table.
    """
    import math
    move = next(m for m in data["emote"]["moves"] if m["tick"] == tick)
    t = move.get("torso", {})
    th = math.radians(t.get("pitch", 0))
    return {
        "pitch": t.get("pitch", 0),
        "y": round(t.get("y", 0) + 12 * math.cos(th) - 12, 2),
        "z": round(t.get("z", 0) + 12 * math.sin(th), 2),
        "roll": t.get("roll", 0),
    }


def main():
    failures = []
    stems = sorted(
        p.name[:-5] for p in HERE.glob("*.json") if not p.name.endswith("_pal.json")
    )
    pairs = {}
    for stem in stems:
        key, role = pair_of(stem)
        pairs.setdefault(key, {})[role] = stem

    print(f"emotes: {len(stems)}, pairs: {len(pairs)}")
    if len(stems) != 60:
        failures.append(f"expected 60 emotes, found {len(stems)}")

    # completeness + timing signature
    signatures = {}
    for stem in stems:
        data = json.loads((HERE / f"{stem}.json").read_text())
        e = data["emote"]
        sig = (
            e["beginTick"], e["returnTick"], e["endTick"], e["stopTick"],
            e["isLoop"], e["degrees"], e["nsfw"],
            tuple(m["tick"] for m in e["moves"]),
            tuple(sorted({m.get("easing") for m in e["moves"]})),
        )
        signatures.setdefault(sig, []).append(stem)
        # seamless loop: tick-140 pose == tick-12 pose (excluding tick/easing)
        m12 = next(m for m in e["moves"] if m["tick"] == 12)
        m140 = next(m for m in e["moves"] if m["tick"] == 140)
        same = all(m12.get(b) == m140.get(b) for b in set(m12) | set(m140)
                   if b not in ("tick", "easing"))
        if not same:
            failures.append(f"{stem}: loop not seamless (tick140 != tick12 pose)")
        # PAL flavour exists and loops the same length
        pal = json.loads((HERE / f"{stem}_pal.json").read_text())
        anim = next(iter(pal["animations"].values()))
        if anim["animation_length"] != e["endTick"] / 20 or anim["loop"] is not True:
            failures.append(f"{stem}: PAL length/loop mismatch")
    if len(signatures) != 1:
        failures.append(
            f"timing signatures differ: {len(signatures)} variants "
            f"({[len(v) for v in signatures.values()]})"
        )
    else:
        print("timing signature: identical for all emotes "
              f"(begin/return/end/stop = {list(signatures)[0][:4]})")

    # per-pair report
    print(f"\n{'pair':24s} {'her pitch/y @A':18s} {'him pitch/y @A':18s} "
          f"{'Δy@A':>6s} {'Δy@B':>6s}  result")
    for key in sorted(pairs):
        roles = pairs[key]
        if set(roles) != {"her", "him"}:
            failures.append(f"{key}: incomplete pair {sorted(roles)}")
            continue
        data = {r: json.loads((HERE / f"{roles[r]}.json").read_text())
                for r in ("her", "him")}
        a = {r: torso_at(data[r], 12) for r in ("her", "him")}
        b = {r: torso_at(data[r], 20) for r in ("her", "him")}
        dy_a = a["him"].get("y", 0) - a["her"].get("y", 0)
        dy_b = b["him"].get("y", 0) - b["her"].get("y", 0)
        problems = []
        # phase change on the bounce tick for both partners
        for r in ("her", "him"):
            if a[r] == b[r]:
                problems.append(f"{r} does not change pose at tick 20")
        # waist connection: leg pivots must sit exactly on the hip point
        # implied by the torso transform (this was the "torso flies away" bug)
        for r in ("her", "him"):
            for tick, intent in ((12, a[r]), (20, b[r])):
                mv = next(m for m in data[r]["emote"]["moves"] if m["tick"] == tick)
                for leg in ("rightLeg", "leftLeg"):
                    lv = mv.get(leg, {})
                    if abs(lv.get("y", 12) - (12 + intent["y"])) > 0.05 or \
                       abs(lv.get("z", 0) - intent["z"]) > 0.05:
                        problems.append(
                            f"{r} {leg} pivot (y={lv.get('y')}, z={lv.get('z')}) "
                            f"!= hip (y={12 + intent['y']}, z={intent['z']}) "
                            f"at tick {tick} — torso/legs disconnected")
        # geometric anchors
        exp = EXPECTED.get(key)
        if exp is None:
            problems.append("no EXPECTED anchor row (new pair not registered?)")
        else:
            hp, hy, mp, my = exp
            for role, p_exp, y_exp in (("her", hp, hy), ("him", mp, my)):
                if abs(a[role].get("pitch", 0) - p_exp) > PITCH_TOL:
                    problems.append(
                        f"{role} pitch {a[role].get('pitch', 0)} != {p_exp}±{PITCH_TOL}")
                if abs(a[role].get("y", 0) - y_exp) > Y_TOL:
                    problems.append(
                        f"{role} y {a[role].get('y', 0)} != {y_exp}±{Y_TOL}")
        # relational plane checks
        if key in STACKED and not (3.5 <= dy_a <= 6.5 and 3.5 <= dy_b <= 7.0):
            problems.append(f"stacked gap Δy A={dy_a:.1f} B={dy_b:.1f} out of [3.5,6.5]/[3.5,7.0]")
        if key in SIT_ON_SUPINE:
            if not (a["him"].get("pitch", 0) < -80 and b["him"].get("pitch", 0) < -80):
                problems.append("sitting-on-supine: him must be supine (pitch < -80)")
            # dy here is him_y - her_y: sitter's hip sits ~1 unit below his
            # plane at rest (A), and he lifts while she sinks on the bounce (B).
            for label, dy in (("A", dy_a), ("B", dy_b)):
                if not (0.0 <= dy <= 4.2):
                    problems.append(f"sitting-on-supine Δy@{label}={dy:.1f} out of [0,4.2]")
        result = "OK" if not problems else "FAIL: " + "; ".join(problems)
        failures.extend(f"{key}: {p}" for p in problems)
        print(f"{key:24s} {a['her'].get('pitch',0):>4}/{a['her'].get('y',0):>5} @A      "
              f"{a['him'].get('pitch',0):>4}/{a['him'].get('y',0):>5} @A      "
              f"{dy_a:6.1f} {dy_b:6.1f}  {result}")

    # zips
    for gender, banned in (("her", ("-him", "boyfriend", "bed-scene-top")),
                           ("him", ("-her", "girlfriend", "-bottom"))):
        zpath = ROOT / "zips" / f"emotes-for-{gender}.zip"
        if not zpath.exists():
            failures.append(f"missing {zpath}")
            continue
        with zipfile.ZipFile(zpath) as zf:
            names = zf.namelist()
            bad_crc = zf.testzip()
        leaks = [n for n in names if any(b in n for b in banned)]
        expected_entries = 2 * sum(1 for s in stems if pair_of(s)[1] == gender) + 1
        if bad_crc or leaks or len(names) != expected_entries:
            failures.append(
                f"zip {gender}: entries={len(names)} (want {expected_entries}), "
                f"crc={bad_crc}, leaks={leaks}")
        else:
            print(f"zip emotes-for-{gender}.zip: {len(names)} entries OK")

    print()
    if failures:
        print(f"COMPATIBILITY: FAIL ({len(failures)} problems)")
        for f in failures:
            print(" -", f)
        return 1
    print(f"COMPATIBILITY: PASS — {len(stems)} emotes / {len(pairs)} pairs, "
          "one timing grid, seamless loops, anchors within tolerance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
