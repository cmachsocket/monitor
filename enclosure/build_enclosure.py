#!/usr/bin/env python3
"""Parametric enclosure for the 40x40 mm Monitor board (Super-NRF52840 + EPD).

Run with CadQuery:
    ~/uvenv/bin/python enclosure/build_enclosure.py

Coordinate system (all mm):
    X: 0..40  board left -> right   (board_x - 0.066)
    Y: 0..40  board top (USB-C end) -> bottom (FPC2 / switch end)   (0.066 - board_y)
    Z: 0 = inner floor of the base tray; board sits on bosses at Z=0.9,
       board top at Z=2.5, split line at Z=3.2, lid inner face at Z=9.0,
       lid outer face at Z=10.6.

Outputs (next to this script):
    monitor-enclosure-base.step / .stl
    monitor-enclosure-lid.step / .stl
"""
import math
import os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- parameters
BOARD = 40.0                    # 40x40 board outline
GAP = 0.4                       # board-to-wall clearance
WALL = 1.6                      # wall thickness
FLOOR = 1.6                     # base floor thickness
LID_T = 1.6                     # lid top thickness

STANDOFF = 0.9                  # board bottom above inner floor (boss height)
PCB_T = 1.6                     # PCB thickness (user confirmed 1.6)
BOARD_TOP = STANDOFF + PCB_T    # 2.5

CAVITY_MIN = -GAP               # -0.4
CAVITY_MAX = BOARD + GAP        # 40.4
OUT_MIN = CAVITY_MIN - WALL     # -2.0
OUT_MAX = CAVITY_MAX + WALL     # 42.0
SPLIT_Z = 3.2                   # base/lid split plane
LID_INNER_Z = 9.0               # underside of lid top
LID_OUTER_Z = LID_INNER_Z + LID_T  # 10.6

# mounting holes: board NPTH 2.2 mm at board (3.05,-2.79) etc.
# enclosure coords: X = board_x - 0.066, Y = 0.066 - board_y
HOLES = [
    (3.05 - 0.066, 0.066 + 2.79),
    (37.21 - 0.066, 0.066 + 2.79),
    (3.05 - 0.066, 0.066 + 37.46),
    (37.21 - 0.066, 0.066 + 37.46),
]
BOSS_R = 2.25                   # boss (screw pillar) radius, 4.5 dia
BOSS_HOLE_R = 0.85              # M2 self-tapping pilot 1.7 mm
BOSS_HOLE_BOTTOM_Z = -1.0       # blind pilot hole, 1.9 mm deep from boss top
LID_HOLE_R = 1.1                # screw clearance 2.2 mm
CBORE_R = 1.8                   # counterbore 3.6 mm for M2 pan/button head
CBORE_DEPTH = 0.8

# openings (through both base and lid wall where they straddle the split)
USB_X = (11.8, 22.1)            # USB-C on module top edge, x 12.57..21.47
USB_Z = (2.3, 6.1)
U5_X = (26.3, 34.5)             # MX1.25 2P connector, X 26.66..34.16, Y .5..4.8
U5_Z = (2.3, 7.0)
BME_Y = (19.5, 24.1)            # BME690 on left edge, center Y=21.79
BME_Z = (2.3, 4.7)
FPC1_Y = (12.0, 28.3)           # FPC1 on right edge, Y 12.34..27.94
FPC1_Z = (2.4, 4.9)
FPC2_X = (6.0, 11.6)            # FPC2 on bottom edge, X 6.32..11.32
FPC2_Z = (2.4, 4.9)
SW_X = (13.8, 26.2)             # slide switch U7, protrudes 4.9 mm past bottom
SW_Z = (0.0, 7.2)
UV_CENTER = (2.92 - 0.066, 0.066 + 7.75)   # TSL25853 top window (2.854, 7.816)
UV_R = 1.5                      # 3.0 mm aperture
UV_BAFFLE_R_OUT, UV_BAFFLE_R_IN = 1.9, 1.5
UV_BAFFLE_BOTTOM_Z = 4.0        # baffle reaches down to 1.5 mm above board top

# 1.54" e-paper panel (Osptek EPD0154A10A3): outline 31.8 x 37.32 x 0.85 mm,
# active area 27 x 27 mm, borders 2.4 (top/left/right) and 7.92 (bottom).
# Front view: tail 12.5 wide on the bottom edge, right edge of tail 9.59 from
# panel right edge. Panel sits face-up on the lid, tail exits toward FPC1 on
# the board's right edge (Y 12.0..28.3) and folds down through the lid slot.
EPD_W, EPD_H = 31.8, 37.32       # panel outline (X width, Y height)
EPD_T = 0.85                     # panel thickness
EPD_AA = 27.0                    # active area side
EPD_BORDER = 2.4                 # left/right/top border
EPD_POCKET_CLR = 0.2             # pocket clearance per side
EPD_POCKET_DEPTH = 0.6           # pocket floor above lid inner face (1.0 mm left)
EPD_X = 5.2                      # panel left edge; shifted 2.8 mm left to clear the NE lid sleeve
EPD_Y = OUT_MIN                 # panel top edge flush with the lid outer face (Y=-2)
EPD_X1, EPD_Y1 = EPD_X + EPD_W, EPD_Y + EPD_H
EPD_AA_X0, EPD_AA_Y0 = EPD_X + EPD_BORDER, EPD_Y + EPD_BORDER
TAIL_W = 12.5
TAIL_RIGHT_OFF = 9.59            # tail right edge to panel right edge
TAIL_X0, TAIL_X1 = EPD_X1 - TAIL_RIGHT_OFF - TAIL_W, EPD_X1 - TAIL_RIGHT_OFF
EPD_WINDOW = (EPD_AA_X0, EPD_AA_X0 + EPD_AA, EPD_AA_Y0, EPD_AA_Y0 + EPD_AA)
LID_Z_TOP = LID_INNER_Z + LID_T  # 10.6
POCKET_Z = LID_Z_TOP - EPD_POCKET_DEPTH
# The NE screw head sits under the display's inactive border. Recess it below
# the panel underside and use a shorter screw; the other three counterbores
# retain the standard depth.
EPD_CORNER_HEAD_H = 1.6
EPD_CORNER_HEAD_CLR = 0.3
EPD_CORNER_CBORE_DEPTH = LID_Z_TOP - (POCKET_Z - EPD_CORNER_HEAD_CLR - EPD_CORNER_HEAD_H)

# 1S LiPo battery bay (502030: 5.0 x 20 x 30 mm, ~250-300 mAh; or 402030
# 4.0 x 20 x 30 mm, ~200-250 mAh), MX1.25-2P plug. The bay is a tray under
# the base: outer footprint same 44 x 44 as the base, walls 1.6, inner cavity
# 40.8 x 40.8, inner height BAY_H = 5.8 (cell 5.0 + margin). A separate
# 1.6 mm door sits flush in the bottom recess and is held by 4 x M2 screws
# into corner posts. Wire slot in the top (Y-) bay wall lets the battery
# lead run to the U5 connector on the top wall.
BAY_H = 5.8                        # battery cavity height (cell 5.0 + 0.8)
BAT_DOOR_T = 2.0                   # battery door thickness (>=2 mm for SLA/MJF min-size rule)
BAY_BOT = -FLOOR - BAY_H - BAT_DOOR_T   # -9.0 outer bottom
BAY_TOP = -FLOOR                   # -1.6, = underside of the base floor
DOOR_TOP = BAY_TOP - BAY_H         # -7.4
BAT_X0, BAT_X1 = 9.8, 30.2         # cell pocket X (20.4 wide, centered)
BAT_Y0, BAT_Y1 = 5.0, 35.4         # cell pocket Y (30.4 long)
BAT_STOP_T = 1.2                   # cell stop ribs thickness
BAT_STOP_H = 2.0                   # stop rib height (hangs down from BAY_TOP)
BAY_SCREW_R = 0.85                 # door post pilot hole r (M2 self-tap 1.7)
BAY_SCREW_DEPTH = 2.8              # pilot depth into door posts
BAY_SCREW_CLR_R = 1.1              # door clearance hole
BAY_SCREW_CB_R = 1.8               # door counterbore 3.6
BAY_SCREW_CB_D = 0.8
# battery lead slot through the Y- (top) bay wall (the wall between the bay
# and the board cavity), at the U5 (MX1.25 2P) connector side; the leads come
# out of the cell and pass through this 5 x 5.9 mm opening into the board
# cavity, then to U5 (X 30.41, Y 4.0).
WIRE_SLOT_X = (27.5, 32.5)
WIRE_SLOT_Z = (BAY_BOT + 0.5, BAY_TOP - 1.0)   # -8.5 .. -2.6


def box(x0, x1, y0, y1, z0, z1):
    """Axis aligned box Workplane."""
    return (
        cq.Workplane("XY")
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
        .translate((x0, y0, z0))
    )


def cyl(x, y, r, z0, z1):
    """Cylinder from z0 to z1 at (x, y)."""
    h = z1 - z0
    return cq.Workplane("XY").add(
        cq.Solid.makeCylinder(r, h, cq.Vector(x, y, z0), cq.Vector(0, 0, 1))
    )


def cut_box(part, x0, x1, y0, y1, z0, z1):
    return part.cut(box(x0, x1, y0, y1, z0, z1))


# ---------------------------------------------------------------- openings
def all_openings():
    """List of cutters; each is cut from both base and lid so an opening that
    straddles the split line is cut through both halves cleanly."""
    o = []
    # USB-C: top wall (Y = -2.0 .. -0.4)
    o.append(box(USB_X[0], USB_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1, USB_Z[0], USB_Z[1]))
    # U5 MX1.25: top wall, right side
    o.append(box(U5_X[0], U5_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1, U5_Z[0], U5_Z[1]))
    # BME690: left wall (X = -2.0 .. -0.4)
    o.append(box(OUT_MIN - 0.1, CAVITY_MIN + 0.1, BME_Y[0], BME_Y[1], BME_Z[0], BME_Z[1]))
    # FPC1: right wall (X = 40.4 .. 42.0)
    o.append(box(CAVITY_MAX - 0.1, OUT_MAX + 0.1, FPC1_Y[0], FPC1_Y[1], FPC1_Z[0], FPC1_Z[1]))
    # FPC2: bottom wall (Y = 40.4 .. 42.0)
    o.append(box(FPC2_X[0], FPC2_X[1], CAVITY_MAX - 0.1, OUT_MAX + 0.1, FPC2_Z[0], FPC2_Z[1]))
    # U7 slide switch: bottom wall, full height slot from inner floor upward
    o.append(box(SW_X[0], SW_X[1], CAVITY_MAX - 0.1, OUT_MAX + 0.1, SW_Z[0], SW_Z[1]))
    return o


def lid_display_cuts(lid):
    """Display pocket + AA window + FPC tail slot in the lid. The tail slot
    runs from the panel bottom into the lid cavity and joins the right-wall
    FPC1 opening so the folded tail can turn to the connector."""
    # AA window fully through the lid top plate (the lid inner face is at
    # LID_INNER_Z); the shallow pocket only removes the panel thickness so a
    # window starting at POCKET_Z would leave a 0.9 mm skin blocking the view
    wx0, wx1, wy0, wy1 = EPD_WINDOW
    lid = lid.cut(box(wx0, wx1, wy0, wy1, LID_INNER_Z - 0.1, LID_Z_TOP + 0.1))
    # shallow pocket for the panel body; the top edge is flush with the
    # outer face of the USB-C wall (panel sits on a 1.0 mm shelf there), the
    # bottom edge opens into the tail slot so the tail is not pinched
    lid = lid.cut(box(EPD_X - EPD_POCKET_CLR, EPD_X1 + EPD_POCKET_CLR,
                      EPD_Y, EPD_Y1 + EPD_POCKET_CLR,
                      POCKET_Z, LID_Z_TOP + 0.1))
    lid = lid.cut(box(TAIL_X0 - 0.3, TAIL_X1 + 0.3, EPD_Y1 - 0.1, EPD_Y1 + 2.0,
                      POCKET_Z, LID_Z_TOP + 0.1))
    # FPC tail slot: from panel bottom edge through the top plate and lid
    # cavity down to the split
    lid = lid.cut(box(TAIL_X0 - 0.3, TAIL_X1 + 0.3, EPD_Y1 - 0.1, EPD_Y1 + 2.0,
                      LID_INNER_Z + 0.5, LID_Z_TOP + 0.1))
    # internal trough in the lid top plate (from the tail slot to the right
    # edge) so the tail can turn 90 deg under the lid toward the FPC1 wall
    # opening; spans the FPC1 opening range and is 1.95 mm wide = 0.9 mm
    # bend radius + 0.5 mm tail + margin
    lid = lid.cut(box(TAIL_X0 - 0.3, CAVITY_MAX + 0.2, EPD_Y1 + 1.9, EPD_Y1 + 3.85,
                      LID_INNER_Z + 0.5, LID_INNER_Z + LID_T - 0.3))
    return lid


# ---------------------------------------------------------------- base tray
def make_base():
    base = box(OUT_MIN, OUT_MAX, OUT_MIN, OUT_MAX, -FLOOR, SPLIT_Z)
    # battery bay shell: same outer footprint, wall 1.6, from BAY_BOT up to the
    # underside of the base floor
    base = base.union(box(OUT_MIN, OUT_MAX, OUT_MIN, OUT_MAX, BAY_BOT, -FLOOR + 0.05))
    # hollow: board cavity + battery bay cavity (bay cavity goes through the
    # bottom so the door can be inserted)
    base = base.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX, 0.0, SPLIT_Z + 0.05))
    base = base.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX, BAY_BOT - 0.1, -FLOOR + 0.05))
    # base screw bosses
    for x, y in HOLES:
        base = base.union(cyl(x, y, BOSS_R, -0.2, STANDOFF))
    # pilots (blind)
    for x, y in HOLES:
        base = base.cut(cyl(x, y, BOSS_HOLE_R, BOSS_HOLE_BOTTOM_Z, STANDOFF + 0.2))
    # battery door posts: same XY as the base bosses, hanging down from the
    # bay ceiling (underside of the base floor) to the door top face
    for x, y in HOLES:
        base = base.union(cyl(x, y, BOSS_R, DOOR_TOP, -FLOOR + 0.05))
    for x, y in HOLES:
        base = base.cut(cyl(x, y, BAY_SCREW_R, DOOR_TOP - 0.05, DOOR_TOP + BAY_SCREW_DEPTH))
    # cell stop ribs on the bay ceiling (4 ribs around the 20.4 x 30.4 pocket)
    z0, z1 = -FLOOR - BAT_STOP_H, -FLOOR + 0.05
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X0, BAT_Y0 - BAT_STOP_T, BAT_Y1 + BAT_STOP_T, z0, z1))
    base = base.union(box(BAT_X1, BAT_X1 + BAT_STOP_T, BAT_Y0 - BAT_STOP_T, BAT_Y1 + BAT_STOP_T, z0, z1))
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X1 + BAT_STOP_T, BAT_Y0 - BAT_STOP_T, BAT_Y0, z0, z1))
    base = base.union(box(BAT_X0 - BAT_STOP_T, BAT_X1 + BAT_STOP_T, BAT_Y1, BAT_Y1 + BAT_STOP_T, z0, z1))
    # battery lead slot through the Y- (top) bay wall
    base = base.cut(box(WIRE_SLOT_X[0], WIRE_SLOT_X[1], OUT_MIN - 0.1, CAVITY_MIN + 0.1,
                        WIRE_SLOT_Z[0], WIRE_SLOT_Z[1]))
    # openings that fall on base wall
    for c in all_openings():
        base = base.cut(c)
    return base


def make_battery_door():
    """Battery door: flush plate in the bottom of the bay recess, 4 x M2
    screws into the corner posts. Finger notch on the Y+ short edge."""
    door = box(CAVITY_MIN + 0.2, CAVITY_MAX - 0.2, CAVITY_MIN + 0.2, CAVITY_MAX - 0.2,
               BAY_BOT, DOOR_TOP)
    for x, y in HOLES:
        door = door.cut(cyl(x, y, BAY_SCREW_CLR_R, BAY_BOT - 0.1, DOOR_TOP + 0.1))
        door = door.cut(cyl(x, y, BAY_SCREW_CB_R, BAY_BOT - 0.1, BAY_BOT + BAY_SCREW_CB_D))
    # finger notch (half round) at the middle of the Y+ edge
    door = door.cut(cyl((CAVITY_MIN + CAVITY_MAX) / 2, CAVITY_MAX - 0.2, 1.2,
                        BAY_BOT - 0.1, DOOR_TOP + 0.1))
    return door


# ---------------------------------------------------------------- lid
def make_lid():
    lid = box(OUT_MIN, OUT_MAX, OUT_MIN, OUT_MAX, SPLIT_Z, LID_OUTER_Z)
    # hollow: from split plane up to inner face of top plate
    lid = lid.cut(box(CAVITY_MIN, CAVITY_MAX, CAVITY_MIN, CAVITY_MAX, SPLIT_Z - 0.05, LID_INNER_Z))
    # screw sleeves reaching the board surface (clamp the board)
    for x, y in HOLES:
        lid = lid.union(cyl(x, y, BOSS_R, BOARD_TOP, LID_INNER_Z + 0.1))
    # screw clearance holes with counterbore
    for i, (x, y) in enumerate(HOLES):
        lid = lid.cut(cyl(x, y, LID_HOLE_R, BOARD_TOP - 0.2, LID_OUTER_Z + 0.2))
        cbore_depth = EPD_CORNER_CBORE_DEPTH if i == 1 else CBORE_DEPTH
        lid = lid.cut(cyl(x, y, CBORE_R, LID_OUTER_Z - cbore_depth, LID_OUTER_Z + 0.2))
    # UV sensor aperture + light baffle
    ux, uy = UV_CENTER
    lid = lid.cut(cyl(ux, uy, UV_R, LID_INNER_Z - 0.1, LID_OUTER_Z + 0.2))
    # baffle ring hangs down from the lid, kept above U8 (top 6.5 mm above
    # board), so its foot sits at Z=4.6 (2.1 mm above board top)
    baffle = cyl(ux, uy, UV_BAFFLE_R_OUT, 4.6, LID_INNER_Z + 0.1)
    lid = lid.union(baffle)
    lid = lid.cut(cyl(ux, uy, UV_BAFFLE_R_IN, 4.5, LID_OUTER_Z + 0.2))
    # display pocket / window / FPC tail slot
    lid = lid_display_cuts(lid)
    # wall openings that fall on lid walls
    for c in all_openings():
        lid = lid.cut(c)
    return lid


def main():
    base = make_base()
    lid = make_lid()
    door = make_battery_door()
    for name, part in (("base", base), ("lid", lid), ("battery-door", door)):
        step = os.path.join(HERE, "monitor-enclosure-%s.step" % name)
        stl = os.path.join(HERE, "monitor-enclosure-%s.stl" % name)
        cq.exporters.export(part, step)
        cq.exporters.export(part, stl)
        bb = part.val().BoundingBox()
        print(
            "%s: bbox x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f  volume %.0f mm^3 -> %s"
            % (name, bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax, part.val().Volume(), step)
        )
    # quick interlock check: union of both parts is the full envelope
    both = base.union(lid)
    bb = both.val().BoundingBox()
    print("assembly bbox: %.2f..%.2f x %.2f..%.2f x %.2f..%.2f" % (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))


if __name__ == "__main__":
    main()
