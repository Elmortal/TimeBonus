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
  pos-*.json / pos-*_pal.json / pos-*.png
                                    position library: doggy, cowgirl, reverse
                                    cowgirl, spooning, lotus, standing —
                                    two roles (her/him) each, same tick grid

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

# --- Position library: six more couple poses, two roles each ---------------
# Convention (same as above): pose A at tick 12, pose B on the bounce at
# tick 20, settle at tick 132. Both roles hit A/B on the same ticks, so any
# pair — even mixed across positions of the same family — stays in sync.
# Roles: "her" = girlfriend-bottom variant, "him" = boyfriend-top variant.

DOGGY_HER_A = {  # on all fours, hips down
    "torso":    {"pitch": 52, "y": -1.6},
    "head":     {"pitch": -32},
    "rightArm": {"pitch": -72, "roll": 10, "bend": 18},
    "leftArm":  {"pitch": -72, "roll": -10, "bend": 18},
    "rightLeg": {"pitch": -48, "roll": -6, "bend": 88},   # kneeling, shins folded back
    "leftLeg":  {"pitch": -48, "roll": 6, "bend": 88},
}
DOGGY_HER_B = {  # hips pushed up/back on his thrust
    "torso":    {"pitch": 66, "y": -0.9, "z": 1.6},
    "head":     {"pitch": -42, "roll": 6},
    "rightArm": {"pitch": -84, "roll": 12, "bend": 26},
    "leftArm":  {"pitch": -84, "roll": -12, "bend": 26},
    "rightLeg": {"pitch": -58, "roll": -8, "bend": 96},
    "leftLeg":  {"pitch": -58, "roll": 8, "bend": 96},
}
DOGGY_HER_SETTLE = {
    "torso":    {"pitch": 56, "y": -1.4, "z": 0.8},
    "head":     {"pitch": -26, "roll": 14},
    "rightArm": {"pitch": -66, "roll": 10, "bend": 14},
    "leftArm":  {"pitch": -66, "roll": -10, "bend": 14},
    "rightLeg": {"pitch": -50, "roll": -6, "bend": 84},
    "leftLeg":  {"pitch": -50, "roll": 6, "bend": 84},
}
DOGGY_HIM_A = {  # kneeling upright behind her, leaning in
    "torso":    {"pitch": -14, "y": -1.6},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": 52, "roll": 12, "bend": 28},     # hands reaching to her hips/waist
    "leftArm":  {"pitch": 52, "roll": -12, "bend": 28},
    "rightLeg": {"pitch": 14, "roll": -8, "bend": 90},     # kneeling, thighs vertical
    "leftLeg":  {"pitch": 14, "roll": 8, "bend": 90},
}
DOGGY_HIM_B = {  # thrust forward
    "torso":    {"pitch": -26, "y": -0.9, "z": 2.4},
    "head":     {"pitch": 24, "roll": -5},
    "rightArm": {"pitch": 62, "roll": 15, "bend": 36},
    "leftArm":  {"pitch": 62, "roll": -15, "bend": 36},
    "rightLeg": {"pitch": 22, "roll": -10, "bend": 98},
    "leftLeg":  {"pitch": 22, "roll": 10, "bend": 98},
}
DOGGY_HIM_SETTLE = {
    "torso":    {"pitch": -17, "y": -1.4, "z": 1},
    "head":     {"pitch": 16, "roll": 9},
    "rightArm": {"pitch": 44, "roll": 12, "bend": 22},
    "leftArm":  {"pitch": 44, "roll": -12, "bend": 22},
    "rightLeg": {"pitch": 16, "roll": -8, "bend": 86},
    "leftLeg":  {"pitch": 16, "roll": 8, "bend": 86},
}

COWGIRL_HER_A = {  # sitting astride facing him, hands on his chest
    "torso":    {"pitch": -6, "y": -4.5},
    "head":     {"pitch": -14},
    "rightArm": {"pitch": 38, "roll": 10, "bend": 42},
    "leftArm":  {"pitch": 38, "roll": -10, "bend": 42},
    "rightLeg": {"pitch": 78, "roll": -34, "bend": 66},    # thighs wide, shins down his sides
    "leftLeg":  {"pitch": 78, "roll": 34, "bend": 66},
}
COWGIRL_HER_B = {  # bouncing down
    "torso":    {"pitch": 4, "y": -6.2, "z": 1.2},
    "head":     {"pitch": -24, "roll": 5},
    "rightArm": {"pitch": 46, "roll": 13, "bend": 52},
    "leftArm":  {"pitch": 46, "roll": -13, "bend": 52},
    "rightLeg": {"pitch": 84, "roll": -38, "bend": 74},
    "leftLeg":  {"pitch": 84, "roll": 38, "bend": 74},
}
COWGIRL_HER_SETTLE = {
    "torso":    {"pitch": -2, "y": -5, "z": 0.6},
    "head":     {"pitch": -12, "roll": 15},
    "rightArm": {"pitch": 30, "roll": 10, "bend": 36},
    "leftArm":  {"pitch": 30, "roll": -10, "bend": 36},
    "rightLeg": {"pitch": 76, "roll": -30, "bend": 60},
    "leftLeg":  {"pitch": 76, "roll": 30, "bend": 60},
}
COWGIRL_HIM_A = {  # lying under her, hands on her hips
    "torso":    {"pitch": -89, "y": -3.6},
    "head":     {"pitch": -6},
    "rightArm": {"pitch": -118, "roll": 24, "bend": 58},
    "leftArm":  {"pitch": -118, "roll": -24, "bend": 58},
    "rightLeg": {"pitch": 16, "roll": -16, "bend": 24},
    "leftLeg":  {"pitch": 16, "roll": 16, "bend": 24},
}
COWGIRL_HIM_B = {  # lifting his hips into her bounce
    "torso":    {"pitch": -82, "y": -2.6, "z": 1.8},
    "head":     {"pitch": -14, "roll": -6},
    "rightArm": {"pitch": -126, "roll": 28, "bend": 66},
    "leftArm":  {"pitch": -126, "roll": -28, "bend": 66},
    "rightLeg": {"pitch": 22, "roll": -19, "bend": 30},
    "leftLeg":  {"pitch": 22, "roll": 19, "bend": 30},
}
COWGIRL_HIM_SETTLE = {
    "torso":    {"pitch": -88, "y": -3.4},
    "head":     {"pitch": -10, "roll": 12},
    "rightArm": {"pitch": -108, "roll": 22, "bend": 50},
    "leftArm":  {"pitch": -108, "roll": -22, "bend": 50},
    "rightLeg": {"pitch": 14, "roll": -14, "bend": 20},
    "leftLeg":  {"pitch": 14, "roll": 14, "bend": 20},
}

REVCOWGIRL_HER_A = {  # sitting astride facing away, leaning back on him
    "torso":    {"pitch": 14, "y": -4.5},
    "head":     {"pitch": -34, "roll": -8},
    "rightArm": {"pitch": -58, "roll": 16, "bend": 22},    # hands braced behind on his legs
    "leftArm":  {"pitch": -58, "roll": -16, "bend": 22},
    "rightLeg": {"pitch": 78, "roll": -34, "bend": 66},
    "leftLeg":  {"pitch": 78, "roll": 34, "bend": 66},
}
REVCOWGIRL_HER_B = {  # bouncing, head thrown back toward him
    "torso":    {"pitch": 22, "y": -6.2, "z": -1.2},
    "head":     {"pitch": -44, "roll": 6},
    "rightArm": {"pitch": -66, "roll": 18, "bend": 30},
    "leftArm":  {"pitch": -66, "roll": -18, "bend": 30},
    "rightLeg": {"pitch": 84, "roll": -38, "bend": 74},
    "leftLeg":  {"pitch": 84, "roll": 38, "bend": 74},
}
REVCOWGIRL_HER_SETTLE = {
    "torso":    {"pitch": 16, "y": -5},
    "head":     {"pitch": -28, "roll": 16},
    "rightArm": {"pitch": -50, "roll": 14, "bend": 18},
    "leftArm":  {"pitch": -50, "roll": -14, "bend": 18},
    "rightLeg": {"pitch": 76, "roll": -30, "bend": 60},
    "leftLeg":  {"pitch": 76, "roll": 30, "bend": 60},
}
REVCOWGIRL_HIM_A = {  # lying under her, looking along her back, hands on her thighs
    "torso":    {"pitch": -89, "y": -3.6},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": -112, "roll": 22, "bend": 52},
    "leftArm":  {"pitch": -112, "roll": -22, "bend": 52},
    "rightLeg": {"pitch": 16, "roll": -16, "bend": 24},
    "leftLeg":  {"pitch": 16, "roll": 16, "bend": 24},
}
REVCOWGIRL_HIM_B = {
    "torso":    {"pitch": -82, "y": -2.6, "z": 1.8},
    "head":     {"pitch": 26, "roll": -6},
    "rightArm": {"pitch": -120, "roll": 26, "bend": 60},
    "leftArm":  {"pitch": -120, "roll": -26, "bend": 60},
    "rightLeg": {"pitch": 22, "roll": -19, "bend": 30},
    "leftLeg":  {"pitch": 22, "roll": 19, "bend": 30},
}
REVCOWGIRL_HIM_SETTLE = {
    "torso":    {"pitch": -88, "y": -3.4},
    "head":     {"pitch": 14, "roll": 11},
    "rightArm": {"pitch": -104, "roll": 20, "bend": 46},
    "leftArm":  {"pitch": -104, "roll": -20, "bend": 46},
    "rightLeg": {"pitch": 14, "roll": -14, "bend": 20},
    "leftLeg":  {"pitch": 14, "roll": 14, "bend": 20},
}

SPOON_HER_A = {  # front spoon, lying on her side facing away, head tucked
    "torso":    {"pitch": -88, "roll": 72, "y": -3.2},
    "head":     {"pitch": -12, "roll": -12},
    "rightArm": {"pitch": 36, "roll": 14, "bend": 64},     # hugging her pillow/front arm
    "leftArm":  {"pitch": 28, "roll": -10, "bend": 56},
    "rightLeg": {"pitch": 36, "roll": -10, "bend": 48},
    "leftLeg":  {"pitch": 32, "roll": 8, "bend": 44},
}
SPOON_HER_B = {  # pushing her hips back into him
    "torso":    {"pitch": -88, "roll": 64, "y": -2.8, "z": -1.4},
    "head":     {"pitch": -20, "roll": -18},
    "rightArm": {"pitch": 44, "roll": 16, "bend": 72},
    "leftArm":  {"pitch": 34, "roll": -12, "bend": 62},
    "rightLeg": {"pitch": 44, "roll": -11, "bend": 58},
    "leftLeg":  {"pitch": 40, "roll": 9, "bend": 54},
}
SPOON_HER_SETTLE = {
    "torso":    {"pitch": -88, "roll": 70, "y": -3.1, "z": -0.6},
    "head":     {"pitch": -14, "roll": -14},
    "rightArm": {"pitch": 38, "roll": 14, "bend": 66},
    "leftArm":  {"pitch": 30, "roll": -10, "bend": 58},
    "rightLeg": {"pitch": 38, "roll": -10, "bend": 50},
    "leftLeg":  {"pitch": 34, "roll": 8, "bend": 46},
}
SPOON_HIM_A = {  # back spoon behind her, same side roll
    "torso":    {"pitch": -88, "roll": 72, "y": -3},
    "head":     {"pitch": -8, "roll": 10},
    "rightArm": {"pitch": 48, "roll": 20, "bend": 78},     # arm around her waist
    "leftArm":  {"pitch": -150, "roll": -14, "bend": 70},  # other arm tucked under his head
    "rightLeg": {"pitch": 34, "roll": -8, "bend": 42},
    "leftLeg":  {"pitch": 30, "roll": 6, "bend": 38},
}
SPOON_HIM_B = {  # gentle thrusting from behind
    "torso":    {"pitch": -88, "roll": 80, "y": -2.6, "z": 2},
    "head":     {"pitch": -14, "roll": 16},
    "rightArm": {"pitch": 56, "roll": 23, "bend": 86},
    "leftArm": {"pitch": -158, "roll": -16, "bend": 76},
    "rightLeg": {"pitch": 42, "roll": -10, "bend": 52},
    "leftLeg":  {"pitch": 38, "roll": 8, "bend": 48},
}
SPOON_HIM_SETTLE = {
    "torso":    {"pitch": -88, "roll": 74, "y": -2.9, "z": 0.8},
    "head":     {"pitch": -10, "roll": 12},
    "rightArm": {"pitch": 50, "roll": 20, "bend": 80},
    "leftArm":  {"pitch": -152, "roll": -14, "bend": 72},
    "rightLeg": {"pitch": 36, "roll": -8, "bend": 44},
    "leftLeg": {"pitch": 32, "roll": 6, "bend": 40},
}

LOTUS_HIM_A = {  # sitting cross-legged upright, holding her on his lap
    "torso":    {"pitch": -6, "y": -6},
    "head":     {"pitch": 10},
    "rightArm": {"pitch": 46, "roll": 18, "bend": 74},     # arms around her back
    "leftArm":  {"pitch": 46, "roll": -18, "bend": 74},
    "rightLeg": {"pitch": 76, "roll": -26, "bend": 104},   # crossed legs
    "leftLeg":  {"pitch": 76, "roll": 26, "bend": 104},
}
LOTUS_HIM_B = {  # swaying with her bounce
    "torso":    {"pitch": -2, "roll": 5, "y": -5.6, "z": 1},
    "head":     {"pitch": 14, "roll": -8},
    "rightArm": {"pitch": 52, "roll": 20, "bend": 80},
    "leftArm": {"pitch": 52, "roll": -20, "bend": 80},
    "rightLeg": {"pitch": 80, "roll": -28, "bend": 110},
    "leftLeg": {"pitch": 80, "roll": 28, "bend": 110},
}
LOTUS_HIM_SETTLE = {
    "torso":    {"pitch": -5, "y": -5.9},
    "head":     {"pitch": 12, "roll": 10},
    "rightArm": {"pitch": 42, "roll": 17, "bend": 68},
    "leftArm":  {"pitch": 42, "roll": -17, "bend": 68},
    "rightLeg": {"pitch": 74, "roll": -25, "bend": 100},
    "leftLeg": {"pitch": 74, "roll": 25, "bend": 100},
}
LOTUS_HER_A = {  # sitting on his lap facing him, arms round his neck
    "torso":    {"pitch": 2, "y": -4.6},
    "head":     {"pitch": -16, "roll": 12},
    "rightArm": {"pitch": 66, "roll": 12, "bend": 84},
    "leftArm":  {"pitch": 66, "roll": -12, "bend": 84},
    "rightLeg": {"pitch": 58, "roll": -20, "bend": 78},    # legs wrapped around him
    "leftLeg":  {"pitch": 58, "roll": 20, "bend": 78},
}
LOTUS_HER_B = {  # bouncing on his lap
    "torso":    {"pitch": 10, "y": -6, "z": 1.4},
    "head":     {"pitch": -26, "roll": -6},
    "rightArm": {"pitch": 72, "roll": 14, "bend": 90},
    "leftArm":  {"pitch": 72, "roll": -14, "bend": 90},
    "rightLeg": {"pitch": 64, "roll": -23, "bend": 86},
    "leftLeg": {"pitch": 64, "roll": 23, "bend": 86},
}
LOTUS_HER_SETTLE = {
    "torso":    {"pitch": 5, "y": -5, "z": 0.6},
    "head":     {"pitch": -14, "roll": 17},
    "rightArm": {"pitch": 58, "roll": 12, "bend": 76},
    "leftArm":  {"pitch": 58, "roll": -12, "bend": 76},
    "rightLeg": {"pitch": 54, "roll": -18, "bend": 70},
    "leftLeg": {"pitch": 54, "roll": 18, "bend": 70},
}

STANDING_HER_A = {  # bent over, leaning hands on the bed/edge in front
    "torso":    {"pitch": 48, "y": -1, "z": 1},
    "head":     {"pitch": -36},                            # looking back up at him
    "rightArm": {"pitch": -64, "roll": 10, "bend": 16},
    "leftArm":  {"pitch": -64, "roll": -10, "bend": 16},
    "rightLeg": {"pitch": -44, "roll": -7, "bend": 10},   # legs straight, countering torso
    "leftLeg":  {"pitch": -44, "roll": 7, "bend": 10},
}
STANDING_HER_B = {  # hips pushed up/back into him
    "torso":    {"pitch": 60, "y": -0.4, "z": 2},
    "head":     {"pitch": -48, "roll": 6},
    "rightArm": {"pitch": -76, "roll": 12, "bend": 22},
    "leftArm":  {"pitch": -76, "roll": -12, "bend": 22},
    "rightLeg": {"pitch": -54, "roll": -8, "bend": 14},
    "leftLeg":  {"pitch": -54, "roll": 8, "bend": 14},
}
STANDING_HER_SETTLE = {
    "torso":    {"pitch": 52, "y": -0.8, "z": 1.2},
    "head":     {"pitch": -30, "roll": 13},
    "rightArm": {"pitch": -58, "roll": 10, "bend": 12},
    "leftArm":  {"pitch": -58, "roll": -10, "bend": 12},
    "rightLeg": {"pitch": -46, "roll": -7, "bend": 8},
    "leftLeg":  {"pitch": -46, "roll": 7, "bend": 8},
}
STANDING_HIM_A = {  # standing behind her, leaning over, hands on her waist
    "torso":    {"pitch": -16},
    "head":     {"pitch": 16},
    "rightArm": {"pitch": 52, "roll": 14, "bend": 30},
    "leftArm":  {"pitch": 52, "roll": -14, "bend": 30},
    "rightLeg": {"pitch": 6, "roll": -9, "bend": 12},
    "leftLeg":  {"pitch": 6, "roll": 9, "bend": 12},
}
STANDING_HIM_B = {  # thrusting forward
    "torso":    {"pitch": -27, "z": 2.2},
    "head":     {"pitch": 22, "roll": -5},
    "rightArm": {"pitch": 60, "roll": 16, "bend": 38},
    "leftArm":  {"pitch": 60, "roll": -16, "bend": 38},
    "rightLeg": {"pitch": 10, "roll": -10, "bend": 18},
    "leftLeg":  {"pitch": 10, "roll": 10, "bend": 18},
}
STANDING_HIM_SETTLE = {
    "torso":    {"pitch": -19, "z": 1},
    "head":     {"pitch": 14, "roll": 10},
    "rightArm": {"pitch": 46, "roll": 13, "bend": 26},
    "leftArm": {"pitch": 46, "roll": -13, "bend": 26},
    "rightLeg": {"pitch": 5, "roll": -9, "bend": 10},
    "leftLeg": {"pitch": 5, "roll": 9, "bend": 10},
}

# (stem, display name, blanket colour, pose A, pose B, settle, "mars"/"venus")
POSITIONS = [
    ("pos-doggy-her", "Поза: Собачка (она)", (198, 40, 64),
     DOGGY_HER_A, DOGGY_HER_B, DOGGY_HER_SETTLE, "venus"),
    ("pos-doggy-him", "Поза: Собачка (он)", (198, 40, 64),
     DOGGY_HIM_A, DOGGY_HIM_B, DOGGY_HIM_SETTLE, "mars"),
    ("pos-cowgirl-her", "Поза: Наездница (она сверху)", (226, 80, 140),
     COWGIRL_HER_A, COWGIRL_HER_B, COWGIRL_HER_SETTLE, "venus"),
    ("pos-cowgirl-him", "Поза: Наездница (он снизу)", (226, 80, 140),
     COWGIRL_HIM_A, COWGIRL_HIM_B, COWGIRL_HIM_SETTLE, "mars"),
    ("pos-reversecowgirl-her", "Поза: Обратная наездница (она сверху)", (150, 60, 180),
     REVCOWGIRL_HER_A, REVCOWGIRL_HER_B, REVCOWGIRL_HER_SETTLE, "venus"),
    ("pos-reversecowgirl-him", "Поза: Обратная наездница (он снизу)", (150, 60, 180),
     REVCOWGIRL_HIM_A, REVCOWGIRL_HIM_B, REVCOWGIRL_HIM_SETTLE, "mars"),
    ("pos-spoon-her", "Поза: Ложки (она спереди)", (52, 93, 198),
     SPOON_HER_A, SPOON_HER_B, SPOON_HER_SETTLE, "venus"),
    ("pos-spoon-him", "Поза: Ложки (он сзади)", (52, 93, 198),
     SPOON_HIM_A, SPOON_HIM_B, SPOON_HIM_SETTLE, "mars"),
    ("pos-lotus-her", "Поза: Лотос (она на коленях)", (200, 150, 40),
     LOTUS_HER_A, LOTUS_HER_B, LOTUS_HER_SETTLE, "venus"),
    ("pos-lotus-him", "Поза: Лотос (он сидя)", (200, 150, 40),
     LOTUS_HIM_A, LOTUS_HIM_B, LOTUS_HIM_SETTLE, "mars"),
    ("pos-standing-her", "Поза: Стоя у кровати (она)", (60, 170, 140),
     STANDING_HER_A, STANDING_HER_B, STANDING_HER_SETTLE, "venus"),
    ("pos-standing-him", "Поза: Стоя у кровати (он)", (60, 170, 140),
     STANDING_HIM_A, STANDING_HIM_B, STANDING_HIM_SETTLE, "mars"),
]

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
    for stem, name, _color, pose_a, pose_b, settle, _symbol in POSITIONS:
        desc = f"18+ - поза для пары: {name}. Включите парную роль той же позы рядом, на той же кровати."
        files[f"{stem}.json"] = build_legacy(name, desc, pose_a, pose_b, settle)
        files[f"{stem}_pal.json"] = build_pal(
            stem.replace("-", "_"), name, desc, pose_a, pose_b, settle)
    for filename, data in files.items():
        (HERE / filename).write_text(json.dumps(data, indent=2) + "\n")
        print("wrote", filename)

    make_icon(HERE / "bed-scene-top.png", (198, 40, 64))
    make_icon(HERE / "bed-scene-bottom.png", (52, 93, 198))
    make_icon(HERE / "couple-boyfriend-top.png", (52, 93, 198), symbol="mars")
    make_icon(HERE / "couple-girlfriend-bottom.png", (226, 80, 140), symbol="venus")
    for stem, _name, color, _a, _b, _s, symbol in POSITIONS:
        make_icon(HERE / f"{stem}.png", color, symbol=symbol)
    print("wrote bed-scene-*.png / couple-*.png / pos-*.png")


if __name__ == "__main__":
    main()
