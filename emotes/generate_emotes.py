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
Rotations are in degrees.  Pose-table conventions (see the big comment
above the tables): torso pitch > 0 bends forward; limb pitch < 0 swings
forward; bend folds knees back (+) / elbows forward (-); torso "y"/"z"
are the desired HIP offset from the rest hip point (0,12,0).
IMPORTANT (v3 FK/IK): fix_pose() builds flat PAL-style bone transforms
from the intent — the torso pivot is placed so the rendered hip point
(12 below the pivot, on the pitch arc) lands exactly on the intent,
leg pivots sit on the hip point, arms/head follow the torso transform —
and IK-solves pitch/roll/bend for limbs with a "plant" target so feet
and hands stay glued to the bed/floor during the thrust bounce.
Legacy JSON stores absolute KAP-frame positions (inverse of PAL's
PlayerAnimatorLoader conversion); PAL flavour stores blocks (/16).
Audit everything (structure, FK contacts, slides, PAL parity, zips)
with:  python3 check_compat.py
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

# =====================================================================
# POSE TABLES v3 (rewritten from v2 after FK review of the old tables)
#
# Conventions (FILE values, i.e. what goes into the JSON verbatim):
#   torso pitch > 0  = bend forward; torso pitch -90 = lying on back,
#                      head toward +Z, feet toward -Z, front facing up.
#   limb pitch  < 0  = swing forward; > 0 = swing backward.
#                      (calibrated on built-in emotes: point.json arm
#                      pitch -89 = arm straight ahead; kazotsky kick
#                      leg pitch -76 = leg kicked forward)
#   bend adds to pitch for the distal segment: knee flexion (heel
#   toward butt) is bend > 0, elbow flexion (forearm forward) bend < 0.
#   roll: right limbs spread outward with roll < 0, left with roll > 0.
#   torso "y"/"z" = desired HIP offset from the rest hip point (0,12,0):
#   hip renders at (0, 12+y, z).  Bed top / floor that the player stands
#   or lies on is model y = 0 in that player's frame (a standing player
#   beside a bed therefore has the bed top at y = +9 in their frame).
#   A limb may carry "plant": an absolute model-space target for the
#   foot/hand.  fix_pose() IK-solves pitch+bend to hit it, so planted
#   limbs do not slide when the hips thrust (pose B reuses the plant).
# =====================================================================

def _limb(pitch=0.0, yaw=0.0, roll=0.0, bend=0.0, plant=None):
    d = {"pitch": pitch, "yaw": yaw, "roll": roll, "bend": bend}
    if plant is not None:
        d["plant"] = plant
    return d


def _pose(tpitch=0, dy=0.0, dz=0.0, tyaw=0, troll=0,
          hpitch=None, hyaw=0, hroll=0,
          rArm=None, lArm=None, rLeg=None, lLeg=None):
    if hpitch is None:
        hpitch = tpitch
    return {
        "torso": {"pitch": tpitch, "yaw": tyaw, "roll": troll, "y": dy, "z": dz},
        "head": {"pitch": hpitch, "yaw": hyaw, "roll": hroll},
        "rightArm": rArm if rArm is not None else _limb(),
        "leftArm": lArm if lArm is not None else _limb(),
        "rightLeg": rLeg if rLeg is not None else _limb(),
        "leftLeg": lLeg if lLeg is not None else _limb(),
    }


def _var(base, **kw):
    """Pose B derived from pose A: hip/torso deltas + limb init overrides.
    Plants are inherited, so planted feet/hands stay glued during thrust."""
    p = copy.deepcopy(base)
    for k, v in kw.items():
        if k == "dy":
            p["torso"]["y"] = round(p["torso"].get("y", 0) + v, 2)
        elif k == "dz":
            p["torso"]["z"] = round(p["torso"].get("z", 0) + v, 2)
        elif k == "tpitch":
            p["torso"]["pitch"] = p["torso"].get("pitch", 0) + v
        elif k == "hpitch":
            p["head"]["pitch"] = v
        elif k == "hroll":
            p["head"]["roll"] = v
        elif k == "hyaw":
            p["head"]["yaw"] = v
        elif k in ("rightLeg", "leftLeg", "rightArm", "leftArm",
                   "rLeg", "lLeg", "rArm", "lArm"):
            p[{"rLeg": "rightLeg", "lLeg": "leftLeg",
               "rArm": "rightArm", "lArm": "leftArm"}.get(k, k)].update(v)
        else:
            raise KeyError(k)
    return p


NEUTRAL = _pose()

# --- Bed Scene: classic missionary pair -----------------------------------
BOTTOM_A = _pose(tpitch=-90, dy=-9, hpitch=-78,
    rLeg=_limb(-130, roll=-14, bend=95, plant=(4.5, 0.4, -5)),
    lLeg=_limb(-130, roll=14, bend=95, plant=(-4.5, 0.4, -5)),
    rArm=_limb(20, roll=-28, bend=-12, plant=(6.5, 0.5, 3)),
    lArm=_limb(20, roll=28, bend=-12, plant=(-6.5, 0.5, 3)))
BOTTOM_B = _var(BOTTOM_A, dy=-0.5, dz=-1.5, tpitch=-4, hpitch=-84, hroll=12)

TOP_A = _pose(tpitch=66, dy=-5.4, hpitch=38,
    rLeg=_limb(-28, roll=-10, bend=112, plant=(3.5, 0.9, 6)),
    lLeg=_limb(-28, roll=10, bend=112, plant=(-3.5, 0.9, 6)),
    rArm=_limb(-16, roll=-14, bend=-16, plant=(6.5, 0.4, -7)),
    lArm=_limb(-16, roll=14, bend=-16, plant=(-6.5, 0.4, -7)))
TOP_B = _var(TOP_A, dy=-1.0, dz=-2.0, tpitch=8, hpitch=46, hroll=-6)

# --- Couple: boyfriend/girlfriend ------------------------------------------
GIRL_A = _pose(tpitch=-90, dy=-9, hpitch=-74,
    rLeg=_limb(-135, roll=-30, bend=85, plant=(4.5, 0.5, -5)),
    lLeg=_limb(-135, roll=30, bend=85, plant=(-4.5, 0.5, -5)),
    rArm=_limb(150, roll=-16, bend=-18, plant=(4.5, 0.5, 14.5)),
    lArm=_limb(150, roll=16, bend=-18, plant=(-4.5, 0.5, 14.5)))
GIRL_B = _var(GIRL_A, dy=-0.6, dz=-1.8, tpitch=-5, hpitch=-82, hroll=-10)

BOY_A = _pose(tpitch=58, dy=-5.4, hpitch=30,
    rLeg=_limb(-24, roll=-10, bend=110, plant=(3.5, 0.9, 6.5)),
    lLeg=_limb(-24, roll=10, bend=110, plant=(-3.5, 0.9, 6.5)),
    rArm=_limb(-8, roll=-12, bend=-6, plant=(6.5, 0.4, -6)),
    lArm=_limb(-8, roll=12, bend=-6, plant=(-6.5, 0.4, -6)))
BOY_B = _var(BOY_A, dy=-1.0, dz=-2.2, tpitch=9, hpitch=40)

# --- Doggy ------------------------------------------------------------------
DOGGY_HER_A = _pose(tpitch=72, dy=-5.2, hpitch=30,
    rLeg=_limb(-18, roll=-8, bend=102, plant=(3.2, 0.9, 5.5)),
    lLeg=_limb(-18, roll=8, bend=102, plant=(-3.2, 0.9, 5.5)),
    rArm=_limb(-6, roll=-10, bend=-34, plant=(5.5, 0.4, -8.5)),
    lArm=_limb(-6, roll=10, bend=-34, plant=(-5.5, 0.4, -8.5)))
DOGGY_HER_B = _var(DOGGY_HER_A, dy=0.6, dz=1.8, tpitch=6, hpitch=38, hroll=6)

DOGGY_HIM_A = _pose(tpitch=18, dy=-5.4, hpitch=2,
    rLeg=_limb(-14, roll=-8, bend=106, plant=(3.5, 0.9, 5.5)),
    lLeg=_limb(-14, roll=8, bend=106, plant=(-3.5, 0.9, 5.5)),
    rArm=_limb(-26, roll=-12, bend=-20, plant=(4.5, 7.0, -7)),
    lArm=_limb(-26, roll=12, bend=-20, plant=(-4.5, 7.0, -7)))
DOGGY_HIM_B = _var(DOGGY_HIM_A, dy=0.4, dz=-1.8, tpitch=7, hpitch=10)

# --- Cowgirl ---------------------------------------------------------------
COWGIRL_HER_A = _pose(tpitch=12, dy=-4.5, hpitch=0,
    rLeg=_limb(-55, roll=-20, bend=78, plant=(6.5, 0.4, -1)),
    lLeg=_limb(-55, roll=20, bend=78, plant=(-6.5, 0.4, -1)),
    rArm=_limb(-32, roll=-8, bend=-32, plant=(3.5, 6.5, -6)),
    lArm=_limb(-32, roll=8, bend=-32, plant=(-3.5, 6.5, -6)))
COWGIRL_HER_B = _var(COWGIRL_HER_A, dy=-0.9, dz=1.2, tpitch=7, hpitch=8)

COWGIRL_HIM_A = _pose(tpitch=-90, dy=-9, hpitch=-80,
    rLeg=_limb(-82, roll=-24, bend=12, plant=(5, 0.4, -10.5)),
    lLeg=_limb(-82, roll=24, bend=12, plant=(-5, 0.4, -10.5)),
    rArm=_limb(-115, roll=-10, bend=-25, plant=(5.5, 5.5, -1.5)),
    lArm=_limb(-115, roll=10, bend=-25, plant=(-5.5, 5.5, -1.5)))
COWGIRL_HIM_B = _var(COWGIRL_HIM_A, dy=0.7, dz=-0.8, tpitch=5, hpitch=-74)

# --- Reverse cowgirl --------------------------------------------------------
REVCOWGIRL_HER_A = _pose(tpitch=-14, dy=-4.8, hpitch=-34,
    rLeg=_limb(-55, roll=-20, bend=78, plant=(6.5, 0.4, -1)),
    lLeg=_limb(-55, roll=20, bend=78, plant=(-6.5, 0.4, -1)),
    rArm=_limb(25, roll=-18, bend=-16, plant=(5.5, 5.5, 2.5)),
    lArm=_limb(25, roll=18, bend=-16, plant=(-5.5, 5.5, 2.5)))
REVCOWGIRL_HER_B = _var(REVCOWGIRL_HER_A, dy=-0.7, dz=1.0, tpitch=-6, hpitch=-42, hroll=8)

REVCOWGIRL_HIM_A = _pose(tpitch=-90, dy=-9, hpitch=-82,
    rLeg=_limb(-82, roll=-24, bend=12, plant=(5, 0.4, -10.5)),
    lLeg=_limb(-82, roll=24, bend=12, plant=(-5, 0.4, -10.5)),
    rArm=_limb(-112, roll=-10, bend=-30, plant=(5, 5.5, -1.5)),
    lArm=_limb(-112, roll=10, bend=-30, plant=(-5, 5.5, -1.5)))
REVCOWGIRL_HIM_B = _var(REVCOWGIRL_HIM_A, dy=0.6, tpitch=4, hpitch=-76)

# --- Spoon (side-lying, him behind) -----------------------------------------
SPOON_HER_A = _pose(tpitch=-88, tyaw=90, dy=-7.4, hpitch=-74, hyaw=90,
    rLeg=_limb(-52, roll=-8, bend=84, plant=(3.0, 0.5, -3)),
    lLeg=_limb(-38, roll=8, bend=96, plant=(-3.0, 0.5, -2)),
    rArm=_limb(-15, roll=-10, bend=-20, plant=(2.5, 0.4, 3.5)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
SPOON_HER_B = _var(SPOON_HER_A, dy=-0.3, dz=1.4, tpitch=-3)

SPOON_HIM_A = _pose(tpitch=-88, tyaw=90, dy=-7.4, hpitch=-74, hyaw=90,
    rLeg=_limb(-58, roll=-8, bend=72, plant=(3.0, 0.8, -3.5)),
    lLeg=_limb(-76, roll=8, bend=30, plant=(-3.2, 0.6, -6)),
    rArm=_limb(-25, roll=-10, bend=-30, plant=(3, 1, 2)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
SPOON_HIM_B = _var(SPOON_HIM_A, dy=0.3, dz=-1.4, tpitch=3)

# --- Lotus ------------------------------------------------------------------
LOTUS_HIM_A = _pose(tpitch=-4, dy=-8.5, hpitch=4,
    rLeg=_limb(-75, roll=-38, bend=140),
    lLeg=_limb(-75, roll=38, bend=140),
    rArm=_limb(-34, roll=-10, bend=-30, plant=(4.2, 4.5, -5)),
    lArm=_limb(-34, roll=10, bend=-30, plant=(-4.2, 4.5, -5)))
LOTUS_HIM_B = _var(LOTUS_HIM_A, dy=0.3, tpitch=-5, hroll=5)

LOTUS_HER_A = _pose(tpitch=16, dy=-4.8, hpitch=30,
    rLeg=_limb(-60, roll=-36, bend=106, plant=(5, 0.4, 0)),
    lLeg=_limb(-60, roll=36, bend=106, plant=(-5, 0.4, 0)),
    rArm=_limb(-92, roll=-16, bend=-58, plant=(3.2, 10.5, 2.5)),
    lArm=_limb(-92, roll=16, bend=-58, plant=(-3.2, 10.5, 2.5)))
LOTUS_HER_B = _var(LOTUS_HER_A, dy=-0.7, dz=1.0, tpitch=6, hpitch=36)

# --- Standing by the bed (floor frame; bed top y=+9) ------------------------
STANDING_HER_A = _pose(tpitch=52, dy=0, hpitch=22,
    rLeg=_limb(8, roll=-6, bend=5, plant=(3, 0.3, 1.2)),
    lLeg=_limb(8, roll=6, bend=5, plant=(-3, 0.3, 1.2)),
    rArm=_limb(-34, roll=-10, bend=-22, plant=(5, 9.3, -9)),
    lArm=_limb(-34, roll=10, bend=-22, plant=(-5, 9.3, -9)))
STANDING_HER_B = _var(STANDING_HER_A, dy=-0.5, dz=1.6, tpitch=7, hpitch=28)

STANDING_HIM_A = _pose(tpitch=16, dy=0, hpitch=2,
    rLeg=_limb(6, roll=-7, bend=4, plant=(3.2, 0.3, 2.2)),
    lLeg=_limb(2, roll=7, bend=4, plant=(-3.2, 0.3, -0.5)),
    rArm=_limb(-28, roll=-12, bend=-18, plant=(4.5, 11, -5)),
    lArm=_limb(-28, roll=12, bend=-18, plant=(-4.5, 11, -5)))
STANDING_HIM_B = _var(STANDING_HIM_A, dy=-0.4, dz=-1.8, tpitch=7, hpitch=8)

# --- Legs up ----------------------------------------------------------------
LEGSUP_HER_A = _pose(tpitch=-90, dy=-9, hpitch=-72,
    rLeg=_limb(-165, roll=-14, bend=18),
    lLeg=_limb(-165, roll=14, bend=18),
    rArm=_limb(48, roll=-24, bend=-14, plant=(5.5, 0.5, 13)),
    lArm=_limb(48, roll=24, bend=-14, plant=(-5.5, 0.5, 13)))
LEGSUP_HER_B = _var(LEGSUP_HER_A, dy=-0.5, dz=-1.0, tpitch=-5, hpitch=-80,
    rLeg={"pitch": -140, "bend": 45}, lLeg={"pitch": -140, "bend": 45})

LEGSUP_HIM_A = _pose(tpitch=58, dy=-4.6, hpitch=34,
    rLeg=_limb(-22, roll=-10, bend=112, plant=(3.5, 0.8, 6)),
    lLeg=_limb(-22, roll=10, bend=112, plant=(-3.5, 0.8, 6)),
    rArm=_limb(-20, roll=-12, bend=-20, plant=(5.5, 6, -6)),
    lArm=_limb(-20, roll=12, bend=-20, plant=(-5.5, 6, -6)))
LEGSUP_HIM_B = _var(LEGSUP_HIM_A, dy=-0.9, dz=-2.0, tpitch=7, hpitch=42)

# --- Face to face, side-lying -----------------------------------------------
FACE2FACE_HER_A = _pose(tpitch=-88, tyaw=90, dy=-7.6, hpitch=-72, hyaw=90,
    rLeg=_limb(-48, roll=-8, bend=82, plant=(3, 0.5, -3)),
    lLeg=_limb(-62, roll=8, bend=66, plant=(-3, 0.5, -4)),
    rArm=_limb(-15, roll=-10, bend=-20, plant=(2.5, 0.4, 3.5)),
    lArm=_limb(-35, roll=10, bend=-40, plant=(4, 4.5, 1)))
FACE2FACE_HER_B = _var(FACE2FACE_HER_A, dy=-0.3, dz=1.2)

FACE2FACE_HIM_A = _pose(tpitch=-88, tyaw=90, dy=-7.6, hpitch=-74, hyaw=90,
    rLeg=_limb(-68, roll=-8, bend=48, plant=(3, 0.6, -5)),
    lLeg=_limb(-40, roll=8, bend=88, plant=(-3, 0.5, -3)),
    rArm=_limb(-20, roll=-12, bend=-25, plant=(3, 2, 4)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
FACE2FACE_HIM_B = _var(FACE2FACE_HIM_A, dy=0.3, dz=-1.2)

# --- Lap, same direction (he sits on bed edge) ------------------------------
LAP_HIM_A = _pose(tpitch=-6, dy=-8.8, hpitch=4,
    rLeg=_limb(-88, roll=-6, bend=82, plant=(3.2, -2.5, -5.5)),
    lLeg=_limb(-88, roll=6, bend=82, plant=(-3.2, -2.5, -5.5)),
    rArm=_limb(-52, roll=-12, bend=-30, plant=(4.5, 5.5, -4)),
    lArm=_limb(-52, roll=12, bend=-30, plant=(-4.5, 5.5, -4)))
LAP_HIM_B = _var(LAP_HIM_A, dy=0.4, tpitch=-9)

LAP_HER_A = _pose(tpitch=-18, dy=-5.2, hpitch=-40,
    rLeg=_limb(-72, roll=-18, bend=62, plant=(4.5, -4.5, -2)),
    lLeg=_limb(-72, roll=18, bend=62, plant=(-4.5, -4.5, -2)),
    rArm=_limb(-35, roll=-10, bend=-20, plant=(5.5, 7, -0.5)),
    lArm=_limb(-35, roll=10, bend=-20, plant=(-5.5, 7, -0.5)))
LAP_HER_B = _var(LAP_HER_A, dy=-0.7, dz=0.8, tpitch=-4, hpitch=-46)

# --- Bed edge (her on back at edge; him standing, floor frame) --------------
EDGE_HER_A = _pose(tpitch=-90, dy=-9, hpitch=-76,
    rLeg=_limb(-78, roll=-16, bend=72, plant=(4.5, -6.5, -6)),
    lLeg=_limb(-78, roll=16, bend=72, plant=(-4.5, -6.5, -6)),
    rArm=_limb(18, roll=-28, bend=-12, plant=(6.5, 0.5, 3)),
    lArm=_limb(18, roll=28, bend=-12, plant=(-6.5, 0.5, 3)))
EDGE_HER_B = _var(EDGE_HER_A, dy=-0.5, dz=0.8, tpitch=-5, hpitch=-82)

EDGE_HIM_A = _pose(tpitch=24, dy=0, hpitch=6,
    rLeg=_limb(6, roll=-7, bend=5, plant=(3.2, 0.3, 1.2)),
    lLeg=_limb(3, roll=7, bend=5, plant=(-3.2, 0.3, 0.2)),
    rArm=_limb(-32, roll=-12, bend=-16, plant=(4.5, 11, -6)),
    lArm=_limb(-32, roll=12, bend=-16, plant=(-4.5, 11, -6)))
EDGE_HIM_B = _var(EDGE_HIM_A, dy=-0.5, dz=-1.8, tpitch=7, hpitch=12)

# --- Prone, froggy ----------------------------------------------------------
PRONE_HER_A = _pose(tpitch=90, dy=-9.2, hpitch=78,
    rLeg=_limb(-85, roll=-50, bend=95, plant=(6, 1, 5)),
    lLeg=_limb(-85, roll=50, bend=95, plant=(-6, 1, 5)),
    rArm=_limb(28, roll=-18, bend=-10, plant=(5.5, 0.4, -9)),
    lArm=_limb(28, roll=18, bend=-10, plant=(-5.5, 0.4, -9)))
PRONE_HER_B = _var(PRONE_HER_A, dy=0.6, dz=1.2, tpitch=-6, hpitch=72)

PRONE_HIM_A = _pose(tpitch=55, dy=-5.6, hpitch=26,
    rLeg=_limb(-20, roll=-9, bend=108, plant=(3.5, 0.9, 5.5)),
    lLeg=_limb(-20, roll=9, bend=108, plant=(-3.5, 0.9, 5.5)),
    rArm=_limb(-18, roll=-14, bend=-20, plant=(6.5, 0.4, -6)),
    lArm=_limb(-18, roll=14, bend=-20, plant=(-6.5, 0.4, -6)))
PRONE_HIM_B = _var(PRONE_HIM_A, dy=0.6, dz=-2.0, tpitch=8, hpitch=34)

# --- Standing at wall -------------------------------------------------------
WALL_HER_A = _pose(tpitch=-10, dy=0, hpitch=-20,
    lLeg=_limb(8, roll=8, bend=5, plant=(-3, 0.3, 2)),
    rLeg=_limb(-64, roll=-10, bend=60, plant=(3.5, 8, 5)),
    rArm=_limb(-96, roll=-14, bend=-64, plant=(3, 20, -5)),
    lArm=_limb(-96, roll=14, bend=-64, plant=(-3, 20, -5)))
WALL_HER_B = _var(WALL_HER_A, dy=-0.5, tpitch=-3, hpitch=-26, hroll=8)

WALL_HIM_A = _pose(tpitch=14, dy=0, hpitch=0,
    rLeg=_limb(5, roll=-7, bend=4, plant=(3.2, 0.3, 1.2)),
    lLeg=_limb(5, roll=7, bend=4, plant=(-3.2, 0.3, 1.2)),
    rArm=_limb(-44, roll=-12, bend=-26, plant=(4, 12, -5)),
    lArm=_limb(-58, roll=14, bend=-22, plant=(-5, 15, -4)))
WALL_HIM_B = _var(WALL_HIM_A, dy=-0.4, dz=-1.5, tpitch=6, hpitch=6)

# --- Deep (legs pressed to chest) -------------------------------------------
DEEP_HER_A = _pose(tpitch=-90, dy=-9, hpitch=-52,
    rLeg=_limb(-118, roll=-10, bend=128, plant=(3, 0.5, -4.5)),
    lLeg=_limb(-118, roll=10, bend=128, plant=(-3, 0.5, -4.5)),
    rArm=_limb(142, roll=-18, bend=-16, plant=(4.5, 0.5, 14.5)),
    lArm=_limb(142, roll=18, bend=-16, plant=(-4.5, 0.5, 14.5)))
DEEP_HER_B = _var(DEEP_HER_A, dy=-0.5, dz=-0.8, tpitch=-5, hpitch=-60)

DEEP_HIM_A = _pose(tpitch=52, dy=-5.0, hpitch=28,
    rLeg=_limb(-24, roll=-10, bend=112, plant=(3.5, 0.8, 6)),
    lLeg=_limb(-24, roll=10, bend=112, plant=(-3.5, 0.8, 6)),
    rArm=_limb(-20, roll=-12, bend=-20, plant=(5.5, 4.5, -4)),
    lArm=_limb(-20, roll=12, bend=-20, plant=(-5.5, 4.5, -4)))
DEEP_HIM_B = _var(DEEP_HIM_A, dy=-0.9, dz=-2.0, tpitch=8, hpitch=36)

# --- Scissors ---------------------------------------------------------------
SCISSORS_HER_A = _pose(tpitch=-90, dy=-9, hpitch=-76,
    rLeg=_limb(-94, roll=-42, bend=18),
    lLeg=_limb(-80, roll=34, bend=18, plant=(-7, 0.5, -8)),
    rArm=_limb(20, roll=-26, bend=-12, plant=(6.5, 0.5, 3)),
    lArm=_limb(20, roll=26, bend=-12, plant=(-6.5, 0.5, 3)))
SCISSORS_HER_B = _var(SCISSORS_HER_A, dy=-0.5, dz=-1.2, tpitch=-4, hpitch=-82,
    rLeg={"pitch": -100, "bend": 26}, lLeg={"pitch": -78, "bend": 30})

SCISSORS_HIM_A = _pose(tpitch=62, dy=-5.2, hpitch=36,
    rLeg=_limb(-20, roll=-10, bend=110, plant=(3.5, 0.8, 5.5)),
    lLeg=_limb(-30, roll=14, bend=96, plant=(-3.8, 0.8, 4.5)),
    rArm=_limb(-16, roll=-14, bend=-18, plant=(6.5, 0.4, -6)),
    lArm=_limb(-16, roll=14, bend=-18, plant=(-6.5, 0.4, -5)))
SCISSORS_HIM_B = _var(SCISSORS_HIM_A, dy=-0.8, dz=-1.8, tpitch=7, hpitch=44)

# --- Standing doggy (bent over, hands on knees) ------------------------------
STANDINGDOGGY_HER_A = _pose(tpitch=58, dy=-0.3, hpitch=20,
    rLeg=_limb(-14, roll=-6, bend=16, plant=(3, 0.3, 1.5)),
    lLeg=_limb(-14, roll=6, bend=16, plant=(-3, 0.3, 1.5)),
    rArm=_limb(-30, roll=-8, bend=-16, plant=(3.4, 9.5, -4)),
    lArm=_limb(-30, roll=8, bend=-16, plant=(-3.4, 9.5, -4)))
STANDINGDOGGY_HER_B = _var(STANDINGDOGGY_HER_A, dy=0.4, dz=1.8, tpitch=7, hpitch=26,
    rArm={"plant": (3.4, 10, -4)}, lArm={"plant": (-3.4, 10, -4)})

STANDINGDOGGY_HIM_A = _pose(tpitch=20, dy=0, hpitch=4,
    rLeg=_limb(7, roll=-7, bend=5, plant=(3.2, 0.3, 3)),
    lLeg=_limb(3, roll=7, bend=5, plant=(-3.2, 0.3, 0.8)),
    rArm=_limb(-30, roll=-12, bend=-16, plant=(4.5, 11, -4.5)),
    lArm=_limb(-30, roll=12, bend=-16, plant=(-4.5, 11, -4.5)))
STANDINGDOGGY_HIM_B = _var(STANDINGDOGGY_HIM_A, dy=-0.4, dz=-1.8, tpitch=7, hpitch=10)

# --- Leaning cowgirl ---------------------------------------------------------
COWGIRLLEAN_HER_A = _pose(tpitch=38, dy=-5.0, hpitch=10,
    rLeg=_limb(-55, roll=-18, bend=76, plant=(6.5, 0.4, -1)),
    lLeg=_limb(-55, roll=18, bend=76, plant=(-6.5, 0.4, -1)),
    rArm=_limb(-30, roll=-12, bend=-20, plant=(5, 4.5, -5)),
    lArm=_limb(-30, roll=12, bend=-20, plant=(-5, 4.5, -5)))
COWGIRLLEAN_HER_B = _var(COWGIRLLEAN_HER_A, dy=-0.8, dz=1.2, tpitch=7, hpitch=16)

COWGIRLLEAN_HIM_A = _pose(tpitch=-90, dy=-9, hpitch=-80,
    rLeg=_limb(-82, roll=-24, bend=12, plant=(5, 0.4, -10.5)),
    lLeg=_limb(-82, roll=24, bend=12, plant=(-5, 0.4, -10.5)),
    rArm=_limb(-115, roll=-10, bend=-25, plant=(5.5, 5.5, -1.5)),
    lArm=_limb(-115, roll=10, bend=-25, plant=(-5.5, 5.5, -1.5)))
COWGIRLLEAN_HIM_B = _var(COWGIRLLEAN_HIM_A, dy=0.7, tpitch=5, hpitch=-74)

# --- Reverse lean-back -------------------------------------------------------
REVLEAN_HER_A = _pose(tpitch=-22, dy=-4.8, hpitch=-52,
    rLeg=_limb(-55, roll=-18, bend=76, plant=(6.5, 0.4, -1)),
    lLeg=_limb(-55, roll=18, bend=76, plant=(-6.5, 0.4, -1)),
    rArm=_limb(30, roll=-20, bend=-14, plant=(6, 5.5, 3)),
    lArm=_limb(30, roll=20, bend=-14, plant=(-6, 5.5, 3)))
REVLEAN_HER_B = _var(REVLEAN_HER_A, dy=-0.7, dz=1.0, tpitch=-6, hpitch=-58)

REVLEAN_HIM_A = _pose(tpitch=-90, dy=-9, hpitch=-84,
    rLeg=_limb(-82, roll=-24, bend=12, plant=(5, 0.4, -10.5)),
    lLeg=_limb(-82, roll=24, bend=12, plant=(-5, 0.4, -10.5)),
    rArm=_limb(-104, roll=-10, bend=-36, plant=(4, 6.2, -1)),
    lArm=_limb(-104, roll=10, bend=-36, plant=(-4, 6.2, -1)))
REVLEAN_HIM_B = _var(REVLEAN_HIM_A, dy=0.6, tpitch=4, hpitch=-78)

# --- Reverse spoon (her behind, facing his back) -----------------------------
SPOONREV_HER_A = _pose(tpitch=-88, tyaw=90, dy=-7.5, hpitch=-72, hyaw=90,
    rLeg=_limb(-44, roll=-8, bend=88, plant=(3.2, 0.6, -2.5)),
    lLeg=_limb(-58, roll=8, bend=70, plant=(-3.2, 0.6, -4)),
    rArm=_limb(-25, roll=-10, bend=-30, plant=(3, 1, 2)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
SPOONREV_HER_B = _var(SPOONREV_HER_A, dy=-0.3, dz=1.2)

SPOONREV_HIM_A = _pose(tpitch=-88, tyaw=90, dy=-7.8, hpitch=-70, hyaw=90,
    rLeg=_limb(-52, roll=-8, bend=84, plant=(3, 0.5, -3)),
    lLeg=_limb(-36, roll=8, bend=98, plant=(-3, 0.5, -2)),
    rArm=_limb(-15, roll=-10, bend=-20, plant=(2.5, 0.4, 3.5)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
SPOONREV_HIM_B = _var(SPOONREV_HIM_A, dy=0.3, dz=-1.2)

# --- Reclined lap (he reclines, she astride facing him) ----------------------
RECLINE_HIM_A = _pose(tpitch=-32, dy=-8.6, hpitch=-44,
    rLeg=_limb(-84, roll=-10, bend=16, plant=(4, 0.4, -10)),
    lLeg=_limb(-84, roll=10, bend=16, plant=(-4, 0.4, -10)),
    rArm=_limb(28, roll=-30, bend=-14, plant=(6.5, 0.5, 4)),
    lArm=_limb(28, roll=30, bend=-14, plant=(-6.5, 0.5, 4)))
RECLINE_HIM_B = _var(RECLINE_HIM_A, dy=0.5, tpitch=-4, hpitch=-48)

RECLINE_HER_A = _pose(tpitch=18, dy=-4.6, hpitch=6,
    rLeg=_limb(-58, roll=-18, bend=78, plant=(6, 0.4, -1)),
    lLeg=_limb(-58, roll=18, bend=78, plant=(-6, 0.4, -1)),
    rArm=_limb(-98, roll=-16, bend=-56, plant=(3, 10.8, 2.8)),
    lArm=_limb(-98, roll=16, bend=-56, plant=(-3, 10.8, 2.8)))
RECLINE_HER_B = _var(RECLINE_HER_A, dy=-0.7, dz=1.0, tpitch=6, hpitch=12)

# --- Edge kneeling (she sits on edge; he kneels on floor) --------------------
EDGECHAIR_HER_A = _pose(tpitch=-14, dy=-8.6, hpitch=6,
    rLeg=_limb(-84, roll=-8, bend=80, plant=(3.5, -7, -2)),
    lLeg=_limb(-84, roll=8, bend=80, plant=(-3.5, -7, -2)),
    rArm=_limb(24, roll=-24, bend=-12, plant=(5.5, 2.5, 1.5)),
    lArm=_limb(24, roll=24, bend=-12, plant=(-5.5, 2.5, 1.5)))
EDGECHAIR_HER_B = _var(EDGECHAIR_HER_A, dy=-0.4, tpitch=-5, hpitch=0)

EDGECHAIR_HIM_A = _pose(tpitch=16, dy=-5.4, hpitch=2,
    rLeg=_limb(-14, roll=-9, bend=110, plant=(3.5, 0.9, 5)),
    lLeg=_limb(-14, roll=9, bend=110, plant=(-3.5, 0.9, 5)),
    rArm=_limb(-38, roll=-12, bend=-20, plant=(4, 11, -5)),
    lArm=_limb(-38, roll=12, bend=-20, plant=(-4, 11, -5)))
EDGECHAIR_HIM_B = _var(EDGECHAIR_HIM_A, dy=0.4, dz=-1.5, tpitch=6, hpitch=8)

# --- Bridge ------------------------------------------------------------------
BRIDGE_HER_A = _pose(tpitch=-128, dy=-2.5, hpitch=-103,
    rLeg=_limb(-38, roll=-10, bend=58, plant=(4.5, 0.4, 3.5)),
    lLeg=_limb(-38, roll=10, bend=58, plant=(-4.5, 0.4, 3.5)),
    rArm=_limb(42, roll=-16, bend=-8, plant=(5.5, 0.4, 11)),
    lArm=_limb(42, roll=16, bend=-8, plant=(-5.5, 0.4, 11)))
BRIDGE_HER_B = _var(BRIDGE_HER_A, dy=0.8, tpitch=6, hpitch=-97)

BRIDGE_HIM_A = _pose(tpitch=48, dy=-5.4, hpitch=24,
    rLeg=_limb(-20, roll=-10, bend=110, plant=(3.5, 0.8, 5.5)),
    lLeg=_limb(-20, roll=10, bend=110, plant=(-3.5, 0.8, 5.5)),
    rArm=_limb(-34, roll=-12, bend=-20, plant=(4.5, 9, -4)),
    lArm=_limb(-34, roll=12, bend=-20, plant=(-4.5, 9, -4)))
BRIDGE_HIM_B = _var(BRIDGE_HIM_A, dy=-0.7, dz=-1.8, tpitch=7, hpitch=30)

# --- Carried standing --------------------------------------------------------
CARRY_HIM_A = _pose(tpitch=8, dy=0, hpitch=-4,
    rLeg=_limb(4, roll=-7, bend=4, plant=(3.2, 0.3, 1.2)),
    lLeg=_limb(4, roll=7, bend=4, plant=(-3.2, 0.3, 1.2)),
    rArm=_limb(-46, roll=-10, bend=-40, plant=(4, 11, -5)),
    lArm=_limb(-46, roll=10, bend=-40, plant=(-4, 11, -5)))
CARRY_HIM_B = _var(CARRY_HIM_A, dy=-0.5, tpitch=5, hpitch=0)

CARRY_HER_A = _pose(tpitch=-6, dy=1, hpitch=-22,
    rLeg=_limb(-60, roll=-14, bend=64, plant=(4, 6.5, -6.5)),
    lLeg=_limb(-60, roll=14, bend=64, plant=(-4, 6.5, -6.5)),
    rArm=_limb(-98, roll=-14, bend=-62, plant=(3, 21, -4)),
    lArm=_limb(-98, roll=14, bend=-62, plant=(-3, 21, -4)))
CARRY_HER_B = _var(CARRY_HER_A, dy=-0.6, tpitch=-3, hpitch=-28, hroll=6)

# --- One leg up (foot on the bed) --------------------------------------------
ONELEG_HER_A = _pose(tpitch=-4, dy=-0.5, hpitch=-12,
    rLeg=_limb(-48, roll=-8, bend=38, plant=(3.2, 9.3, -3)),
    lLeg=_limb(8, roll=7, bend=5, plant=(-3, 0.3, 1.5)),
    rArm=_limb(-92, roll=-12, bend=-44, plant=(4, 19, -5)),
    lArm=_limb(-92, roll=12, bend=-44, plant=(-4, 19, -5)))
ONELEG_HER_B = _var(ONELEG_HER_A, dy=-0.6, tpitch=-2, hpitch=-18)

ONELEG_HIM_A = _pose(tpitch=12, dy=0, hpitch=0,
    rLeg=_limb(5, roll=-7, bend=4, plant=(3.2, 0.3, 1.2)),
    lLeg=_limb(5, roll=7, bend=4, plant=(-3.2, 0.3, 1.2)),
    rArm=_limb(-36, roll=-12, bend=-24, plant=(4, 11, -5)),
    lArm=_limb(-30, roll=12, bend=-20, plant=(-4.5, 12, -4)))
ONELEG_HIM_B = _var(ONELEG_HIM_A, dy=-0.4, dz=-1.2, tpitch=6, hpitch=5)

# --- Side scissors -----------------------------------------------------------
SIDESCISSOR_HER_A = _pose(tpitch=-88, tyaw=90, dy=-7.6, hpitch=-72, hyaw=90,
    rLeg=_limb(-52, roll=-18, bend=32, plant=(5, 1.5, -6)),
    lLeg=_limb(-36, roll=8, bend=86, plant=(-3, 0.5, -2.5)),
    rArm=_limb(-15, roll=-10, bend=-20, plant=(2.5, 0.4, 3.5)),
    lArm=_limb(-35, roll=10, bend=-40, plant=(4, 4.5, 1)))
SIDESCISSOR_HER_B = _var(SIDESCISSOR_HER_A, dy=-0.3, dz=1.2,
    rLeg={"pitch": -70, "bend": 46})

SIDESCISSOR_HIM_A = _pose(tpitch=-88, tyaw=90, dy=-7.5, hpitch=-74, hyaw=90,
    rLeg=_limb(-55, roll=-18, bend=38, plant=(5, 2, -6)),
    lLeg=_limb(-42, roll=8, bend=80, plant=(-3, 0.6, -3)),
    rArm=_limb(-25, roll=-10, bend=-30, plant=(3, 1, 2)),
    lArm=_limb(-40, roll=15, bend=-50, plant=(-2, 5, 1)))
SIDESCISSOR_HIM_B = _var(SIDESCISSOR_HIM_A, dy=0.3, dz=-1.2,
    rLeg={"pitch": -64, "bend": 54})

# --- Standing over seated -----------------------------------------------------
STANDOVER_HER_A = _pose(tpitch=-14, dy=-8.6, hpitch=-30,
    rLeg=_limb(-84, roll=-8, bend=80, plant=(3.5, -7, -2)),
    lLeg=_limb(-84, roll=8, bend=80, plant=(-3.5, -7, -2)),
    rArm=_limb(24, roll=-24, bend=-12, plant=(5.5, 2.5, 1.5)),
    lArm=_limb(24, roll=24, bend=-12, plant=(-5.5, 2.5, 1.5)))
STANDOVER_HER_B = _var(STANDOVER_HER_A, dy=-0.4, tpitch=-4, hpitch=-24)

STANDOVER_HIM_A = _pose(tpitch=18, dy=0, hpitch=4,
    rLeg=_limb(6, roll=-7, bend=5, plant=(3.2, 0.3, 2)),
    lLeg=_limb(4, roll=7, bend=5, plant=(-3.2, 0.3, 1)),
    rArm=_limb(-70, roll=-12, bend=-35, plant=(4.5, 20.5, -11)),
    lArm=_limb(-70, roll=12, bend=-35, plant=(-4.5, 20.5, -11)))
STANDOVER_HIM_B = _var(STANDOVER_HIM_A, dy=-0.4, dz=-1.6, tpitch=7, hpitch=10)

# --- Legs on shoulders ---------------------------------------------------------
ONSHOULDERS_HER_A = _pose(tpitch=-90, dy=-9, hpitch=-70,
    rLeg=_limb(-125, roll=-12, bend=60),
    lLeg=_limb(-125, roll=12, bend=60),
    rArm=_limb(20, roll=-26, bend=-12, plant=(6.5, 0.5, 3)),
    lArm=_limb(20, roll=26, bend=-12, plant=(-6.5, 0.5, 3)))
ONSHOULDERS_HER_B = _var(ONSHOULDERS_HER_A, dy=-0.5, dz=-1.0, tpitch=-4, hpitch=-78,
    rLeg={"pitch": -132, "bend": 68}, lLeg={"pitch": -132, "bend": 68})

ONSHOULDERS_HIM_A = _pose(tpitch=24, dy=-5.6, hpitch=6,
    rLeg=_limb(-16, roll=-9, bend=108, plant=(3.5, 0.9, 5.5)),
    lLeg=_limb(-16, roll=9, bend=108, plant=(-3.5, 0.9, 5.5)),
    rArm=_limb(-44, roll=-12, bend=-26, plant=(4.5, 10, -5)),
    lArm=_limb(-44, roll=12, bend=-26, plant=(-4.5, 10, -5)))
ONSHOULDERS_HIM_B = _var(ONSHOULDERS_HIM_A, dy=0.4, dz=-1.6, tpitch=6, hpitch=12)

# --- Both kneeling, she in front facing away ----------------------------------
KNEELBACK_HER_A = _pose(tpitch=28, dy=-5.4, hpitch=4,
    rLeg=_limb(-16, roll=-8, bend=104, plant=(3.2, 0.9, 5.5)),
    lLeg=_limb(-16, roll=8, bend=104, plant=(-3.2, 0.9, 5.5)),
    rArm=_limb(-25, roll=-10, bend=-25, plant=(4.5, 3.5, -4)),
    lArm=_limb(-25, roll=10, bend=-25, plant=(-4.5, 3.5, -4)))
KNEELBACK_HER_B = _var(KNEELBACK_HER_A, dy=0.5, dz=1.6, tpitch=6, hpitch=10)

KNEELBACK_HIM_A = _pose(tpitch=32, dy=-5.2, hpitch=8,
    rLeg=_limb(-18, roll=-9, bend=106, plant=(3.5, 0.9, 5.5)),
    lLeg=_limb(-18, roll=9, bend=106, plant=(-3.5, 0.9, 5.5)),
    rArm=_limb(-34, roll=-12, bend=-20, plant=(4.5, 7, -6)),
    lArm=_limb(-34, roll=12, bend=-20, plant=(-4.5, 7, -6)))
KNEELBACK_HIM_B = _var(KNEELBACK_HIM_A, dy=0.4, dz=-1.8, tpitch=7, hpitch=14)

# --- Prone on prone -------------------------------------------------------------
PRONEBONE_HER_A = _pose(tpitch=90, dy=-9.2, hpitch=78,
    rLeg=_limb(84, roll=-14, bend=8, plant=(4, 0.4, 10)),
    lLeg=_limb(84, roll=14, bend=8, plant=(-4, 0.4, 10)),
    rArm=_limb(-95, roll=-10, bend=-10, plant=(4.5, 0.4, -16)),
    lArm=_limb(-95, roll=10, bend=-10, plant=(-4.5, 0.4, -16)))
PRONEBONE_HER_B = _var(PRONEBONE_HER_A, dy=-0.4, dz=-1.0, hpitch=84)

PRONEBONE_HIM_A = _pose(tpitch=90, dy=-4.4, hpitch=80,
    rLeg=_limb(84, roll=-16, bend=10, plant=(4.5, 4.5, 9)),
    lLeg=_limb(84, roll=16, bend=10, plant=(-4.5, 4.5, 9)),
    rArm=_limb(-40, roll=-12, bend=-25, plant=(5, 3.5, -13)),
    lArm=_limb(-40, roll=12, bend=-25, plant=(-5, 3.5, -13)))
PRONEBONE_HIM_B = _var(PRONEBONE_HIM_A, dy=-0.5, dz=-1.2, hpitch=86)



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


# =====================================================================
# FK core (v3): pose intent -> flat PAL-style bone transforms -> files.
#
# Axes: x right, y up, z BACKWARD (player front = -z).  Rotation is
# intrinsic X(pitch) then Y(yaw) then Z(roll); pitch uses the engine
# convention E(a): (y,z) -> (y cos a + z sin a, -y sin a + z cos a),
# so torso pitch > 0 bends forward and limb pitch < 0 swings forward
# (verified against built-in point/kazotsky_kick/twerk/backflip emotes
# and PAL's PlayerAnimatorLoader conversion rules).  Yaw/roll are the
# conjugated (RH-negative) equivalents, matching the loader.
# Bones are FLAT (PAL rendering): each bone rotates about its own
# pivot; positions below are deltas from the rest pivots:
#   torso/head (0,24,0), arms (+-5,22,0), legs (+-2,12,0).
# The torso's hip point (rest (0,12,0), 12 below its pivot) is placed
# exactly at the pose's hip intent, shoulders/head follow the torso
# transform, and leg pivots sit exactly on the hip point, so the body
# stays connected at any pitch (v2 bug: hip arc ignored + limb signs).
# =====================================================================

def _rx(a):
    r = math.radians(a); c, s = math.cos(r), math.sin(r)
    return ((1, 0, 0), (0, c, s), (0, -s, c))


def _ry(a):
    r = math.radians(-a); c, s = math.cos(r), math.sin(r)
    return ((c, 0, s), (0, 1, 0), (-s, 0, c))


def _rz(a):
    r = math.radians(-a); c, s = math.cos(r), math.sin(r)
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))


def _mm(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3))
                       for j in range(3)) for i in range(3))


def _mv(A, v):
    return tuple(sum(A[i][k] * v[k] for k in range(3)) for i in range(3))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _rot(pitch, yaw, roll):
    return _mm(_rx(pitch), _mm(_ry(yaw), _rz(roll)))


_SEG = 6.0  # limb segment length (thigh/shin, upper/fore arm), model units


def _limb_end(root, pitch, yaw, roll, bend):
    """World position of foot/hand: two 6-unit segments, bend at middle."""
    R = _rot(pitch, yaw, roll)
    mid = _add(root, _mv(R, (0, -_SEG, 0)))
    Rb = _mm(R, _rx(bend))
    return _add(mid, _mv(Rb, (0, -_SEG, 0)))


def _ik_solve(root, target, pitch, yaw, roll, bend):
    """Gauss-Newton solve (pitch, roll, bend) so the limb end hits
    `target` (within reach).  Retries from perturbed starts if the
    residual stays large; converges near an initial guess, which
    selects the bend branch (knee folds back, elbow forward)."""
    t = tuple(float(v) for v in target)
    d = _sub(t, root)
    dist = math.sqrt(sum(x * x for x in d))
    if dist > 11.8:
        s = 11.8 / dist
        t = tuple(root[i] + d[i] * s for i in range(3))
    elif dist < 0.6:
        t = (root[0], root[1] - 0.6, root[2])

    def try_solve(p, r, b):
        best = (1e18, p, r, b)
        for _ in range(120):
            end = _limb_end(root, p, yaw, r, b)
            err = _sub(t, end)
            e2 = sum(e * e for e in err)
            if e2 < best[0]:
                best = (e2, p, r, b)
            if e2 < 1e-8:
                break
            cols = []
            for dp, dr, db in ((0.6, 0, 0), (0, 0.6, 0), (0, 0, 0.6)):
                e2p = _limb_end(root, p + dp, yaw, r + dr, b + db)
                cols.append(tuple((e2p[i] - end[i]) / 0.6 for i in range(3)))
            A = [[sum(cols[i][k] * cols[j][k] for k in range(3))
                  for j in range(3)] for i in range(3)]
            for i in range(3):
                A[i][i] += 1e-3
            gv = [sum(cols[i][k] * err[k] for k in range(3)) for i in range(3)]
            M = [row[:] + [gv[i]] for i, row in enumerate(A)]
            ok = True
            for c in range(3):
                piv = max(range(c, 3), key=lambda rr: abs(M[rr][c]))
                if abs(M[piv][c]) < 1e-9:
                    ok = False; break
                M[c], M[piv] = M[piv], M[c]
                for rr in range(3):
                    if rr != c:
                        f = M[rr][c] / M[c][c]
                        for cc in range(c, 4):
                            M[rr][cc] -= f * M[c][cc]
            if not ok:
                break
            step = [max(-30.0, min(30.0, M[i][3] / M[i][i])) for i in range(3)]
            p = max(-185.0, min(185.0, p + step[0]))
            r = max(-170.0, min(170.0, r + step[1]))
            b = max(-170.0, min(170.0, b + step[2]))
        return best

    starts = [(float(pitch), float(roll), float(bend)),
              (float(pitch) - 35, float(roll), float(bend) + 35),
              (float(pitch) + 35, float(roll), float(bend) - 35),
              (float(pitch), float(roll) + 25, float(bend)),
              (float(pitch), float(roll) - 25, float(bend)),
              (-150.0, float(roll), 110.0), (-95.0, float(roll), 60.0),
              (-40.0, float(roll), 95.0), (30.0, float(roll), -60.0)]
    best = None
    for s in starts:
        cand = try_solve(*s)
        if best is None or cand[0] < best[0]:
            best = cand
        if best[0] < 0.004:  # residual < ~0.06 units: good enough
            break
    _, p, r, b = best
    return round(p, 1), round(r, 1), round(b, 1)

def fix_pose(pose):
    """Pose intent -> internal flat-bone pose (PAL units, rest pivots
    as origin): {part: {"pos": (dx,dy,dz), "pitch","yaw","roll","bend"}}."""
    t = pose.get("torso", {})
    tp, ty, tr = t.get("pitch", 0), t.get("yaw", 0), t.get("roll", 0)
    hip = (0.0, 12 + t.get("y", 0), t.get("z", 0))
    Rt = _rot(tp, ty, tr)
    pivot = _sub(hip, _mv(Rt, (0, -12, 0)))     # torso pivot world pos
    torso_pos = _sub(pivot, (0, 24, 0))
    out = {"torso": {"pos": torso_pos, "pitch": tp, "yaw": ty, "roll": tr,
                     "bend": t.get("bend", 0)}}
    h = pose.get("head", {})
    out["head"] = {"pos": torso_pos,
                   "pitch": h.get("pitch", tp), "yaw": h.get("yaw", 0),
                   "roll": h.get("roll", 0), "bend": 0}
    for side, sgn in (("right", 1), ("left", -1)):
        d = pose.get(side + "Leg", {})
        root = (2 * sgn, hip[1], hip[2])
        pitch, bend = d.get("pitch", 0), d.get("bend", 0)
        roll = d.get("roll", 0)
        if "plant" in d:
            pitch, roll, bend = _ik_solve(root, d["plant"], pitch,
                                          d.get("yaw", 0), roll, bend)
        out[side + "Leg"] = {"pos": (0.0, hip[1] - 12, hip[2]),
                             "pitch": pitch, "yaw": d.get("yaw", 0),
                             "roll": roll, "bend": bend}
        d = pose.get(side + "Arm", {})
        shoulder = _add(pivot, _mv(Rt, (5 * sgn, -2, 0)))
        pitch, bend = d.get("pitch", 0), d.get("bend", 0)
        roll = d.get("roll", 0)
        if "plant" in d:
            pitch, roll, bend = _ik_solve(shoulder, d["plant"], pitch,
                                          d.get("yaw", 0), roll, bend)
        out[side + "Arm"] = {"pos": _sub(shoulder, (5 * sgn, 22, 0)),
                             "pitch": pitch, "yaw": d.get("yaw", 0),
                             "roll": roll, "bend": bend}
    for part in out:  # tidy numbers for the JSON output
        ip = out[part]
        ip["pos"] = tuple(round(v, 2) for v in ip["pos"])
        ip["pitch"] = round(ip["pitch"], 1)
        ip["yaw"] = round(ip["yaw"], 1)
        ip["roll"] = round(ip["roll"], 1)
        ip["bend"] = round(ip["bend"], 1)
    return out


def _pose_sequence(pose_a, pose_b):
    """(tick, internal pose) keyframes of the infinite bounce:
    tick 0 neutral -> LOOP_START pose A -> A/B every BOUNCE_HALF_PERIOD
    ticks, ending on pose A at END_TICK so isLoop wraps seamlessly."""
    cache = {}

    def fx(p):
        if id(p) not in cache:
            cache[id(p)] = fix_pose(p)
        return cache[id(p)]

    seq = [(0, NEUTRAL), (LOOP_START, pose_a)]
    tick = LOOP_START + BOUNCE_HALF_PERIOD
    thrust_b = True  # first bounce goes to pose B; B poses are phased to match
    while tick <= END_TICK:
        seq.append((tick, pose_b if thrust_b else pose_a))
        thrust_b = not thrust_b
        tick += BOUNCE_HALF_PERIOD
    return [(t, fx(p)) for t, p in seq]


# KAP (legacy) rest defaults, from PAL's PlayerAnimatorLoader: legacy
# positions are ABSOLUTE model coords in the KAP frame (x flipped,
# y measured down from the shoulders line).  Loader conversion:
#   PAL dx = legacy_x - def_x ; PAL dy = -(legacy_y - def_y) ;
#   PAL dz = legacy_z - def_z ; rotations/bend pass through verbatim.
_LEGACY_DEF = {
    "rightArm": (-5, 2, 0), "leftArm": (5, 2, 0),
    "rightLeg": (-1.9, 12, 0.1), "leftLeg": (1.9, 12, 0.1),
    "torso": (0, 0, 0), "head": (0, 0, 0),
}


def _legacy_part(name, ip):
    dx, dy, dz = ip["pos"]
    ex, ey, ez = _LEGACY_DEF[name]
    part = {"x": round(dx + ex, 2), "y": round(ey - dy, 2),
            "z": round(dz + ez, 2),
            "pitch": ip["pitch"], "yaw": ip["yaw"], "roll": ip["roll"]}
    if ip["bend"]:
        part["bend"] = ip["bend"]
    return part


def build_legacy(name, description, pose_a, pose_b):
    moves = []
    for tick, ip in _pose_sequence(pose_a, pose_b):
        move = {"tick": tick, "easing": EASING}
        for part, vals in ip.items():
            move[part] = _legacy_part(part, vals)
        moves.append(move)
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
            "moves": moves,
        },
    }


_PAL_NAME = {"torso": "torso", "head": "head", "rightArm": "right_arm",
             "leftArm": "left_arm", "rightLeg": "right_leg",
             "leftLeg": "left_leg"}
PAL_EASING = "easeInOutSine"


def build_pal(anim_id, name, description, pose_a, pose_b):
    """Same choreography as a Blockbench/GeckoLib animation for PAL loaders.
    Positions in blocks (model units / 16), rotations/bend in degrees."""
    bones = {}
    for tick, ip in _pose_sequence(pose_a, pose_b):
        t = f"{tick / 20:.2f}"
        for part, vals in ip.items():
            bone = bones.setdefault(_PAL_NAME[part], {})
            bone.setdefault("position", {})[t] = {
                "easing": PAL_EASING,
                "vector": [round(v / 16, 4) for v in vals["pos"]],
            }
            bone.setdefault("rotation", {})[t] = {
                "easing": PAL_EASING,
                "vector": [vals["pitch"], vals["yaw"], vals["roll"]],
            }
            if vals["bend"]:
                bone.setdefault("bend", {})[t] = {
                    "easing": PAL_EASING, "value": vals["bend"],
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
                    "applyBendToOtherBones": False,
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
