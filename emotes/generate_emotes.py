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
                                    position library: 28 positions x2 roles
                                    (doggy, cowgirl, spooning, lotus, deep,
                                    scissors, bridge, carry, prone-on-prone,
                                    ...), all on the same tick grid and shared
                                    height anchors; audit with check_compat.py
  ../zips/emotes-for-her.zip        primary flavour, her roles only (+INSTALL.txt)
  ../zips/emotes-for-him.zip        primary flavour, him roles only (+INSTALL.txt)

All emotes loop forever (isLoop, seamless A pose at both ends of the loop
segment): the bounce repeats until the player moves or cancels the emote.

Install ONE flavour per role into  .minecraft/emotes/  (see README.md here).

Tweak the choreography below and re-run:  python3 generate_emotes.py
Rotations are in degrees (legacy) / Bedrock vectors (PAL):
  pitch = bend forward/back, yaw = turn, roll = tilt sideways.
IMPORTANT (realism fix): in the pose tables, torso "y"/"z" are the desired
HIP offset from neutral (0 = hips at rest height), NOT the stored values.
fix_pose() converts them to stored translations with the pitch-arc
compensation (hip = torso + 12*(cos,sin)(pitch)) and moves the leg pivots
to the same hip point, so the torso never detaches from the legs.
Translations are model units (16 = 1 block); PAL uses blocks (offset /16).
"""
import copy
import json
import math
import struct
import uuid
import zipfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMESPACE = uuid.UUID("9e6a3b1d-2c4f-4a7e-8b1d-5e0a6c2f7d3b")  # fixed seed -> stable UUIDs

# ---------------------------------------------------------------- timeline
# 20 ticks = 1 second. Both roles share the same tick times so a pair
# started together stays in sync for the whole seamless loop.
BOUNCE_HALF_PERIOD = 8     # ticks between thrust poses (8 = 0.4s, per bounce)
LOOP_START = 12            # pose reached here; the infinite loop returns to this tick
LOOP_TICKS = BOUNCE_HALF_PERIOD * 16   # 8 full A-B cycles per loop pass (128 ticks)
END_TICK = LOOP_START + LOOP_TICKS     # 140; last keyframe is pose A again (seamless)
STOP_TICK = END_TICK + 12              # fade back to standing after the emote is cancelled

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

# --- Position library: six more couple poses, two roles each ---------------
# Convention (same as above): pose A at tick 12, pose B on the bounce at
# tick 20, then A/B forever. Both roles hit A/B on the same ticks, so any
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

LEGSUP_HER_A = {  # on her back, legs straight up, gripping the headboard/sheets
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": -18, "roll": -8},
    "rightArm": {"pitch": -168, "roll": 20, "bend": 88},
    "leftArm":  {"pitch": -168, "roll": -20, "bend": 88},
    "rightLeg": {"pitch": 82, "roll": -10, "bend": 18},
    "leftLeg":  {"pitch": 82, "roll": 10, "bend": 18},
}
LEGSUP_HER_B = {  # legs pressed down toward her chest on his thrust
    "torso":    {"pitch": -93, "y": -4.4, "z": -1},
    "head":     {"pitch": -26, "roll": 12},
    "rightArm": {"pitch": -168, "roll": 24, "bend": 96},
    "leftArm":  {"pitch": -168, "roll": -24, "bend": 96},
    "rightLeg": {"pitch": 96, "roll": -13, "bend": 34},
    "leftLeg":  {"pitch": 96, "roll": 13, "bend": 34},
}
LEGSUP_HIM_A = {  # on top in a support plank between her raised legs
    "torso":    {"pitch": -82, "y": 0.6},
    "head":     {"pitch": 20},
    "rightArm": {"pitch": -90, "roll": 14, "bend": 10},
    "leftArm":  {"pitch": -90, "roll": -14, "bend": 10},
    "rightLeg": {"pitch": 40, "roll": -18, "bend": 38},
    "leftLeg":  {"pitch": 40, "roll": 18, "bend": 38},
}
LEGSUP_HIM_B = {  # driving down/forward
    "torso":    {"pitch": -70, "y": 2, "z": 2.4},
    "head":     {"pitch": 28, "roll": -5},
    "rightArm": {"pitch": -98, "roll": 17, "bend": 20},
    "leftArm":  {"pitch": -98, "roll": -17, "bend": 20},
    "rightLeg": {"pitch": 50, "roll": -22, "bend": 48},
    "leftLeg":  {"pitch": 50, "roll": 22, "bend": 48},
}

FACE2FACE_HER_A = {  # on her side facing him (rolled +, he rolls -)
    "torso":    {"pitch": -88, "roll": 72, "y": -3.2},
    "head":     {"pitch": -6, "roll": 14},
    "rightArm": {"pitch": 44, "roll": 16, "bend": 66},     # reaching around him
    "leftArm":  {"pitch": 52, "roll": -12, "bend": 74},
    "rightLeg": {"pitch": 42, "roll": -12, "bend": 62},    # legs intertwined with his
    "leftLeg":  {"pitch": 38, "roll": 10, "bend": 58},
}
FACE2FACE_HER_B = {  # rolling into him
    "torso":    {"pitch": -88, "roll": 82, "y": -2.9, "z": 1.2},
    "head":     {"pitch": -12, "roll": 20},
    "rightArm": {"pitch": 52, "roll": 18, "bend": 74},
    "leftArm":  {"pitch": 60, "roll": -14, "bend": 82},
    "rightLeg": {"pitch": 50, "roll": -14, "bend": 72},
    "leftLeg":  {"pitch": 46, "roll": 12, "bend": 68},
}
FACE2FACE_HIM_A = {  # on his side facing her (mirror roll)
    "torso":    {"pitch": -88, "roll": -72, "y": -3},
    "head":     {"pitch": -6, "roll": -14},
    "rightArm": {"pitch": 44, "roll": -16, "bend": 66},
    "leftArm":  {"pitch": 52, "roll": 12, "bend": 74},
    "rightLeg": {"pitch": 42, "roll": 12, "bend": 62},
    "leftLeg":  {"pitch": 38, "roll": -10, "bend": 58},
}
FACE2FACE_HIM_B = {  # rolling into her
    "torso":    {"pitch": -88, "roll": -82, "y": -2.7, "z": 1.2},
    "head":     {"pitch": -12, "roll": -20},
    "rightArm": {"pitch": 52, "roll": -18, "bend": 74},
    "leftArm":  {"pitch": 60, "roll": 14, "bend": 82},
    "rightLeg": {"pitch": 50, "roll": 14, "bend": 72},
    "leftLeg":  {"pitch": 46, "roll": -12, "bend": 68},
}

LAP_HIM_A = {  # sitting on the bed edge, legs dangling, holding her on his lap
    "torso":    {"pitch": -4, "y": -4},
    "head":     {"pitch": 8},
    "rightArm": {"pitch": 48, "roll": 14, "bend": 40},     # hands at her waist
    "leftArm":  {"pitch": 48, "roll": -14, "bend": 40},
    "rightLeg": {"pitch": 84, "roll": -10, "bend": 82},    # thigh forward, shin hanging down
    "leftLeg":  {"pitch": 84, "roll": 10, "bend": 82},
}
LAP_HIM_B = {  # lifting her with the bounce
    "torso":    {"pitch": 0, "roll": 4, "y": -3.6, "z": 1},
    "head":     {"pitch": 12, "roll": -6},
    "rightArm": {"pitch": 54, "roll": 16, "bend": 48},
    "leftArm":  {"pitch": 54, "roll": -16, "bend": 48},
    "rightLeg": {"pitch": 88, "roll": -12, "bend": 88},
    "leftLeg":  {"pitch": 88, "roll": 12, "bend": 88},
}
LAP_HER_A = {  # sitting on his lap facing the same way, leaning back on his chest
    "torso":    {"pitch": 12, "y": -5.2},
    "head":     {"pitch": -26, "roll": 10},
    "rightArm": {"pitch": -42, "roll": 18, "bend": 72},    # arms back around his neck
    "leftArm":  {"pitch": -42, "roll": -18, "bend": 72},
    "rightLeg": {"pitch": 66, "roll": -18, "bend": 84},    # legs dangling astride his lap
    "leftLeg":  {"pitch": 66, "roll": 18, "bend": 84},
}
LAP_HER_B = {  # bouncing on his lap
    "torso":    {"pitch": 18, "y": -6.4, "z": -1},
    "head":     {"pitch": -36, "roll": -6},
    "rightArm": {"pitch": -50, "roll": 20, "bend": 80},
    "leftArm":  {"pitch": -50, "roll": -20, "bend": 80},
    "rightLeg": {"pitch": 72, "roll": -21, "bend": 92},
    "leftLeg":  {"pitch": 72, "roll": 21, "bend": 92},
}

EDGE_HER_A = {  # on her back at the bed edge, hips at the edge, shins hanging, legs spread
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": -28},
    "rightArm": {"pitch": -64, "roll": 22, "bend": 24},    # gripping the edge by her sides
    "leftArm":  {"pitch": -64, "roll": -22, "bend": 24},
    "rightLeg": {"pitch": 6, "roll": -22, "bend": 86},
    "leftLeg":  {"pitch": 6, "roll": 22, "bend": 86},
}
EDGE_HER_B = {  # arching up into him
    "torso":    {"pitch": -93, "y": -4.3, "z": -1.2},
    "head":     {"pitch": -38, "roll": 8},
    "rightArm": {"pitch": -72, "roll": 26, "bend": 32},
    "leftArm":  {"pitch": -72, "roll": -26, "bend": 32},
    "rightLeg": {"pitch": 12, "roll": -26, "bend": 94},
    "leftLeg":  {"pitch": 12, "roll": 26, "bend": 94},
}
EDGE_HIM_A = {  # standing at the bed edge facing her, leaning over her hips
    "torso":    {"pitch": -24, "z": 0.5},
    "head":     {"pitch": 20},
    "rightArm": {"pitch": 56, "roll": 16, "bend": 26},
    "leftArm":  {"pitch": 56, "roll": -16, "bend": 26},
    "rightLeg": {"pitch": 4, "roll": -10, "bend": 10},
    "leftLeg":  {"pitch": 4, "roll": 10, "bend": 10},
}
EDGE_HIM_B = {  # thrusting down/forward
    "torso":    {"pitch": -33, "z": 2.4},
    "head":     {"pitch": 26, "roll": -5},
    "rightArm": {"pitch": 64, "roll": 18, "bend": 34},
    "leftArm":  {"pitch": 64, "roll": -18, "bend": 34},
    "rightLeg": {"pitch": 8, "roll": -11, "bend": 16},
    "leftLeg":  {"pitch": 8, "roll": 11, "bend": 16},
}

PRONE_HER_A = {  # lying face-down, legs spread froggy-style
    "torso":    {"pitch": 88, "y": -2.6},
    "head":     {"pitch": -34},
    "rightArm": {"pitch": 58, "roll": 8, "bend": 82},      # arms folded in front
    "leftArm":  {"pitch": 58, "roll": -8, "bend": 82},
    "rightLeg": {"pitch": 8, "roll": -28, "bend": 68},
    "leftLeg":  {"pitch": 8, "roll": 28, "bend": 68},
}
PRONE_HER_B = {  # hips rolling up into him
    "torso":    {"pitch": 80, "roll": -8, "y": -2.2, "z": 1.6},
    "head":     {"pitch": -44, "roll": 10},
    "rightArm": {"pitch": 64, "roll": 10, "bend": 88},
    "leftArm":  {"pitch": 64, "roll": -10, "bend": 88},
    "rightLeg": {"pitch": 12, "roll": -32, "bend": 76},
    "leftLeg":  {"pitch": 12, "roll": 32, "bend": 76},
}
PRONE_HIM_A = {  # kneeling behind her, leaning low over her back
    "torso":    {"pitch": 28, "y": -1.8},
    "head":     {"pitch": -16},
    "rightArm": {"pitch": -58, "roll": 14, "bend": 20},
    "leftArm":  {"pitch": -58, "roll": -14, "bend": 20},
    "rightLeg": {"pitch": -24, "roll": -9, "bend": 90},    # kneeling
    "leftLeg":  {"pitch": -24, "roll": 9, "bend": 90},
}
PRONE_HIM_B = {  # thrusting forward over her
    "torso":    {"pitch": 40, "y": -1.2, "z": 2.2},
    "head":     {"pitch": -24, "roll": -5},
    "rightArm": {"pitch": -68, "roll": 16, "bend": 28},
    "leftArm":  {"pitch": -68, "roll": -16, "bend": 28},
    "rightLeg": {"pitch": -32, "roll": -10, "bend": 98},
    "leftLeg":  {"pitch": -32, "roll": 10, "bend": 98},
}

WALL_HER_A = {  # standing facing him, one leg raised wrapped around his waist
    "torso":    {"pitch": -6, "y": -0.6},
    "head":     {"pitch": -14, "roll": 8},
    "rightArm": {"pitch": 64, "roll": 12, "bend": 84},     # arms round his neck
    "leftArm":  {"pitch": 64, "roll": -12, "bend": 84},
    "rightLeg": {"pitch": 2, "roll": -4, "bend": 6},       # standing leg
    "leftLeg":  {"pitch": 84, "roll": -12, "bend": 74},    # raised leg around him
}
WALL_HER_B = {  # bouncing with leg wrapped tighter
    "torso":    {"pitch": 0, "y": -1.4, "z": 1},
    "head":     {"pitch": -22, "roll": -6},
    "rightArm": {"pitch": 70, "roll": 14, "bend": 90},
    "leftArm":  {"pitch": 70, "roll": -14, "bend": 90},
    "rightLeg": {"pitch": 4, "roll": -5, "bend": 10},
    "leftLeg":  {"pitch": 90, "roll": -14, "bend": 82},
}
WALL_HIM_A = {  # standing facing her, hands supporting her raised leg/waist
    "torso":    {"pitch": -10},
    "head":     {"pitch": 12},
    "rightArm": {"pitch": 50, "roll": 12, "bend": 34},
    "leftArm":  {"pitch": 50, "roll": -12, "bend": 34},
    "rightLeg": {"pitch": 4, "roll": -10, "bend": 12},
    "leftLeg":  {"pitch": 4, "roll": 10, "bend": 12},
}
WALL_HIM_B = {  # thrusting up into her
    "torso":    {"pitch": -18, "z": 1.8},
    "head":     {"pitch": 18, "roll": -5},
    "rightArm": {"pitch": 58, "roll": 14, "bend": 42},
    "leftArm":  {"pitch": 58, "roll": -14, "bend": 42},
    "rightLeg": {"pitch": 8, "roll": -11, "bend": 18},
    "leftLeg":  {"pitch": 8, "roll": 11, "bend": 18},
}

# --- More positions (16 pairs) ----------------------------------------------
# Shared height anchors so partners line up exactly ("ровно") when both use
# the placement from emotes/README.md — verified by check_compat.py:
#   supine bottom torso y = -3.8, stacked top torso y = +1.2 (delta 5.0),
#   kneeling hip y = -1.6, sitting hip y = -5, standing hip y = 0.
# Timing is identical for every emote in the file: A@12, B@20, A@28, ...

DEEP_HER_A = {  # legs pressed to chest
    "torso":    {"pitch": -90, "y": -3.8},
    "head":     {"pitch": -20, "roll": -8},
    "rightArm": {"pitch": -165, "roll": 20, "bend": 90},
    "leftArm":  {"pitch": -165, "roll": -20, "bend": 90},
    "rightLeg": {"pitch": 108, "roll": -10, "bend": 128},
    "leftLeg":  {"pitch": 108, "roll": 10, "bend": 128},
}
DEEP_HER_B = {
    "torso":    {"pitch": -94, "y": -4.4, "z": -1},
    "head":     {"pitch": -28, "roll": 12},
    "rightArm": {"pitch": -166, "roll": 24, "bend": 98},
    "leftArm":  {"pitch": -166, "roll": -24, "bend": 98},
    "rightLeg": {"pitch": 116, "roll": -12, "bend": 136},
    "leftLeg":  {"pitch": 116, "roll": 12, "bend": 136},
}
DEEP_HIM_A = {  # stacked plank 5.0 above her plane
    "torso":    {"pitch": -80, "y": 1.2},
    "head":     {"pitch": 22},
    "rightArm": {"pitch": -88, "roll": 14, "bend": 12},
    "leftArm":  {"pitch": -88, "roll": -14, "bend": 12},
    "rightLeg": {"pitch": 44, "roll": -20, "bend": 42},
    "leftLeg":  {"pitch": 44, "roll": 20, "bend": 42},
}
DEEP_HIM_B = {
    "torso":    {"pitch": -68, "y": 2.2, "z": 2.4},
    "head":     {"pitch": 30, "roll": -5},
    "rightArm": {"pitch": -97, "roll": 17, "bend": 22},
    "leftArm":  {"pitch": -97, "roll": -17, "bend": 22},
    "rightLeg": {"pitch": 54, "roll": -24, "bend": 52},
    "leftLeg":  {"pitch": 54, "roll": 24, "bend": 52},
}

SCISSORS_HER_A = {  # one leg up-out, one low-out (scissors)
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": -14, "roll": -10},
    "rightArm": {"pitch": -160, "roll": 18, "bend": 85},
    "leftArm":  {"pitch": -160, "roll": -18, "bend": 85},
    "rightLeg": {"pitch": 85, "roll": -38, "bend": 25},
    "leftLeg":  {"pitch": 10, "roll": 18, "bend": 35},
}
SCISSORS_HER_B = {
    "torso":    {"pitch": -93, "y": -4.3, "z": -1},
    "head":     {"pitch": -24, "roll": 14},
    "rightArm": {"pitch": -168, "roll": 22, "bend": 93},
    "leftArm":  {"pitch": -168, "roll": -22, "bend": 93},
    "rightLeg": {"pitch": 94, "roll": -42, "bend": 34},
    "leftLeg":  {"pitch": 16, "roll": 22, "bend": 44},
}
SCISSORS_HIM_A = {
    "torso":    {"pitch": -82, "y": 1.2},
    "head":     {"pitch": 20},
    "rightArm": {"pitch": -90, "roll": 16, "bend": 12},
    "leftArm":  {"pitch": -90, "roll": -16, "bend": 12},
    "rightLeg": {"pitch": 30, "roll": -26, "bend": 30},
    "leftLeg":  {"pitch": 30, "roll": 26, "bend": 30},
}
SCISSORS_HIM_B = {
    "torso":    {"pitch": -70, "y": 2.1, "z": 2.2},
    "head":     {"pitch": 28, "roll": -5},
    "rightArm": {"pitch": -98, "roll": 19, "bend": 22},
    "leftArm":  {"pitch": -98, "roll": -19, "bend": 22},
    "rightLeg": {"pitch": 38, "roll": -30, "bend": 38},
    "leftLeg":  {"pitch": 38, "roll": 30, "bend": 38},
}

STANDINGDOGGY_HER_A = {  # standing bent over, hands on her own knees
    "torso":    {"pitch": 58, "y": -0.8},
    "head":     {"pitch": -38},
    "rightArm": {"pitch": -55, "roll": 8, "bend": 35},
    "leftArm":  {"pitch": -55, "roll": -8, "bend": 35},
    "rightLeg": {"pitch": -52, "roll": -7, "bend": 12},
    "leftLeg":  {"pitch": -52, "roll": 7, "bend": 12},
}
STANDINGDOGGY_HER_B = {
    "torso":    {"pitch": 68, "y": -0.2, "z": 1.8},
    "head":     {"pitch": -45, "roll": 6},
    "rightArm": {"pitch": -64, "roll": 10, "bend": 44},
    "leftArm":  {"pitch": -64, "roll": -10, "bend": 44},
    "rightLeg": {"pitch": -60, "roll": -8, "bend": 18},
    "leftLeg":  {"pitch": -60, "roll": 8, "bend": 18},
}
STANDINGDOGGY_HIM_A = {  # standing behind, hands on her hips
    "torso":    {"pitch": -18},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": 54, "roll": 13, "bend": 30},
    "leftArm":  {"pitch": 54, "roll": -13, "bend": 30},
    "rightLeg": {"pitch": 6, "roll": -9, "bend": 14},
    "leftLeg":  {"pitch": 6, "roll": 9, "bend": 14},
}
STANDINGDOGGY_HIM_B = {
    "torso":    {"pitch": -28, "z": 2.3},
    "head":     {"pitch": 24, "roll": -5},
    "rightArm": {"pitch": 62, "roll": 15, "bend": 40},
    "leftArm":  {"pitch": 62, "roll": -15, "bend": 40},
    "rightLeg": {"pitch": 10, "roll": -10, "bend": 20},
    "leftLeg":  {"pitch": 10, "roll": 10, "bend": 20},
}

COWGIRLLEAN_HER_A = {  # astride, leaning far forward over him, hands by his head
    "torso":    {"pitch": 38, "y": -5},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": 18, "roll": 18, "bend": 15},
    "leftArm":  {"pitch": 18, "roll": -18, "bend": 15},
    "rightLeg": {"pitch": 76, "roll": -32, "bend": 62},
    "leftLeg":  {"pitch": 76, "roll": 32, "bend": 62},
}
COWGIRLLEAN_HER_B = {
    "torso":    {"pitch": 48, "y": -6, "z": 1.6},
    "head":     {"pitch": 26, "roll": 5},
    "rightArm": {"pitch": 26, "roll": 20, "bend": 22},
    "leftArm":  {"pitch": 26, "roll": -20, "bend": 22},
    "rightLeg": {"pitch": 82, "roll": -36, "bend": 70},
    "leftLeg":  {"pitch": 82, "roll": 36, "bend": 70},
}
COWGIRLLEAN_HIM_A = {  # lying under her
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": -8},
    "rightArm": {"pitch": -118, "roll": 24, "bend": 58},
    "leftArm":  {"pitch": -118, "roll": -24, "bend": 58},
    "rightLeg": {"pitch": 16, "roll": -16, "bend": 24},
    "leftLeg":  {"pitch": 16, "roll": 16, "bend": 24},
}
COWGIRLLEAN_HIM_B = {
    "torso":    {"pitch": -83, "y": -2.8, "z": 1.8},
    "head":     {"pitch": -16, "roll": -6},
    "rightArm": {"pitch": -126, "roll": 28, "bend": 66},
    "leftArm":  {"pitch": -126, "roll": -28, "bend": 66},
    "rightLeg": {"pitch": 22, "roll": -19, "bend": 30},
    "leftLeg":  {"pitch": 22, "roll": 19, "bend": 30},
}

REVLEAN_HER_A = {  # astride facing away, leaning back, hands planted behind
    "torso":    {"pitch": -28, "y": -5},
    "head":     {"pitch": -40},
    "rightArm": {"pitch": -78, "roll": 16, "bend": 18},
    "leftArm":  {"pitch": -78, "roll": -16, "bend": 18},
    "rightLeg": {"pitch": 76, "roll": -32, "bend": 62},
    "leftLeg":  {"pitch": 76, "roll": 32, "bend": 62},
}
REVLEAN_HER_B = {
    "torso":    {"pitch": -38, "y": -5.8, "z": -1.4},
    "head":     {"pitch": -45, "roll": 6},
    "rightArm": {"pitch": -86, "roll": 18, "bend": 26},
    "leftArm":  {"pitch": -86, "roll": -18, "bend": 26},
    "rightLeg": {"pitch": 82, "roll": -36, "bend": 70},
    "leftLeg":  {"pitch": 82, "roll": 36, "bend": 70},
}
REVLEAN_HIM_A = {
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": 24},
    "rightArm": {"pitch": -112, "roll": 22, "bend": 52},
    "leftArm":  {"pitch": -112, "roll": -22, "bend": 52},
    "rightLeg": {"pitch": 16, "roll": -16, "bend": 24},
    "leftLeg":  {"pitch": 16, "roll": 16, "bend": 24},
}
REVLEAN_HIM_B = {
    "torso":    {"pitch": -83, "y": -2.8, "z": 1.8},
    "head":     {"pitch": 32, "roll": -6},
    "rightArm": {"pitch": -120, "roll": 26, "bend": 60},
    "leftArm":  {"pitch": -120, "roll": -26, "bend": 60},
    "rightLeg": {"pitch": 22, "roll": -19, "bend": 30},
    "leftLeg":  {"pitch": 22, "roll": 19, "bend": 30},
}

SPOONREV_HER_A = {  # behind him, spooning from behind (side roll +72)
    "torso":    {"pitch": -88, "roll": 72, "y": -3.2},
    "head":     {"pitch": -10, "roll": 12},
    "rightArm": {"pitch": 48, "roll": 20, "bend": 78},     # arm around him
    "leftArm":  {"pitch": -150, "roll": -14, "bend": 70},
    "rightLeg": {"pitch": 34, "roll": -8, "bend": 44},
    "leftLeg":  {"pitch": 30, "roll": 6, "bend": 40},
}
SPOONREV_HER_B = {
    "torso":    {"pitch": -88, "roll": 80, "y": -2.7, "z": 2},
    "head":     {"pitch": -16, "roll": 18},
    "rightArm": {"pitch": 56, "roll": 23, "bend": 86},
    "leftArm":  {"pitch": -158, "roll": -16, "bend": 76},
    "rightLeg": {"pitch": 42, "roll": -10, "bend": 52},
    "leftLeg":  {"pitch": 38, "roll": 8, "bend": 48},
}
SPOONREV_HIM_A = {  # in front of her, side roll +72
    "torso":    {"pitch": -88, "roll": 72, "y": -3.4},
    "head":     {"pitch": -14, "roll": -14},
    "rightArm": {"pitch": 36, "roll": 14, "bend": 64},
    "leftArm":  {"pitch": 28, "roll": -10, "bend": 56},
    "rightLeg": {"pitch": 36, "roll": -10, "bend": 48},
    "leftLeg":  {"pitch": 32, "roll": 8, "bend": 44},
}
SPOONREV_HIM_B = {  # pushing back into her
    "torso":    {"pitch": -88, "roll": 64, "y": -3, "z": -1.4},
    "head":     {"pitch": -20, "roll": -18},
    "rightArm": {"pitch": 44, "roll": 16, "bend": 72},
    "leftArm":  {"pitch": 34, "roll": -12, "bend": 62},
    "rightLeg": {"pitch": 44, "roll": -11, "bend": 58},
    "leftLeg":  {"pitch": 40, "roll": 9, "bend": 54},
}

RECLINE_HIM_A = {  # reclined against the headboard, legs extended
    "torso":    {"pitch": -48, "y": -3},
    "head":     {"pitch": 8},
    "rightArm": {"pitch": -70, "roll": 14, "bend": 20},    # braced behind him
    "leftArm":  {"pitch": -70, "roll": -14, "bend": 20},
    "rightLeg": {"pitch": 78, "roll": -8, "bend": 18},
    "leftLeg":  {"pitch": 78, "roll": 8, "bend": 18},
}
RECLINE_HIM_B = {
    "torso":    {"pitch": -54, "y": -3.4},
    "head":     {"pitch": 12, "roll": -6},
    "rightArm": {"pitch": -78, "roll": 16, "bend": 28},
    "leftArm":  {"pitch": -78, "roll": -16, "bend": 28},
    "rightLeg": {"pitch": 82, "roll": -10, "bend": 24},
    "leftLeg":  {"pitch": 82, "roll": 10, "bend": 24},
}
RECLINE_HER_A = {  # sitting on his lap facing him, leaning into his chest
    "torso":    {"pitch": 14, "y": -5},
    "head":     {"pitch": -18, "roll": 12},
    "rightArm": {"pitch": 62, "roll": 12, "bend": 82},
    "leftArm":  {"pitch": 62, "roll": -12, "bend": 82},
    "rightLeg": {"pitch": 62, "roll": -22, "bend": 80},
    "leftLeg":  {"pitch": 62, "roll": 22, "bend": 80},
}
RECLINE_HER_B = {
    "torso":    {"pitch": 22, "y": -6.2, "z": 1.2},
    "head":     {"pitch": -28, "roll": -6},
    "rightArm": {"pitch": 70, "roll": 14, "bend": 90},
    "leftArm":  {"pitch": 70, "roll": -14, "bend": 90},
    "rightLeg": {"pitch": 68, "roll": -25, "bend": 88},
    "leftLeg":  {"pitch": 68, "roll": 25, "bend": 88},
}

EDGECHAIR_HER_A = {  # sitting on the bed edge facing him, hands braced behind
    "torso":    {"pitch": -6, "y": -4.8},
    "head":     {"pitch": -12},
    "rightArm": {"pitch": -66, "roll": 14, "bend": 18},
    "leftArm":  {"pitch": -66, "roll": -14, "bend": 18},
    "rightLeg": {"pitch": 72, "roll": -14, "bend": 70},    # thighs forward, shins down his sides
    "leftLeg":  {"pitch": 72, "roll": 14, "bend": 70},
}
EDGECHAIR_HER_B = {
    "torso":    {"pitch": 0, "y": -5.8, "z": 1},
    "head":     {"pitch": -22, "roll": 6},
    "rightArm": {"pitch": -74, "roll": 16, "bend": 26},
    "leftArm":  {"pitch": -74, "roll": -16, "bend": 26},
    "rightLeg": {"pitch": 78, "roll": -16, "bend": 78},
    "leftLeg":  {"pitch": 78, "roll": 16, "bend": 78},
}
EDGECHAIR_HIM_A = {  # kneeling on the floor in front of the bed edge
    "torso":    {"pitch": -20, "y": -3.2},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": 52, "roll": 13, "bend": 30},
    "leftArm":  {"pitch": 52, "roll": -13, "bend": 30},
    "rightLeg": {"pitch": 16, "roll": -9, "bend": 92},
    "leftLeg":  {"pitch": 16, "roll": 9, "bend": 92},
}
EDGECHAIR_HIM_B = {
    "torso":    {"pitch": -29, "y": -2.8, "z": 2},
    "head":     {"pitch": 24, "roll": -5},
    "rightArm": {"pitch": 60, "roll": 15, "bend": 40},
    "leftArm":  {"pitch": 60, "roll": -15, "bend": 40},
    "rightLeg": {"pitch": 22, "roll": -10, "bend": 100},
    "leftLeg":  {"pitch": 22, "roll": 10, "bend": 100},
}

BRIDGE_HER_A = {  # back-bridge arch, hips high
    "torso":    {"pitch": -38, "y": 1.5},
    "head":     {"pitch": -42},
    "rightArm": {"pitch": -120, "roll": 14, "bend": 25},   # hands planted by her head
    "leftArm":  {"pitch": -120, "roll": -14, "bend": 25},
    "rightLeg": {"pitch": 48, "roll": -12, "bend": 78},    # feet planted
    "leftLeg":  {"pitch": 48, "roll": 12, "bend": 78},
}
BRIDGE_HER_B = {
    "torso":    {"pitch": -48, "y": 2.4},
    "head":     {"pitch": -45, "roll": 8},
    "rightArm": {"pitch": -110, "roll": 16, "bend": 32},
    "leftArm":  {"pitch": -110, "roll": -16, "bend": 32},
    "rightLeg": {"pitch": 54, "roll": -13, "bend": 86},
    "leftLeg":  {"pitch": 54, "roll": 13, "bend": 86},
}
BRIDGE_HIM_A = {  # kneeling at her hips
    "torso":    {"pitch": -16, "y": -1.6},
    "head":     {"pitch": 20},
    "rightArm": {"pitch": 55, "roll": 13, "bend": 28},
    "leftArm":  {"pitch": 55, "roll": -13, "bend": 28},
    "rightLeg": {"pitch": 14, "roll": -9, "bend": 90},
    "leftLeg":  {"pitch": 14, "roll": 9, "bend": 90},
}
BRIDGE_HIM_B = {
    "torso":    {"pitch": -26, "y": -1, "z": 2.2},
    "head":     {"pitch": 26, "roll": -5},
    "rightArm": {"pitch": 63, "roll": 15, "bend": 36},
    "leftArm":  {"pitch": 63, "roll": -15, "bend": 36},
    "rightLeg": {"pitch": 20, "roll": -10, "bend": 98},
    "leftLeg":  {"pitch": 20, "roll": 10, "bend": 98},
}

CARRY_HER_A = {  # lifted standing, legs wrapped high around him
    "torso":    {"pitch": -8, "y": 5},
    "head":     {"pitch": -20, "roll": 10},
    "rightArm": {"pitch": 64, "roll": 12, "bend": 84},
    "leftArm":  {"pitch": 64, "roll": -12, "bend": 84},
    "rightLeg": {"pitch": 88, "roll": -14, "bend": 88},
    "leftLeg":  {"pitch": 88, "roll": 14, "bend": 88},
}
CARRY_HER_B = {
    "torso":    {"pitch": -2, "y": 4.2},
    "head":     {"pitch": -30, "roll": -6},
    "rightArm": {"pitch": 72, "roll": 14, "bend": 92},
    "leftArm":  {"pitch": 72, "roll": -14, "bend": 92},
    "rightLeg": {"pitch": 94, "roll": -16, "bend": 96},
    "leftLeg":  {"pitch": 94, "roll": 16, "bend": 96},
}
CARRY_HIM_A = {  # standing, holding her up by hips/thighs
    "torso":    {"pitch": -12},
    "head":     {"pitch": 14},
    "rightArm": {"pitch": 46, "roll": 10, "bend": 38},
    "leftArm":  {"pitch": 46, "roll": -10, "bend": 38},
    "rightLeg": {"pitch": 6, "roll": -10, "bend": 16},
    "leftLeg":  {"pitch": 6, "roll": 10, "bend": 16},
}
CARRY_HIM_B = {  # squat-lift bounce
    "torso":    {"pitch": -20, "y": -0.8},
    "head":     {"pitch": 18, "roll": -5},
    "rightArm": {"pitch": 54, "roll": 12, "bend": 46},
    "leftArm":  {"pitch": 54, "roll": -12, "bend": 46},
    "rightLeg": {"pitch": 12, "roll": -11, "bend": 24},
    "leftLeg":  {"pitch": 12, "roll": 11, "bend": 24},
}

ONELEG_HER_A = {  # standing, one leg raised straight up beside him
    "torso":    {"pitch": -12, "y": -0.5},
    "head":     {"pitch": -18, "roll": 8},
    "rightArm": {"pitch": 62, "roll": 12, "bend": 82},
    "leftArm":  {"pitch": 62, "roll": -12, "bend": 82},
    "rightLeg": {"pitch": 2, "roll": -4, "bend": 6},       # standing leg
    "leftLeg":  {"pitch": 120, "roll": -8, "bend": 8},     # raised leg, near straight up
}
ONELEG_HER_B = {
    "torso":    {"pitch": -6, "y": -1.4, "z": 1},
    "head":     {"pitch": -26, "roll": -6},
    "rightArm": {"pitch": 70, "roll": 14, "bend": 90},
    "leftArm":  {"pitch": 70, "roll": -14, "bend": 90},
    "rightLeg": {"pitch": 4, "roll": -5, "bend": 10},
    "leftLeg":  {"pitch": 124, "roll": -9, "bend": 14},
}
ONELEG_HIM_A = {  # standing facing her, one hand supporting her raised leg
    "torso":    {"pitch": -14},
    "head":     {"pitch": 16},
    "rightArm": {"pitch": 58, "roll": 10, "bend": 30},
    "leftArm":  {"pitch": 48, "roll": -12, "bend": 36},
    "rightLeg": {"pitch": 6, "roll": -10, "bend": 14},
    "leftLeg":  {"pitch": 6, "roll": 10, "bend": 14},
}
ONELEG_HIM_B = {
    "torso":    {"pitch": -22, "z": 1.8},
    "head":     {"pitch": 20, "roll": -5},
    "rightArm": {"pitch": 66, "roll": 12, "bend": 38},
    "leftArm":  {"pitch": 56, "roll": -14, "bend": 44},
    "rightLeg": {"pitch": 10, "roll": -11, "bend": 20},
    "leftLeg":  {"pitch": 10, "roll": 11, "bend": 20},
}

SIDESCISSOR_HER_A = {  # side-lying, legs straight scissored across his
    "torso":    {"pitch": -88, "roll": 72, "y": -3.2},
    "head":     {"pitch": -8, "roll": 14},
    "rightArm": {"pitch": 48, "roll": 16, "bend": 70},
    "leftArm":  {"pitch": 42, "roll": -12, "bend": 64},
    "rightLeg": {"pitch": 6, "roll": -16, "bend": 12},
    "leftLeg":  {"pitch": 34, "roll": 12, "bend": 20},
}
SIDESCISSOR_HER_B = {  # scissoring shut
    "torso":    {"pitch": -88, "roll": 82, "y": -2.9, "z": 1.4},
    "head":     {"pitch": -14, "roll": 20},
    "rightArm": {"pitch": 56, "roll": 18, "bend": 78},
    "leftArm":  {"pitch": 50, "roll": -14, "bend": 72},
    "rightLeg": {"pitch": 12, "roll": -19, "bend": 18},
    "leftLeg":  {"pitch": 42, "roll": 14, "bend": 28},
}
SIDESCISSOR_HIM_A = {  # mirror side, scissored opposite
    "torso":    {"pitch": -88, "roll": -72, "y": -3},
    "head":     {"pitch": -8, "roll": -14},
    "rightArm": {"pitch": 48, "roll": -16, "bend": 70},
    "leftArm":  {"pitch": 42, "roll": 12, "bend": 64},
    "rightLeg": {"pitch": 34, "roll": 10, "bend": 20},
    "leftLeg":  {"pitch": 6, "roll": -16, "bend": 12},
}
SIDESCISSOR_HIM_B = {
    "torso":    {"pitch": -88, "roll": -82, "y": -2.7, "z": 1.4},
    "head":     {"pitch": -14, "roll": -20},
    "rightArm": {"pitch": 56, "roll": -18, "bend": 78},
    "leftArm":  {"pitch": 50, "roll": 14, "bend": 72},
    "rightLeg": {"pitch": 42, "roll": 12, "bend": 28},
    "leftLeg":  {"pitch": 12, "roll": -19, "bend": 18},
}

STANDOVER_HER_A = {  # standing bent over the seated him, hands toward his shoulders
    "torso":    {"pitch": 52, "y": -1},
    "head":     {"pitch": 20},
    "rightArm": {"pitch": -58, "roll": 10, "bend": 30},
    "leftArm":  {"pitch": -58, "roll": -10, "bend": 30},
    "rightLeg": {"pitch": -46, "roll": -7, "bend": 10},
    "leftLeg":  {"pitch": -46, "roll": 7, "bend": 10},
}
STANDOVER_HER_B = {
    "torso":    {"pitch": 62, "y": -0.4, "z": 1.8},
    "head":     {"pitch": 28, "roll": 6},
    "rightArm": {"pitch": -66, "roll": 12, "bend": 38},
    "leftArm":  {"pitch": -66, "roll": -12, "bend": 38},
    "rightLeg": {"pitch": -54, "roll": -8, "bend": 16},
    "leftLeg":  {"pitch": -54, "roll": 8, "bend": 16},
}
STANDOVER_HIM_A = {  # sitting on the bed edge under her
    "torso":    {"pitch": -4, "y": -4},
    "head":     {"pitch": -10},
    "rightArm": {"pitch": 50, "roll": 14, "bend": 32},
    "leftArm":  {"pitch": 50, "roll": -14, "bend": 32},
    "rightLeg": {"pitch": 84, "roll": -10, "bend": 82},
    "leftLeg":  {"pitch": 84, "roll": 10, "bend": 82},
}
STANDOVER_HIM_B = {
    "torso":    {"pitch": 2, "y": -3.6, "z": 1},
    "head":     {"pitch": -6, "roll": -6},
    "rightArm": {"pitch": 58, "roll": 16, "bend": 42},
    "leftArm":  {"pitch": 58, "roll": -16, "bend": 42},
    "rightLeg": {"pitch": 88, "roll": -12, "bend": 88},
    "leftLeg":  {"pitch": 88, "roll": 12, "bend": 88},
}

ONSHOULDERS_HER_A = {  # legs folded over his shoulders
    "torso":    {"pitch": -89, "y": -3.8},
    "head":     {"pitch": -20, "roll": -8},
    "rightArm": {"pitch": -165, "roll": 20, "bend": 88},
    "leftArm":  {"pitch": -165, "roll": -20, "bend": 88},
    "rightLeg": {"pitch": 112, "roll": -9, "bend": 96},
    "leftLeg":  {"pitch": 112, "roll": 9, "bend": 96},
}
ONSHOULDERS_HER_B = {
    "torso":    {"pitch": -93, "y": -4.4, "z": -1},
    "head":     {"pitch": -28, "roll": 12},
    "rightArm": {"pitch": -166, "roll": 24, "bend": 96},
    "leftArm":  {"pitch": -166, "roll": -24, "bend": 96},
    "rightLeg": {"pitch": 118, "roll": -10, "bend": 104},
    "leftLeg":  {"pitch": 118, "roll": 10, "bend": 104},
}
ONSHOULDERS_HIM_A = {
    "torso":    {"pitch": -82, "y": 1.2},
    "head":     {"pitch": 24},
    "rightArm": {"pitch": -90, "roll": 14, "bend": 12},
    "leftArm":  {"pitch": -90, "roll": -14, "bend": 12},
    "rightLeg": {"pitch": 46, "roll": -20, "bend": 44},
    "leftLeg":  {"pitch": 46, "roll": 20, "bend": 44},
}
ONSHOULDERS_HIM_B = {
    "torso":    {"pitch": -70, "y": 2.2, "z": 2.4},
    "head":     {"pitch": 32, "roll": -5},
    "rightArm": {"pitch": -98, "roll": 17, "bend": 22},
    "leftArm":  {"pitch": -98, "roll": -17, "bend": 22},
    "rightLeg": {"pitch": 56, "roll": -24, "bend": 54},
    "leftLeg":  {"pitch": 56, "roll": 24, "bend": 54},
}

KNEELBACK_HER_A = {  # kneeling in front, upright, bouncing down into him
    "torso":    {"pitch": -10, "y": -1.6},
    "head":     {"pitch": -22, "roll": 8},
    "rightArm": {"pitch": -48, "roll": 14, "bend": 76},    # arms back around his neck
    "leftArm":  {"pitch": -48, "roll": -14, "bend": 76},
    "rightLeg": {"pitch": 10, "roll": -8, "bend": 90},     # kneeling
    "leftLeg":  {"pitch": 10, "roll": 8, "bend": 90},
}
KNEELBACK_HER_B = {
    "torso":    {"pitch": -2, "y": -2.4},
    "head":     {"pitch": -32, "roll": -6},
    "rightArm": {"pitch": -56, "roll": 16, "bend": 84},
    "leftArm":  {"pitch": -56, "roll": -16, "bend": 84},
    "rightLeg": {"pitch": 16, "roll": -9, "bend": 98},
    "leftLeg":  {"pitch": 16, "roll": 9, "bend": 98},
}
KNEELBACK_HIM_A = {  # kneeling behind her, hands on her hips
    "torso":    {"pitch": -18, "y": -1.6},
    "head":     {"pitch": 18},
    "rightArm": {"pitch": 52, "roll": 13, "bend": 28},
    "leftArm":  {"pitch": 52, "roll": -13, "bend": 28},
    "rightLeg": {"pitch": 18, "roll": -9, "bend": 90},
    "leftLeg":  {"pitch": 18, "roll": 9, "bend": 90},
}
KNEELBACK_HIM_B = {
    "torso":    {"pitch": -28, "y": -1, "z": 2.2},
    "head":     {"pitch": 24, "roll": -5},
    "rightArm": {"pitch": 62, "roll": 15, "bend": 38},
    "leftArm":  {"pitch": 62, "roll": -15, "bend": 38},
    "rightLeg": {"pitch": 24, "roll": -10, "bend": 98},
    "leftLeg":  {"pitch": 24, "roll": 10, "bend": 98},
}

PRONEBONE_HER_A = {  # face-down flat underneath
    "torso":    {"pitch": 89, "y": -3.4},
    "head":     {"pitch": -30},
    "rightArm": {"pitch": 60, "roll": 8, "bend": 80},
    "leftArm":  {"pitch": 60, "roll": -8, "bend": 80},
    "rightLeg": {"pitch": 6, "roll": -20, "bend": 30},
    "leftLeg":  {"pitch": 6, "roll": 20, "bend": 30},
}
PRONEBONE_HER_B = {  # pressed down, rolling with him
    "torso":    {"pitch": 84, "roll": 6, "y": -3, "z": 1.2},
    "head":     {"pitch": -40, "roll": 8},
    "rightArm": {"pitch": 66, "roll": 10, "bend": 86},
    "leftArm":  {"pitch": 66, "roll": -10, "bend": 86},
    "rightLeg": {"pitch": 10, "roll": -23, "bend": 38},
    "leftLeg":  {"pitch": 10, "roll": 23, "bend": 38},
}
PRONEBONE_HIM_A = {  # prone stacked on her back (plane = hers + 4.4)
    "torso":    {"pitch": 84, "y": 1},
    "head":     {"pitch": -24},
    "rightArm": {"pitch": -70, "roll": 14, "bend": 20},
    "leftArm":  {"pitch": -70, "roll": -14, "bend": 20},
    "rightLeg": {"pitch": 10, "roll": -24, "bend": 36},
    "leftLeg":  {"pitch": 10, "roll": 24, "bend": 36},
}
PRONEBONE_HIM_B = {  # rocking thrust prone-on-prone
    "torso":    {"pitch": 76, "roll": -6, "y": 1.8, "z": 2},
    "head":     {"pitch": -34, "roll": -6},
    "rightArm": {"pitch": -78, "roll": 16, "bend": 28},
    "leftArm":  {"pitch": -78, "roll": -16, "bend": 28},
    "rightLeg": {"pitch": 14, "roll": -27, "bend": 44},
    "leftLeg":  {"pitch": 14, "roll": 27, "bend": 44},
}

# (stem, display name, blanket colour, pose A, pose B, "mars"/"venus")
POSITIONS = [
    ("pos-doggy-her", "Поза: Собачка (она)", (198, 40, 64),
     DOGGY_HER_A, DOGGY_HER_B, "venus"),
    ("pos-doggy-him", "Поза: Собачка (он)", (198, 40, 64),
     DOGGY_HIM_A, DOGGY_HIM_B, "mars"),
    ("pos-cowgirl-her", "Поза: Наездница (она сверху)", (226, 80, 140),
     COWGIRL_HER_A, COWGIRL_HER_B, "venus"),
    ("pos-cowgirl-him", "Поза: Наездница (он снизу)", (226, 80, 140),
     COWGIRL_HIM_A, COWGIRL_HIM_B, "mars"),
    ("pos-reversecowgirl-her", "Поза: Обратная наездница (она сверху)", (150, 60, 180),
     REVCOWGIRL_HER_A, REVCOWGIRL_HER_B, "venus"),
    ("pos-reversecowgirl-him", "Поза: Обратная наездница (он снизу)", (150, 60, 180),
     REVCOWGIRL_HIM_A, REVCOWGIRL_HIM_B, "mars"),
    ("pos-spoon-her", "Поза: Ложки (она спереди)", (52, 93, 198),
     SPOON_HER_A, SPOON_HER_B, "venus"),
    ("pos-spoon-him", "Поза: Ложки (он сзади)", (52, 93, 198),
     SPOON_HIM_A, SPOON_HIM_B, "mars"),
    ("pos-lotus-her", "Поза: Лотос (она на коленях)", (200, 150, 40),
     LOTUS_HER_A, LOTUS_HER_B, "venus"),
    ("pos-lotus-him", "Поза: Лотос (он сидя)", (200, 150, 40),
     LOTUS_HIM_A, LOTUS_HIM_B, "mars"),
    ("pos-standing-her", "Поза: Стоя у кровати (она)", (60, 170, 140),
     STANDING_HER_A, STANDING_HER_B, "venus"),
    ("pos-standing-him", "Поза: Стоя у кровати (он)", (60, 170, 140),
     STANDING_HIM_A, STANDING_HIM_B, "mars"),
    ("pos-legsup-her", "Поза: Ноги вверх (она)", (220, 90, 40),
     LEGSUP_HER_A, LEGSUP_HER_B, "venus"),
    ("pos-legsup-him", "Поза: Ноги вверх (он)", (220, 90, 40),
     LEGSUP_HIM_A, LEGSUP_HIM_B, "mars"),
    ("pos-face2face-her", "Поза: Сбоку лицом к лицу (она)", (120, 90, 220),
     FACE2FACE_HER_A, FACE2FACE_HER_B, "venus"),
    ("pos-face2face-him", "Поза: Сбоку лицом к лицу (он)", (120, 90, 220),
     FACE2FACE_HIM_A, FACE2FACE_HIM_B, "mars"),
    ("pos-lap-her", "Поза: На коленях в одну сторону (она)", (210, 140, 60),
     LAP_HER_A, LAP_HER_B, "venus"),
    ("pos-lap-him", "Поза: На коленях в одну сторону (он)", (210, 140, 60),
     LAP_HIM_A, LAP_HIM_B, "mars"),
    ("pos-edge-her", "Поза: На краю кровати (она)", (90, 180, 200),
     EDGE_HER_A, EDGE_HER_B, "venus"),
    ("pos-edge-him", "Поза: На краю кровати (он)", (90, 180, 200),
     EDGE_HIM_A, EDGE_HIM_B, "mars"),
    ("pos-prone-her", "Поза: Лягушка лёжа (она)", (240, 170, 60),
     PRONE_HER_A, PRONE_HER_B, "venus"),
    ("pos-prone-him", "Поза: Лягушка лёжа (он)", (240, 170, 60),
     PRONE_HIM_A, PRONE_HIM_B, "mars"),
    ("pos-wall-her", "Поза: У стены стоя (она)", (180, 80, 120),
     WALL_HER_A, WALL_HER_B, "venus"),
    ("pos-wall-him", "Поза: У стены стоя (он)", (180, 80, 120),
     WALL_HIM_A, WALL_HIM_B, "mars"),
    ("pos-deep-her", "Поза: Глубоко, ноги к груди (она)", (200, 50, 70),
     DEEP_HER_A, DEEP_HER_B, "venus"),
    ("pos-deep-him", "Поза: Глубоко, ноги к груди (он)", (200, 50, 70),
     DEEP_HIM_A, DEEP_HIM_B, "mars"),
    ("pos-scissors-her", "Поза: Ножницы (она)", (240, 120, 60),
     SCISSORS_HER_A, SCISSORS_HER_B, "venus"),
    ("pos-scissors-him", "Поза: Ножницы (он)", (240, 120, 60),
     SCISSORS_HIM_A, SCISSORS_HIM_B, "mars"),
    ("pos-standingdoggy-her", "Поза: Собачка стоя (она)", (110, 190, 90),
     STANDINGDOGGY_HER_A, STANDINGDOGGY_HER_B, "venus"),
    ("pos-standingdoggy-him", "Поза: Собачка стоя (он)", (110, 190, 90),
     STANDINGDOGGY_HIM_A, STANDINGDOGGY_HIM_B, "mars"),
    ("pos-cowgirllean-her", "Поза: Наездница наклонённая (она)", (230, 90, 160),
     COWGIRLLEAN_HER_A, COWGIRLLEAN_HER_B, "venus"),
    ("pos-cowgirllean-him", "Поза: Наездница наклонённая (он)", (230, 90, 160),
     COWGIRLLEAN_HIM_A, COWGIRLLEAN_HIM_B, "mars"),
    ("pos-revlean-her", "Поза: Обратная с опорой назад (она)", (160, 70, 200),
     REVLEAN_HER_A, REVLEAN_HER_B, "venus"),
    ("pos-revlean-him", "Поза: Обратная с опорой назад (он)", (160, 70, 200),
     REVLEAN_HIM_A, REVLEAN_HIM_B, "mars"),
    ("pos-spoonrev-her", "Поза: Ложки наоборот (она сзади)", (70, 130, 220),
     SPOONREV_HER_A, SPOONREV_HER_B, "venus"),
    ("pos-spoonrev-him", "Поза: Ложки наоборот (он спереди)", (70, 130, 220),
     SPOONREV_HIM_A, SPOONREV_HIM_B, "mars"),
    ("pos-recline-her", "Поза: Полусидя у изголовья (она)", (190, 160, 70),
     RECLINE_HER_A, RECLINE_HER_B, "venus"),
    ("pos-recline-him", "Поза: Полусидя у изголовья (он)", (190, 160, 70),
     RECLINE_HIM_A, RECLINE_HIM_B, "mars"),
    ("pos-edgechair-her", "Поза: На краю, он на коленях (она)", (100, 200, 190),
     EDGECHAIR_HER_A, EDGECHAIR_HER_B, "venus"),
    ("pos-edgechair-him", "Поза: На краю, он на коленях (он)", (100, 200, 190),
     EDGECHAIR_HIM_A, EDGECHAIR_HIM_B, "mars"),
    ("pos-bridge-her", "Поза: Мостик (она)", (255, 190, 80),
     BRIDGE_HER_A, BRIDGE_HER_B, "venus"),
    ("pos-bridge-him", "Поза: Мостик (он)", (255, 190, 80),
     BRIDGE_HIM_A, BRIDGE_HIM_B, "mars"),
    ("pos-carry-her", "Поза: На руках стоя (она поднята)", (255, 110, 130),
     CARRY_HER_A, CARRY_HER_B, "venus"),
    ("pos-carry-him", "Поза: На руках стоя (он держит)", (255, 110, 130),
     CARRY_HIM_A, CARRY_HIM_B, "mars"),
    ("pos-oneleg-her", "Поза: Одна нога вверх (она)", (150, 220, 120),
     ONELEG_HER_A, ONELEG_HER_B, "venus"),
    ("pos-oneleg-him", "Поза: Одна нога вверх (он)", (150, 220, 120),
     ONELEG_HIM_A, ONELEG_HIM_B, "mars"),
    ("pos-sidescissor-her", "Поза: Ножницы сбоку (она)", (130, 110, 240),
     SIDESCISSOR_HER_A, SIDESCISSOR_HER_B, "venus"),
    ("pos-sidescissor-him", "Поза: Ножницы сбоку (он)", (130, 110, 240),
     SIDESCISSOR_HIM_A, SIDESCISSOR_HIM_B, "mars"),
    ("pos-standver-her", "Поза: Стоя над сидящим (она)", (90, 200, 160),
     STANDOVER_HER_A, STANDOVER_HER_B, "venus"),
    ("pos-standver-him", "Поза: Стоя над сидящим (он)", (90, 200, 160),
     STANDOVER_HIM_A, STANDOVER_HIM_B, "mars"),
    ("pos-onshoulders-her", "Поза: Ноги на плечах (она)", (220, 60, 120),
     ONSHOULDERS_HER_A, ONSHOULDERS_HER_B, "venus"),
    ("pos-onshoulders-him", "Поза: Ноги на плечах (он)", (220, 60, 120),
     ONSHOULDERS_HIM_A, ONSHOULDERS_HIM_B, "mars"),
    ("pos-kneelback-her", "Поза: Оба на коленях, она спереди (она)", (180, 130, 90),
     KNEELBACK_HER_A, KNEELBACK_HER_B, "venus"),
    ("pos-kneelback-him", "Поза: Оба на коленях, она спереди (он)", (180, 130, 90),
     KNEELBACK_HIM_A, KNEELBACK_HIM_B, "mars"),
    ("pos-pronebone-her", "Поза: Лёжа на животе друг на друге (она)", (240, 150, 90),
     PRONEBONE_HER_A, PRONEBONE_HER_B, "venus"),
    ("pos-pronebone-him", "Поза: Лёжа на животе друг на друге (он)", (240, 150, 90),
     PRONEBONE_HIM_A, PRONEBONE_HIM_B, "mars"),
]

# Bones whose x/y in the legacy format are absolute rest pivots, not offsets.
LEGACY_ABSOLUTE = {"rightLeg": ("x", "y"), "leftLeg": ("x", "y")}

BONES_SNAKE = {  # legacy name -> Blockbench/PAL bone name
    "torso": "torso", "head": "head",
    "rightArm": "right_arm", "leftArm": "left_arm",
    "rightLeg": "right_leg", "leftLeg": "left_leg",
}


def fix_pose(pose):
    """Convert a pose's INTENT (hip offset) into stored legacy values.

    Pose tables below specify torso pitch plus the desired HIP offset
    (torso "y"/"z" = hip displacement from the neutral hip point (12, 0),
    in model units). The torso rotates about the body origin, 12 units
    below the hip, so the stored torso translation must compensate the
    rotation arc or the torso visually detaches from the legs:

        hip = (torso_y + 12*cos(pitch), torso_z + 12*sin(pitch))
        =>  torso_y = hip_y - 12*cos(pitch),  torso_z = hip_z - 12*sin(pitch)

    (Fitted exactly, to ~0.02 units, against the built-in Blender-exported
    "twerk" emote: legZ == torsoZ + 12*sin(pitch) at every keyframe.)
    Legs get the same hip point (x = rest pivot, y = hip_y, z = hip_z) so
    waist and legs always stay connected at any pitch.
    """
    p = copy.deepcopy(pose)
    torso = p.get("torso", {})
    th = math.radians(torso.get("pitch", 0))
    hip_y = 12 + torso.pop("y", 0)   # intent: hip height (rest = 12)
    hip_z = torso.pop("z", 0)        # intent: hip forward/back (rest = 0)
    torso["y"] = round(hip_y - 12 * math.cos(th), 2)
    torso["z"] = round(hip_z - 12 * math.sin(th), 2)
    p["torso"] = torso
    for leg, x_rest in (("rightLeg", -1.9), ("leftLeg", 1.9)):
        if leg in p:
            p[leg].setdefault("x", x_rest)
            p[leg]["y"] = round(hip_y, 2)
            p[leg]["z"] = round(hip_z, 2)
    return p


def bounce_moves(pose_a, pose_b):
    """Infinite loop: tick 0 neutral -> LOOP_START pose A -> A/B bounce only.

    The last keyframe (END_TICK) is pose A again, exactly like at LOOP_START,
    and the emote has isLoop=True with returnTick=LOOP_START, so Emotecraft
    repeats the bounce forever until the player moves/cancels. No settle or
    auto-finish: the duration is endless. Every pose passes through
    fix_pose() so torso/legs stay connected at any pitch.
    """
    moves = []
    moves.append({"tick": 0, "easing": EASING, **fix_pose(NEUTRAL)})
    moves.append({"tick": LOOP_START, "easing": EASING, **fix_pose(pose_a)})
    tick = LOOP_START + BOUNCE_HALF_PERIOD
    thrust_b = True  # first bounce goes to pose B; role B poses are phased to match
    while tick <= END_TICK:
        src = pose_b if thrust_b else pose_a
        moves.append({"tick": tick, "easing": EASING, **fix_pose(src)})
        thrust_b = not thrust_b
        tick += BOUNCE_HALF_PERIOD
    return moves


def build_legacy(name, description, pose_a, pose_b):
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
            "moves": bounce_moves(pose_a, pose_b),
        },
    }


def build_pal(anim_id, name, description, pose_a, pose_b):
    """Same choreography as a Blockbench/GeckoLib animation for PAL loaders."""
    moves = bounce_moves(pose_a, pose_b)
    bones = {}
    for move in moves:
        t = f"{move['tick'] / 20:.2f}"
        for legacy_name, values in move.items():
            if legacy_name in ("tick", "easing"):
                continue
            bone = bones.setdefault(BONES_SNAKE[legacy_name], {})
            rot = [values.get("pitch", 0), values.get("yaw", 0), values.get("roll", 0)]
            bone.setdefault("rotation", {})[t] = {"easing": EASING, "vector": rot}
            # Positions (PAL, in blocks): recover the hip intent from the
            # stored legacy torso values (see fix_pose), then emit the offset
            # that keeps the hips connected in PAL space, where the torso
            # pivot sits at the shoulders (12 units above the hip):
            #   torso offset = (0, dy - 12 + 12*cos(pitch), dz + 12*sin(pitch))
            #   leg offset   = (0, dy, dz)          (hip shift is the leg shift)
            if legacy_name in ("torso", "rightLeg", "leftLeg"):
                torso = move.get("torso", {})
                th = math.radians(torso.get("pitch", 0))
                hip_y = torso.get("y", 0) + 12 * math.cos(th)
                hip_z = torso.get("z", 0) + 12 * math.sin(th)
                dy, dz = hip_y - 12, hip_z
                if legacy_name == "torso":
                    off = [0, dy - 12 + 12 * math.cos(th), dz + 12 * math.sin(th)]
                else:
                    off = [0, dy, dz]
                if any(abs(v) > 0.01 for v in off):
                    bone.setdefault("position", {})[t] = {
                        "easing": EASING,
                        "vector": [round(v / 16, 4) for v in off],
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


# ------------------------------------------------------------------ zip files
def gender_of(stem):
    """'her' for girlfriend/bottom/-her emotes, 'him' for the rest."""
    if "girlfriend" in stem or stem.endswith("-her") or stem.endswith("-bottom"):
        return "her"
    return "him"


INSTALL_TXT = {
    "her": (
        "ЭМОТЫ ДЛЯ ДЕВУШКИ - 30 поз (18+)\n"
        "================================\n\n"
        "КУДА КЛАСТЬ:\n"
        "  Распакуй ВСЁ из этого зипа в папку .minecraft/emotes/\n"
        "  (это папка РЯДОМ с mods/, не внутри неё!).\n"
        "  .json и .png с одинаковым именем должны лежать вместе:\n"
        "  .json = сама анимация, .png = иконка в колесе эмоций.\n\n"
        "ЧТО НУЖНО В mods/ (скачать отдельно, в зипе этого НЕТ):\n"
        "  - Fabric Loader под Minecraft 26.4.1\n"
        "  - Emotecraft 3.6.0 (билд для 26.4)\n"
        "  - PlayerAnimationLibrary\n\n"
        "КАК ИГРАТЬ:\n"
        "  1) Клавиша B - колесо эмоций, позы в All Emotes\n"
        "     (если не видно - включи категорию NSFW в конфиге Emotecraft).\n"
        "  2) Партнёр берёт парный файл *-him из emotes-for-him.zip\n"
        "     с тем же префиксом позы (pos-doggy-her <-> pos-doggy-him).\n"
        "  3) Встаньте по месту позы и запустите эмоты одновременно.\n"
        "     Все лупы бесконечные: крутятся, пока не пойдёшь/не отменишь.\n\n"
        "ТИПИЧНЫЕ ОШИБКИ:\n"
        "  - .json в mods/ = не увидит. Только в emotes/.\n"
        "  - Не клади сюда *_pal.json вместе с обычными - будут дубли.\n"
        "  - Не переименовывай .png - имя должно совпадать с .json.\n"
    ),
    "him": (
        "ЭМОТЫ ДЛЯ ПАРНЯ - 30 поз (18+)\n"
        "==============================\n\n"
        "КУДА КЛАСТЬ:\n"
        "  Распакуй ВСЁ из этого зипа в папку .minecraft/emotes/\n"
        "  (это папка РЯДОМ с mods/, не внутри неё!).\n"
        "  .json и .png с одинаковым именем должны лежать вместе:\n"
        "  .json = сама анимация, .png = иконка в колесе эмоций.\n\n"
        "ЧТО НУЖНО В mods/ (скачать отдельно, в зипе этого НЕТ):\n"
        "  - Fabric Loader под Minecraft 26.4.1\n"
        "  - Emotecraft 3.6.0 (билд для 26.4)\n"
        "  - PlayerAnimationLibrary\n\n"
        "КАК ИГРАТЬ:\n"
        "  1) Клавиша B - колесо эмоций, позы в All Emotes\n"
        "     (если не видно - включи категорию NSFW в конфиге Emotecraft).\n"
        "  2) Партнёрша берёт парный файл *-her из emotes-for-her.zip\n"
        "     с тем же префиксом позы (pos-doggy-him <-> pos-doggy-her).\n"
        "  3) Встаньте по месту позы и запустите эмоты одновременно.\n"
        "     Все лупы бесконечные: крутятся, пока не пойдёшь/не отменишь.\n\n"
        "ТИПИЧНЫЕ ОШИБКИ:\n"
        "  - .json в mods/ = не увидит. Только в emotes/.\n"
        "  - Не клади сюда *_pal.json вместе с обычными - будут дубли.\n"
        "  - Не переименовывай .png - имя должно совпадать с .json.\n"
    ),
}


def write_zips():
    """Write ../zips/emotes-for-her.zip and emotes-for-him.zip (primary flavour)."""
    groups = {"her": [], "him": []}
    for path in sorted(HERE.glob("*.json")):
        if path.name.endswith("_pal.json"):
            continue
        groups[gender_of(path.stem)].append(path.stem)
    zdir = HERE.parent / "zips"
    zdir.mkdir(exist_ok=True)
    for gender, stems in groups.items():
        dest = zdir / f"emotes-for-{gender}.zip"
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            info = zipfile.ZipInfo("INSTALL.txt", date_time=(2026, 12, 31, 0, 0, 0))
            zf.writestr(info, INSTALL_TXT[gender])
            for stem in stems:
                for ext in (".json", ".png"):
                    src = HERE / f"{stem}{ext}"
                    info = zipfile.ZipInfo(src.name, date_time=(2026, 12, 31, 0, 0, 0))
                    zf.writestr(info, src.read_bytes(), zipfile.ZIP_DEFLATED)
        print(f"wrote zips/emotes-for-{gender}.zip ({len(stems)} emotes)")


# -------------------------------------------------------------------- main
def main():
    top_desc = "18+ - lie on a bed and bounce. Pair with 'Bed Scene (Bottom)' on the same bed."
    bot_desc = "18+ - lie on a bed underneath. Pair with 'Bed Scene (Top)' on the same bed."

    boy_desc = "18+ - пара: парень сверху в упоре на руках. В паре с «Пара: Девушка (снизу)» на одной кровати."
    girl_desc = "18+ - пара: девушка снизу, ноги вокруг партнёра. В паре с «Пара: Парень (сверху)» на одной кровати."

    files = {
        "bed-scene-top.json": build_legacy(
            "Bed Scene (Top)", top_desc, TOP_A, TOP_B),
        "bed-scene-bottom.json": build_legacy(
            "Bed Scene (Bottom)", bot_desc, BOTTOM_A, BOTTOM_B),
        "bed-scene-top_pal.json": build_pal(
            "bed_scene_top", "Bed Scene (Top)", top_desc, TOP_A, TOP_B),
        "bed-scene-bottom_pal.json": build_pal(
            "bed_scene_bottom", "Bed Scene (Bottom)", bot_desc, BOTTOM_A, BOTTOM_B),
        "couple-boyfriend-top.json": build_legacy(
            "Пара: Парень (сверху)", boy_desc, BOY_A, BOY_B),
        "couple-girlfriend-bottom.json": build_legacy(
            "Пара: Девушка (снизу)", girl_desc, GIRL_A, GIRL_B),
        "couple-boyfriend-top_pal.json": build_pal(
            "couple_boyfriend_top", "Пара: Парень (сверху)", boy_desc, BOY_A, BOY_B),
        "couple-girlfriend-bottom_pal.json": build_pal(
            "couple_girlfriend_bottom", "Пара: Девушка (снизу)", girl_desc, GIRL_A, GIRL_B),
    }
    for stem, name, _color, pose_a, pose_b, _symbol in POSITIONS:
        desc = f"18+ - поза для пары: {name}. Включите парную роль той же позы рядом, на той же кровати."
        files[f"{stem}.json"] = build_legacy(name, desc, pose_a, pose_b)
        files[f"{stem}_pal.json"] = build_pal(
            stem.replace("-", "_"), name, desc, pose_a, pose_b)
    for filename, data in files.items():
        (HERE / filename).write_text(json.dumps(data, indent=2) + "\n")
        print("wrote", filename)

    make_icon(HERE / "bed-scene-top.png", (198, 40, 64))
    make_icon(HERE / "bed-scene-bottom.png", (52, 93, 198))
    make_icon(HERE / "couple-boyfriend-top.png", (52, 93, 198), symbol="mars")
    make_icon(HERE / "couple-girlfriend-bottom.png", (226, 80, 140), symbol="venus")
    for stem, _name, color, _a, _b, symbol in POSITIONS:
        make_icon(HERE / f"{stem}.png", color, symbol=symbol)
    print("wrote bed-scene-*.png / couple-*.png / pos-*.png")

    write_zips()


if __name__ == "__main__":
    main()
