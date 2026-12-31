#!/usr/bin/env python3
"""Reworked enclosure for the 40x40 mm Monitor board with rotated e-paper.

Keeps the original board, battery bay and battery door geometry; rotates the
EPD 90 deg so its FPC exits the +X side, recesses the panel below the top
surface, and adds a local right-hand loop chamber with an FPC support shelf.

Run with CadQuery:
    ~/uvenv/bin/python enclosure/reworked/build_enclosure.py
"""
import math
import os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = "monitor-enclosure-reworked"

# ---------------------------------------------------------------- parameters
BOARD = 40.0
GAP = 0.4
WALL = 1.6
FLOOR = 1.6
LID_T = 1.6
STANDOFF = 0.9
PCB_T = 1.6
BOARD_TOP = STANDOFF + PCB_T          # 2.5
CAVITY_MIN = -GAP                     # -0.4
CAVITY_MAX = BOARD + GAP              # 40.4
OUT_MIN = CAVITY_MIN - WALL           # -2.0
OUT_MAX = CAVITY_MAX + WALL           # 42.0 (base / old wall envelope)
LID_MAIN_XMAX = 44.0                  # thicker right wall after panel recess
SPLIT_Z = 3.2
LID_INNER_Z = 9.0
LID_OUTER_Z = LID_INNER_Z + LID_T     # 10.6

HOLES = [
    (3.05 - 0.066, 0.066 + 2.79),
    (37.21 - 0.066, 0.066 + 2.79),
    (3.05 - 0.066, 0.066 + 37.46),
    (37.21 - 0.066, 0.066 + 37.46),
]
BOSS_R = 2.25
BOSS_HOLE_R = 0.85
BOSS_HOLE_BOTTOM_Z = -3.2             # deepened for real M2x12 engagement
LID_HOLE_R = 1.1
CBORE_R = 1.8
CBORE_DEPTH = 0.8

# legacy wall openings (all cut with original 42.0 outer envelope)
USB_X = (11.8, 22.1); USB_Z = (2.3, 6.1)
U5_X = (26.3, 34.5); U5_Z = (2.3, 7.0)
BME_Y = (19.5, 24.1); BME_Z = (2.3, 4.7)
FPC2_X = (6.0, 11.6); FPC2_Z = (2.4, 4.9)
SW_X = (13.8, 26.2); SW_Z = (0.0, 7.2)
UV_CENTER = (2.92 - 0.066, 0.066 + 7.75)
UV_R = 1.5
UV_BAFFLE_R_OUT, UV_BAFFLE_R_IN = 1.9, 1.5

# battery bay: unchanged original geometry (actual bottom -9.4 mm)
BAY_H = 5.8
BAT_DOOR_T = 2.0
BAY_BOT = -FLOOR - BAY_H - BAT_DOOR_T  # -9.4
BAY_TOP = -FLOOR                       # -1.6
DOOR_TOP = BAY_TOP - BAY_H             # -7.4
BAT_X0, BAT_X1 = 9.8, 30.2
BAT_Y0, BAT_Y1 = 5.0, 35.4
BAT_STOP_T = 1.2
BAT_STOP_H = 2.0
BAY_SCREW_R = 0.85
BAY_SCREW_DEPTH = 2.8
BAY_SCREW_CLR_R = 1.1
BAY_SCREW_CB_R = 1.8
BAY_SCREW_CB_D = 0.8
WIRE_SLOT_X = (27.5, 32.5)
WIRE_SLOT_Z = (BAY_BOT + 0.5, BAY_TOP - 1.0)

# rotated 1.54" EPD: CCW 90 deg, tail exits +X
EPD_W, EPD_H, EPD_T = 31.8, 37.32, 0.85
EPD_AA = 27.0
EPD_BORDER = 2.4
EPD_X, EPD_Y = 5.0, 4.23
EPD_X1, EPD_Y1 = EPD_X + EPD_H, EPD_Y + EPD_W    # 42.32, 36.03
EPD_AA_X0, EPD_AA_Y0 = EPD_X + EPD_BORDER, EPD_Y + EPD_BORDER
EPD_AA_X1, EPD_AA_Y1 = EPD_AA_X0 + EPD_AA, EPD_AA_Y0 + EPD_AA
PANEL_Z0, PANEL_Z1 = 7.90, 7.90 + EPD_T           # 7.90..8.75
EPD_POCKET_CLR = 0.05
EPD_ROOF_Z = 9.20                                # 1.4 mm roof over panel
SUPPORT_Z0 = 6.90
SUPPORT_Z1 = PANEL_Z0

TAIL_W = 12.5
TAIL_Y0, TAIL_Y1 = 13.82, 26.32
TAIL_X_ROOT = EPD_X1                              # 42.32
SLOT_Z = 3.65
FPC_T = 0.30
STIFF_LEN = 6.0
FPC_MOUTH_X = 40.04
FPC_TIP_X = 34.54                                 # 5.50 mm insertion
STIFF_X0 = FPC_TIP_X + STIFF_LEN                  # 40.54
R_FLEX = 1.70
A_FLEX = 0.24
FPC_ROOT_Z = PANEL_Z0 - FPC_T / 2.0               # 7.75

# right loop chamber / local ear
EAR_X0, EAR_X1 = 43.0, 47.4
EAR_Y0, EAR_Y1 = 9.0, 31.5
CHAMBER_X0, CHAMBER_X1 = CAVITY_MAX, 45.8
CHAMBER_Y0, CHAMBER_Y1 = 12.5, 27.65
CHAMBER_Z0, CHAMBER_Z1 = 3.15, 9.05
BASE_SHELF_Y0, BASE_SHELF_Y1 = 10.9, 29.25

# support-frame keepouts
TAIL_GAP_X0, TAIL_GAP_X1 = 34.4, 42.37
TAIL_GAP_Y0, TAIL_GAP_Y1 = 13.40, 26.75
SWITCH_GAP_X0, SWITCH_GAP_X1 = 13.6, 26.4
SWITCH_GAP_Y0, SWITCH_GAP_Y1 = 33.3, 36.1
BRIDGE_W = 0.45


def box(x0, x1, y0, y1, z0, z1):
    return (
        cq.Workplane("XY")
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
        .translate((x0, y0, z0))
    )


def cyl(x, y, r, z0, z1):
    h = z1 - z0
    return cq.Workplane("XY").add(
        cq.Solid.makeCylinder(r, h, cq.Vector(x, y, z0), cq.Vector(0, 0, 1))
    )


def all_openings():
    o = []
    o.append(box(USB_X[0], USB_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1, USB_Z[0], USB_Z[1]))
    o.append(box(U5_X[0], U5_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1, U5_Z[0], U5_Z[1]))
    o.append(box(OUT_MIN - 0.1, CAVITY_MIN + 0.1, BME_Y[0], BME_Y[1], BME_Z[0], BME_Z[1]))
    # FPC2 and switch use the original bottom wall, not the right ear
    o.append(box(FPC2_X[0], FPC2_X[1], CAVITY_MAX - 0.1, OUT_MAX + 0.1, FPC2_Z[0], FPC2_Z[1]))
    o.append(box(SW_X[0], SW_X[1], CAVITY_MAX - 0.1, OUT_MAX + 0.1, SW_Z[0], SW_Z[1]))
    return o


def make_base():
    base = box(OUT_MIN, OUT_MAX, OUT_MIN, OUT_MAX, -FLOOR, SPLIT_Z)
    base = base.union(box(OUT_MIN, OUT_MAX, OUT_MIN, OUT_MAX, BAY_BOT, -FLOOR + 0.05))
    base = base.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX, 0.0, SPLIT_Z + 0.05))
    base = base.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX,
                        BAY_BOT - 0.1, -FLOOR + 0.05))
    for x, y in HOLES:
        base = base.union(cyl(x, y, BOSS_R, -0.2, STANDOFF))
    # battery door posts, continuous down to the door top
    for x, y in HOLES:
        base = base.union(cyl(x, y, BOSS_R, DOOR_TOP, -FLOOR + 0.05))
    # main lid-screw pilots through the post/floor stack, leaving 1.4 mm wall
    for x, y in HOLES:
        base = base.cut(cyl(x, y, BOSS_HOLE_R, BOSS_HOLE_BOTTOM_Z, STANDOFF + 0.2))
    # battery door pilots remain in the bottom of the posts
    for x, y in HOLES:
        base = base.cut(cyl(x, y, BAY_SCREW_R, DOOR_TOP - 0.05, DOOR_TOP + BAY_SCREW_DEPTH))
    # cell stop ribs
    z0, z1 = -FLOOR - BAT_STOP_H, -FLOOR + 0.05
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X0, BAT_Y0 - BAT_STOP_T,
                          BAT_Y1 + BAT_STOP_T, z0, z1))
    base = base.union(box(BAT_X1, BAT_X1 + BAT_STOP_T, BAT_Y0 - BAT_STOP_T,
                          BAT_Y1 + BAT_STOP_T, z0, z1))
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X1 + BAT_STOP_T,
                          BAT_Y0 - BAT_STOP_T, BAT_Y0, z0, z1))
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X1 + BAT_STOP_T,
                          BAT_Y1, BAT_Y1 + BAT_STOP_T, z0, z1))
    # local right-hand shelf that closes the floor under the FPC loop
    base = base.union(box(CAVITY_MAX, CHAMBER_X1, BASE_SHELF_Y0, BASE_SHELF_Y1,
                          FLOOR, SPLIT_Z))
    # battery lead slot
    base = base.cut(box(WIRE_SLOT_X[0], WIRE_SLOT_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1,
                        WIRE_SLOT_Z[0], WIRE_SLOT_Z[1]))
    for c in all_openings():
        base = base.cut(c)
    return base


def make_battery_door():
    door = box(CAVITY_MIN + 0.2, CAVITY_MAX - 0.2, CAVITY_MIN + 0.2, CAVITY_MAX - 0.2,
               BAY_BOT, DOOR_TOP)
    for x, y in HOLES:
        door = door.cut(cyl(x, y, BAY_SCREW_CLR_R, BAY_BOT - 0.1, DOOR_TOP + 0.1))
        door = door.cut(cyl(x, y, BAY_SCREW_CB_R, BAY_BOT - 0.1, BAY_BOT + BAY_SCREW_CB_D))
    door = door.cut(cyl((CAVITY_MIN + CAVITY_MAX) / 2, CAVITY_MAX - 0.2, 1.2,
                        BAY_BOT - 0.1, DOOR_TOP + 0.1))
    return door


def make_support_frame():
    """Panel support ledge at Z 6.9..7.9 with AA opening, tail gap, switch gap
    and chamber cutout; includes two left-wall bridges."""
    fr = box(EPD_X, EPD_X1, EPD_Y, EPD_Y1, SUPPORT_Z0, SUPPORT_Z1)
    fr = fr.cut(box(EPD_AA_X0, EPD_AA_X1, EPD_AA_Y0, EPD_AA_Y1,
                    SUPPORT_Z0 - 0.1, SUPPORT_Z1 + 0.1))
    fr = fr.cut(box(TAIL_GAP_X0, TAIL_GAP_X1, TAIL_GAP_Y0, TAIL_GAP_Y1,
                    SUPPORT_Z0 - 0.1, SUPPORT_Z1 + 0.1))
    fr = fr.cut(box(CAVITY_MAX - 0.05, CHAMBER_X1 + 0.1, CHAMBER_Y0, CHAMBER_Y1,
                    SUPPORT_Z0 - 0.1, SUPPORT_Z1 + 0.1))
    fr = fr.cut(box(SWITCH_GAP_X0, SWITCH_GAP_X1, SWITCH_GAP_Y0, SWITCH_GAP_Y1,
                    SUPPORT_Z0 - 0.1, SUPPORT_Z1 + 0.1))
    # two bridges to the left wall, kept clear of UV baffle
    fr = fr.union(box(CAVITY_MIN - BRIDGE_W, EPD_X, 4.23, 5.80,
                      SUPPORT_Z0, SUPPORT_Z1))
    fr = fr.union(box(CAVITY_MIN - BRIDGE_W, EPD_X, 34.40, 35.90,
                      SUPPORT_Z0, SUPPORT_Z1))
    return fr


def make_lid():
    lid = box(OUT_MIN, LID_MAIN_XMAX, OUT_MIN, OUT_MAX, SPLIT_Z, LID_OUTER_Z)
    lid = lid.union(box(EAR_X0, EAR_X1, EAR_Y0, EAR_Y1, SPLIT_Z, LID_OUTER_Z))
    # original board cavity
    lid = lid.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX,
                      SPLIT_Z - 0.05, LID_INNER_Z))
    # right-hand loop chamber, open to board cavity; bottom is closed by base shelf
    lid = lid.cut(box(CHAMBER_X0 - 0.05, CHAMBER_X1, CHAMBER_Y0, CHAMBER_Y1,
                      CHAMBER_Z0, CHAMBER_Z1))
    # clamp sleeves and UV baffle
    for x, y in HOLES:
        lid = lid.union(cyl(x, y, BOSS_R, BOARD_TOP, LID_INNER_Z + 0.1))
    ux, uy = UV_CENTER
    lid = lid.union(cyl(ux, uy, UV_BAFFLE_R_OUT, 4.6, LID_INNER_Z + 0.1))
    # recess over rotated panel (also trims sleeves and right wall above 7.9)
    lid = lid.cut(box(EPD_X - EPD_POCKET_CLR, EPD_X1 + EPD_POCKET_CLR,
                      EPD_Y - EPD_POCKET_CLR, EPD_Y1 + EPD_POCKET_CLR,
                      PANEL_Z0, EPD_ROOF_Z))
    # support frame
    lid = lid.union(make_support_frame())
    # view window: 27 x 27 aperture at the outer face, flaring downward to
    # 30 x 30 at the thinned roof underside for a wide viewing cone.
    # Extend 0.1 mm below the roof and use the matching widened section so
    # the cut passes cleanly through the bottom face.
    e = 0.1
    flare = 3.0 / (LID_OUTER_Z - EPD_ROOF_Z)
    win = (
        cq.Workplane("XY")
        .workplane(offset=EPD_ROOF_Z - e)
        .center((EPD_AA_X0 + EPD_AA_X1) / 2.0, (EPD_AA_Y0 + EPD_AA_Y1) / 2.0)
        .rect(EPD_AA + 3.0 + 2.0 * flare * e, EPD_AA + 3.0 + 2.0 * flare * e)
        .workplane(offset=(LID_OUTER_Z - EPD_ROOF_Z) + e)
        .center(0, 0)
        .rect(EPD_AA, EPD_AA)
        .loft(combine=True)
    )
    lid = lid.cut(win)
    lid = lid.cut(box(EPD_AA_X0, EPD_AA_X1, EPD_AA_Y0, EPD_AA_Y1,
                      LID_OUTER_Z - 0.02, LID_OUTER_Z + 0.2))
    # screw clearance and counterbores
    for x, y in HOLES:
        lid = lid.cut(cyl(x, y, LID_HOLE_R, BOARD_TOP - 0.2, LID_OUTER_Z + 0.2))
        lid = lid.cut(cyl(x, y, CBORE_R, LID_OUTER_Z - CBORE_DEPTH, LID_OUTER_Z + 0.2))
    # UV aperture and bore
    lid = lid.cut(cyl(ux, uy, UV_R, LID_INNER_Z - 0.1, LID_OUTER_Z + 0.2))
    lid = lid.cut(cyl(ux, uy, UV_BAFFLE_R_IN, 4.5, LID_OUTER_Z + 0.2))
    for c in all_openings():
        lid = lid.cut(c)
    return lid


def main():
    base = make_base()
    lid = make_lid()
    door = make_battery_door()
    for name, part in (("base", base), ("lid", lid), ("battery-door", door)):
        step = os.path.join(HERE, "%s-%s.step" % (PREFIX, name))
        stl = os.path.join(HERE, "%s-%s.stl" % (PREFIX, name))
        cq.exporters.export(part, step)
        cq.exporters.export(part, stl)
        bb = part.val().BoundingBox()
        verts = part.val().Vertices()
        vx = [v.X for v in verts]; vy = [v.Y for v in verts]; vz = [v.Z for v in verts]
        print("%s: valid=%s bbox x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f vol %.0f -> %s"
              % (name, part.val().isValid(), min(vx), max(vx), min(vy), max(vy),
                 min(vz), max(vz), part.val().Volume(), step))
    both = base.union(lid)
    verts = both.val().Vertices()
    vx = [v.X for v in verts]; vy = [v.Y for v in verts]; vz = [v.Z for v in verts]
    print("assembly bbox: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" %
          (min(vx), max(vx), min(vy), max(vy), min(vz), max(vz)))


if __name__ == "__main__":
    main()
