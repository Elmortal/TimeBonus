#!/usr/bin/env python3
"""
Generate the "Bed Scene" Emotecraft emotes (Minecraft 26.4.1 / Fabric).

Outputs, in this folder:
  bed-scene-top.json             classic Emotecraft JSON (primary, seamless loop)
  bed-scene-top.png              wheel icon (256x256)
  bed-scene-bottom.json          classic Emotecraft JSON (primary, seamless loop)
  bed-scene-bottom.png           wheel icon (256x256)
  bed-scene-top_pal.json         Blockbench/GeckoLib (PlayerAnimationLibrary) flavour
  bed-scene-bottom_pal.json      Blockbench/GeckoLib (PlayerAnimationLibrary) flavour
  couple-boyfriend-top.json      пара: парень сверху (primary)
  couple-boyfriend-top.png       wheel icon with mars glyph
  couple-girlfriend-bottom.json  пара: девушка снизу (primary)
  couple-girlfriend-bottom.png   wheel icon with venus glyph
  couple-boyfriend-top_pal.json     PAL flavour of the boyfriend emote
  couple-girlfriend-bottom_pal.json PAL flavour of the girlfriend emote

Install ONE flavour per role into  .minecraft/emotes/  (see README.md here).

Tweak the choreography below and re-run:  python3 generate_emotes.py
Rotations are in degrees (legacy) / Bedrock vectors (PAL):
  pitch = bend forward/back, yaw = turn, roll = tilt sideways.
Translations in the legacy format are model units (16 = 1 block);
the PAL format uses blocks, so the generator divides by 16.
"""
import json
import struct
import uuid
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMESPACE = uuid.UUID("9e6a3b1d-2c4f-4a7e-8b1d-5e0a6c2f7d3b")  # fixed seed -> stable UUIDs

# ---------------------------------------------------------------- timeline
# 20 ticks = 1 second. Both roles share the same tick times so a pair
# started together stays in sync for the whole seamless loop.
BOUNCE_HALF_PERIOD = 8     # ticks between thrust poses (8 = 0.4s, per bounce)
LOOP_START = 12            # lying pose reached here; loop returns to this tick
SETTLE_TICK = 132          # bounce slows into the afterglow pose
END_TICK = 144
STOP_TICK = 156            # fade back to standing after the emote is cancelled

EASING = "inOutSine"

# Neutral standing pose. Leg x/y are the model's rest pivots (like the
# built-in "waving" emote) so the limbs don't snap when the emote starts.
NEUTRAL = {
    "torso":    {"pitch": 0, "yaw": 0, "roll": 0},
    "rightLeg": {"pitch": 0, "roll": 0, "x": -1.9, "y": 12},
    "leftLeg":  {"pitch": 0, "roll": 0, "x": 1.9, "y": 12},
}

# --- TOP: lying on their back, hips rocking -------------------------------
TOP_A = {  # resting point of the bounce
    "torso":    {"pitch": -88, "yaw": 0, "roll": 0, "y": -3, "z": 0},
    "head":     {"pitch": -10, "yaw": 0, "roll": 0},
    "rightArm": {"pitch": -150, "roll": 18, "bend": 75},   # arm bent behind head
    "leftArm":  {"pitch": -25, "roll": -20, "bend": 50},   # hand low on the belly
    "rightLeg": {"pitch": 5, "roll": -12},
    "leftLeg":  {"pitch": 5, "roll": 12},
}
TOP_B = {  # thrust: hips lift/rock forward, head thrown back
    "torso":    {"pitch": -73, "yaw": 0, "roll": 0, "y": -2.1, "z": 2.4},
    "head":     {"pitch": -27, "yaw": 0, "roll": -6},
    "rightArm": {"pitch": -163, "roll": 24, "bend": 88},
    "leftArm":  {"pitch": -38, "roll": -28, "bend": 65},
    "rightLeg": {"pitch": 11, "roll": -17},
    "leftLeg":  {"pitch": 11, "roll": 17},
}
TOP_SETTLE = {  # afterglow: still lying, head lolls sideways
    "torso":    {"pitch": -86, "yaw": 0, "roll": 0, "y": -3, "z": 0},
    "head":     {"pitch": -16, "yaw": 8, "roll": 13},
    "rightArm": {"pitch": -118, "roll": 30, "bend": 55},
    "leftArm":  {"pitch": -12, "roll": -34, "bend": 35},
    "rightLeg": {"pitch": 3, "roll": -9},
    "leftLeg":  {"pitch": 3, "roll": 9},
}

# --- BOTTOM: lying underneath, opposite phase to TOP ----------------------
BOTTOM_A = {  # resting point (TOP is at B here)
    "torso":    {"pitch": -89, "yaw": 0, "roll": 0, "y": -3.6, "z": 0},
    "head":     {"pitch": -14, "yaw": 0, "roll": -10},
    "rightArm": {"pitch": -168, "roll": 22, "bend": 90},   # gripping the headboard
    "leftArm":  {"pitch": -162, "roll": -22, "bend": 85},
    "rightLeg": {"pitch": 38, "roll": -30},                 # knees up, legs apart
    "leftLeg":  {"pitch": 38, "roll": 30},
}
BOTTOM_B = {  # sunk/thrashed moment on each bounce
    "torso":    {"pitch": -93, "yaw": 0, "roll": 0, "y": -4.3, "z": -1.2},
    "head":     {"pitch": -24, "yaw": -7, "roll": 16},
    "rightArm": {"pitch": -176, "roll": 30, "bend": 98},
    "leftArm":  {"pitch": -170, "roll": -30, "bend": 93},
    "rightLeg": {"pitch": 46, "roll": -36},
    "leftLeg":  {"pitch": 46, "roll": 36},
}
BOTTOM_SETTLE = {
    "torso":    {"pitch": -88, "yaw": 0, "roll": 0, "y": -3.4, "z": 0},
    "head":     {"pitch": -18, "yaw": 0, "roll": 20},
    "rightArm": {"pitch": -140, "roll": 34, "bend": 60},
    "leftArm":  {"pitch": -136, "roll": -34, "bend": 58},
    "rightLeg": {"pitch": 30, "roll": -24},
    "leftLeg":  {"pitch": 30, "roll": 24},
}

# --- COUPLE pair: boyfriend on top, girlfriend underneath ------------------
# Same tick grid as the Bed Scene pair (8-tick bounce, loop from tick 12),
# so Top/Bottom and Boyfriend/Girlfriend can be mixed freely.
BOY_A = {  # down, weight on straight arms planted beside her head
    "torso":    {"pitch": -82, "yaw": 0, "roll": 0, "y": 0.8, "z": 0},
    "head":     {"pitch": 22, "yaw": 0, "roll": 0},          # looking down at her
    "rightArm": {"pitch": -88, "roll": 14, "bend": 12},
    "leftArm":  {"pitch": -88, "roll": -14, "bend": 12},
    "rightLeg": {"pitch": 42, "roll": -20, "bend": 35},      # knees bent, feet planted
    "leftLeg":  {"pitch": 42, "roll": 20, "bend": 35},
}
BOY_B = {  # thrust: hips drive forward/up
    "torso":    {"pitch": -68, "yaw": 0, "roll": 0, "y": 2.2, "z": 2.6},
    "head":     {"pitch": 30, "yaw": 0, "roll": -5},
    "rightArm": {"pitch": -96, "roll": 18, "bend": 22},
    "leftArm":  {"pitch": -96, "roll": -18, "bend": 22},
    "rightLeg": {"pitch": 52, "roll": -25, "bend": 48},
    "leftLeg":  {"pitch": 52, "roll": 25, "bend": 48},
}
BOY_SETTLE = {
    "torso":    {"pitch": -80, "yaw": 0, "roll": 0, "y": 1.2, "z": 0},
    "head":     {"pitch": 18, "yaw": 0, "roll": 12},
    "rightArm": {"pitch": -70, "roll": 22, "bend": 30},
    "leftArm":  {"pitch": -70, "roll": -22, "bend": 30},
    "rightLeg": {"pitch": 38, "roll": -16, "bend": 30},
    "leftLeg":  {"pitch": 38, "roll": 16, "bend": 30},
}

GIRL_A = {  # rising to meet him, head thrown back
    "torso":    {"pitch": -94, "yaw": 0, "roll": 0, "y": -4.2, "z": -1},
    "head":     {"pitch": -24, "yaw": 0, "roll": -14},
    "rightArm": {"pitch": 58, "roll": 16, "bend": 82},       # arms wrapped around him
    "leftArm":  {"pitch": 58, "roll": -16, "bend": 82},
    "rightLeg": {"pitch": 72, "roll": -12, "bend": 64},      # legs raised, wrapped around him
    "leftLeg":  {"pitch": 72, "roll": 12, "bend": 64},
}
GIRL_B = {  # sunk on each thrust, arching back
    "torso":    {"pitch": -85, "yaw": 0, "roll": 0, "y": -3.3, "z": 1.4},
    "head":     {"pitch": -8, "yaw": 6, "roll": 16},
    "rightArm": {"pitch": 46, "roll": 24, "bend": 70},
    "leftArm":  {"pitch": 46, "roll": -24, "bend": 70},
    "rightLeg": {"pitch": 62, "roll": -9, "bend": 54},
    "leftLeg":  {"pitch": 62, "roll": 9, "bend": 54},
}
GIRL_SETTLE = {
    "torso":    {"pitch": -90, "yaw": 0, "roll": 0, "y": -3.6, "z": 0},
    "head":     {"pitch": -16, "yaw": 0, "roll": 18},
    "rightArm": {"pitch": 35, "roll": 20, "bend": 60},
    "leftArm":  {"pitch": 35, "roll": -20, "bend": 60},
    "rightLeg": {"pitch": 55, "roll": -14, "bend": 45},
    "leftLeg":  {"pitch": 55, "roll": 14, "bend": 45},
}

# Bones whose x/y in the legacy format are absolute rest pivots, not offsets.
LEGACY_ABSOLUTE = {"rightLeg": ("x", "y"), "leftLeg": ("x", "y")}

BONES_SNAKE = {  # legacy name -> Blockbench/PAL bone name
    "torso": "torso", "head": "head",
    "rightArm": "right_arm", "leftArm": "left_arm",
    "rightLeg": "right_leg", "leftLeg": "left_leg",
}


def bounce_moves(pose_a, pose_b, settle):
    """Tick 0 neutral -> LOOP_START pose -> A/B bounce loop -> settle -> hold."""
    moves = []
    moves.append({"tick": 0, "easing": EASING, **NEUTRAL})
    moves.append({"tick": LOOP_START, "easing": EASING, **pose_a})
    tick = LOOP_START + BOUNCE_HALF_PERIOD
    thrust_b = True  # TOP starts A then B; BOTTOM starts A' then B' (already opposite)
    while tick <= SETTLE_TICK - BOUNCE_HALF_PERIOD:
        moves.append({"tick": tick, "easing": EASING, **(pose_b if thrust_b else pose_a)})
        thrust_b = not thrust_b
        tick += BOUNCE_HALF_PERIOD
    moves.append({"tick": SETTLE_TICK, "easing": EASING, **settle})
    moves.append({"tick": END_TICK, "easing": EASING, **settle})
    return moves


def build_legacy(name, description, pose_a, pose_b, settle):
    return {
        "version": 3,
        "name": name,
        "author": "Elmortal",
        "description": description,
        "uuid": str(uuid.uuid5(NAMESPACE, "bed-scene-" + name)),
        "comment": "Generated by generate_emotes.py - edit that script, not this file.",
        "emote": {
            "beginTick": LOOP_START,
            "endTick": END_TICK,
            "stopTick": STOP_TICK,
            "previewTick": 20,
            "isLoop": True,
            "returnTick": LOOP_START,
            "degrees": True,
            "nsfw": True,
            "moves": bounce_moves(pose_a, pose_b, settle),
        },
    }


def build_pal(anim_id, name, description, pose_a, pose_b, settle):
    """Same choreography as a Blockbench/GeckoLib animation for PAL loaders."""
    moves = bounce_moves(pose_a, pose_b, settle)
    bones = {}
    for move in moves:
        t = f"{move['tick'] / 20:.2f}"
        for legacy_name, values in move.items():
            if legacy_name in ("tick", "easing"):
                continue
            bone = bones.setdefault(BONES_SNAKE[legacy_name], {})
            rot = [values.get("pitch", 0), values.get("yaw", 0), values.get("roll", 0)]
            bone.setdefault("rotation", {})[t] = {"easing": EASING, "vector": rot}
            # Positions: only the torso carries offsets in this choreography;
            # leg x/y in the legacy files are absolute rest pivots, which are
            # implicit (zero offset) in PAL. Legacy units -> blocks: /16.
            if legacy_name == "torso" and any(k in values for k in ("x", "y", "z")):
                pos = [values.get("x", 0), values.get("y", 0), values.get("z", 0)]
                bone.setdefault("position", {})[t] = {
                    "easing": EASING,
                    "vector": [round(v / 16, 4) for v in pos],
                }
    return {
        "format_version": "1.8.0",
        "geckolib_format_version": 2,
        "animations": {
            anim_id: {
                "animation_length": END_TICK / 20,
                "loop": True,
                "player_animation_library": {
                    "name": name,
                    "description": description,
                    "author": "Elmortal",
                    "nsfw": True,
                },
                "bones": bones,
            }
        },
    }


# ---------------------------------------------------------------- icon (PNG)
def write_png(path, size, pixel):
    """Minimal RGB PNG writer. pixel(x, y) -> (r, g, b) at native resolution."""
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            raw += bytes(pixel(x, y))

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


HEART = [
    ".XX...XX.",
    "XXXXXXXXX",
    "XXXXXXXXX",
    ".XXXXXXX.",
    "..XXXXX..",
    "...XXX...",
    "....X....",
]


SYMBOLS = {  # small corner glyphs: mars (boyfriend) / venus (girlfriend)
    "mars": ({(3, 3), (4, 3), (5, 3), (3, 4), (5, 4), (3, 5), (4, 5), (5, 5),
              (6, 2), (7, 1), (8, 0), (8, 1), (7, 0)}, (120, 180, 255)),
    "venus": ({(3, 3), (4, 3), (5, 3), (3, 4), (5, 4), (3, 5), (4, 5), (5, 5),
               (4, 6), (4, 7), (3, 7), (5, 7), (4, 8)}, (255, 150, 190)),
}


def make_icon(path, blanket, symbol=None):
    """32x32 pixel art (scaled to 256): bed, lumps under a blanket, heart."""
    grid = 32
    lump = tuple(min(255, c + 36) for c in blanket)  # lighter lump tops
    glyph, glyph_color = SYMBOLS.get(symbol, (set(), (0, 0, 0)))

    def px(x, y):
        c = (26, 24, 54) if y < 25 else (74, 52, 38)  # sky / floor
        if (x, y) in glyph:
            c = glyph_color
        if y >= 25 and 4 <= x <= 28:
            c = (58, 40, 28)
        if 3 <= x <= 5 and 12 <= y <= 24:  # headboard
            c = (101, 67, 39)
        if 4 <= x <= 28 and y in (19, 20):  # mattress
            c = (238, 238, 238) if x <= 9 else (214, 214, 220)
        if 6 <= x <= 9 and y in (17, 18):  # pillow
            c = (238, 238, 238)
        if 10 <= x <= 27 and 18 <= y <= 23:  # blanket, lumps raised at y=18
            raised = y == 18 and (11 <= x <= 15 or 18 <= x <= 22)
            c = lump if raised else blanket
        if 4 <= x <= 28 and y in (24, 25):  # bed frame
            c = (101, 67, 39)
        if (x, y) in {(27, 2), (28, 3), (29, 2), (26, 3)}:  # moon
            c = (232, 228, 180)
        hx, hy = x - 12, y - 4  # heart floating over the bed
        if 0 <= hy < len(HEART) and 0 <= hx < len(HEART[hy]) and HEART[hy][hx] == "X":
            c = (226, 49, 79)
        return c

    scale = 8

    def pixel(X, Y):
        return px(X // scale, Y // scale)

    write_png(path, grid * scale, pixel)


# -------------------------------------------------------------------- main
def main():
    top_desc = "18+ - lie on a bed and bounce. Pair with 'Bed Scene (Bottom)' on the same bed."
    bot_desc = "18+ - lie on a bed underneath. Pair with 'Bed Scene (Top)' on the same bed."

    boy_desc = "18+ - пара: парень сверху в упоре на руках. В паре с «Пара: Девушка (снизу)» на одной кровати."
    girl_desc = "18+ - пара: девушка снизу, ноги вокруг партнёра. В паре с «Пара: Парень (сверху)» на одной кровати."

    files = {
        "bed-scene-top.json": build_legacy(
            "Bed Scene (Top)", top_desc, TOP_A, TOP_B, TOP_SETTLE),
        "bed-scene-bottom.json": build_legacy(
            "Bed Scene (Bottom)", bot_desc, BOTTOM_A, BOTTOM_B, BOTTOM_SETTLE),
        "bed-scene-top_pal.json": build_pal(
            "bed_scene_top", "Bed Scene (Top)", top_desc, TOP_A, TOP_B, TOP_SETTLE),
        "bed-scene-bottom_pal.json": build_pal(
            "bed_scene_bottom", "Bed Scene (Bottom)", bot_desc, BOTTOM_A, BOTTOM_B, BOTTOM_SETTLE),
        "couple-boyfriend-top.json": build_legacy(
            "Пара: Парень (сверху)", boy_desc, BOY_A, BOY_B, BOY_SETTLE),
        "couple-girlfriend-bottom.json": build_legacy(
            "Пара: Девушка (снизу)", girl_desc, GIRL_A, GIRL_B, GIRL_SETTLE),
        "couple-boyfriend-top_pal.json": build_pal(
            "couple_boyfriend_top", "Пара: Парень (сверху)", boy_desc, BOY_A, BOY_B, BOY_SETTLE),
        "couple-girlfriend-bottom_pal.json": build_pal(
            "couple_girlfriend_bottom", "Пара: Девушка (снизу)", girl_desc, GIRL_A, GIRL_B, GIRL_SETTLE),
    }
    for filename, data in files.items():
        (HERE / filename).write_text(json.dumps(data, indent=2) + "\n")
        print("wrote", filename)

    make_icon(HERE / "bed-scene-top.png", (198, 40, 64))
    make_icon(HERE / "bed-scene-bottom.png", (52, 93, 198))
    make_icon(HERE / "couple-boyfriend-top.png", (52, 93, 198), symbol="mars")
    make_icon(HERE / "couple-girlfriend-bottom.png", (226, 80, 140), symbol="venus")
    print("wrote bed-scene-*.png / couple-*.png")


if __name__ == "__main__":
    main()
