#!/usr/bin/env python3
"""Solid-level validation for the reworked enclosure.

Run:
    ~/uvenv/bin/python enclosure/reworked/validate.py
"""
import json
import math
import os
import sys
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_enclosure as B
import pcb_geom as PG


def shape(wp):
    return wp.val() if hasattr(wp, "val") else wp


def vol(wp):
    return abs(shape(wp).Volume())


def overlap_vol(a, b):
    try:
        r = shape(a).intersect(shape(b))
        v = abs(r.Volume())
        return 0.0 if v < 1e-6 else v
    except Exception as e:
        return "ERR:%s" % e


def inside(wp, x, y, z):
    try:
        return bool(shape(wp).isInside(cq.Vector(x, y, z), 1e-5))
    except Exception:
        # fallback via tiny intersection probe
        probe = cq.Solid.makeBox(0.02, 0.02, 0.02, cq.Vector(x - 0.01, y - 0.01, z - 0.01))
        try:
            return abs(probe.intersect(shape(wp)).Volume()) > 1e-8
        except Exception:
            return False


def all_points_line_arc(x0, z0, x1ref, zslot, R, a):
    d = z0 - zslot
    b = d - 2.0 * R
    assert b >= -1e-9, (d, R, b)
    b = max(b, 0.0)
    pts = [(x0, z0), (x0 + a, z0)]
    # arc 1: center (x0+a, z0-R), theta pi/2 -> 0 (clockwise)
    c1 = (x0 + a, z0 - R)
    for i in range(1, 31):
        th = math.pi / 2 * (1 - i / 30.0)
        pts.append((c1[0] + R * math.cos(th), c1[1] + R * math.sin(th)))
    # vertical down
    pts.append((x0 + a + R, zslot + R))
    # arc 2: center (x0+a, zslot+R), theta 0 -> -pi/2 (clockwise)
    c2 = (x0 + a, zslot + R)
    for i in range(1, 31):
        th = -math.pi / 2 * (i / 30.0)
        pts.append((c2[0] + R * math.cos(th), c2[1] + R * math.sin(th)))
    # bottom straight to stiffener start
    pts.append((x1ref, zslot))
    # dedupe consecutive near-identical points
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-8:
            clean.append(p)
    return clean


def path_length(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
               for i in range(len(pts) - 1))


def ribbon_solid(pts, width_y0, width_y1, t):
    """Offset a dense open XZ centerline by +/-t/2 and extrude along Y."""
    n = len(pts)
    upper, lower = [], []
    for i, p in enumerate(pts):
        if i == 0:
            dx, dz = pts[1][0] - p[0], pts[1][1] - p[1]
        elif i == n - 1:
            dx, dz = p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]
        else:
            dx, dz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(dx, dz)
        nx, nz = -dz / L, dx / L
        upper.append((p[0] + nx * t / 2, p[1] + nz * t / 2))
        lower.append((p[0] - nx * t / 2, p[1] - nz * t / 2))
    poly = upper + list(reversed(lower))
    wp = cq.Workplane("XY").polyline(poly).close().extrude(width_y1 - width_y0)
    wp = wp.rotate((0, 0, 0), (1, 0, 0), 90).translate((0, width_y1, 0))
    return wp


def make_fpc(Lflex, stiff_len):
    """Return (solid, info) for one correlated (flex + stiffener) length case."""
    d = B.FPC_ROOT_Z - B.SLOT_Z
    stiff_x0 = B.FPC_TIP_X + stiff_len
    base_R = B.R_FLEX
    base_len = d + (math.pi - 2) * base_R + (B.TAIL_X_ROOT - stiff_x0)
    if Lflex >= base_len:
        R = base_R
        a = (Lflex - base_len) / 2.0
    else:
        a = 0.0
        R = (Lflex - d - (B.TAIL_X_ROOT - stiff_x0)) / (math.pi - 2)
    pts = all_points_line_arc(B.TAIL_X_ROOT, B.FPC_ROOT_Z, stiff_x0, B.SLOT_Z, R, a)
    flex = ribbon_solid(pts, B.TAIL_Y0, B.TAIL_Y1, B.FPC_T)
    stiff = B.box(B.FPC_TIP_X, stiff_x0, B.TAIL_Y0, B.TAIL_Y1,
                  B.SLOT_Z - B.FPC_T / 2, B.SLOT_Z + B.FPC_T / 2)
    # they share a face at stiff_x0; union produces one continuous tail
    fpc = flex.union(stiff)
    real = path_length(pts)
    total = real + stiff_len
    info = {
        "target_flex_len": Lflex, "stiffener_len": stiff_len,
        "stiffener_start_x": stiff_x0,
        "stiffener_outside_mouth": stiff_x0 - B.FPC_MOUTH_X,
        "R": R, "a_out": a,
        "vertical_b": d - 2 * R,
        "flex_path_length": real, "total_tail_length": total,
        "rightmost_centerline_x": max(p[0] for p in pts),
        "rightmost_outer_x": max(p[0] for p in pts) + B.FPC_T / 2,
        "clearance_to_chamber_inner_wall": B.CHAMBER_X1 - (max(p[0] for p in pts) + B.FPC_T / 2),
    }
    bb = shape(fpc).BoundingBox()
    info["bbox"] = [bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax]
    return fpc, info


def make_connector():
    body = B.box(34.24, 40.04, 12.34, 27.94, 2.5, 4.5)
    slot = B.box(B.FPC_TIP_X - 0.10, 40.35, B.TAIL_Y0 - 0.12, B.TAIL_Y1 + 0.12,
                 B.SLOT_Z - 0.10 - B.FPC_T / 2,
                 B.SLOT_Z + 0.10 + B.FPC_T / 2)
    return body.cut(slot)


def component_blockers():
    """Conservative PCB component boxes (all up to absolute Z=6.5), from read-only PCB parse."""
    g = PG.load_geom()
    blockers = []
    for c in g["comps"].values():
        des = c["des"]
        if des == "FPC1":
            continue
        boxes = []
        for key in ("body", "padbox"):
            bb = c.get(key)
            if bb is None:
                continue
            x0m, y0m, x1m, y1m = bb
            # raw board mil -> layout mm: X=x*0.0254-0.066, Y=0.066-y*0.0254
            xs = [x0m * 0.0254 - 0.066, x1m * 0.0254 - 0.066]
            ys = [0.066 - y1m * 0.0254, 0.066 - y0m * 0.0254]
            boxes.append((min(xs), max(xs), min(ys), max(ys)))
        if not boxes:
            continue
        x0 = min(b[0] for b in boxes); x1 = max(b[1] for b in boxes)
        y0 = min(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
        # make tiny boxes strictly positive
        if x1 - x0 < 0.05: x0 -= 0.025; x1 += 0.025
        if y1 - y0 < 0.05: y0 -= 0.025; y1 += 0.025
        # U7 slide switch extends through the bottom wall slot up to Z=7.2;
        # the support frame has a matching switch gap.
        top = 7.2 if des == "U7" else 6.5
        blockers.append((des, B.box(x0, x1, y0, y1, B.BOARD_TOP, top),
                         (x0, x1, y0, y1, top)))
    return blockers


def main():
    base = B.make_base()
    lid = B.make_lid()
    door = B.make_battery_door()
    panel = B.box(B.EPD_X, B.EPD_X1, B.EPD_Y, B.EPD_Y1, B.PANEL_Z0, B.PANEL_Z1)
    board = B.box(0, 40, 0, 40, B.STANDOFF, B.BOARD_TOP)
    conn = make_connector()

    report = {"parts": {}, "checks": {}, "fpc": {}, "support": {}}
    for name, p in (("base", base), ("lid", lid), ("door", door), ("panel", panel),
                    ("connector", conn), ("board", board)):
        bb = shape(p).BoundingBox()
        report["parts"][name] = {
            "valid": bool(shape(p).isValid()),
            "volume": vol(p),
            "bbox": [bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax],
            "solids": len(shape(p).Solids()) if hasattr(shape(p), "Solids") else None,
        }

    checks = report["checks"]
    checks["base_lid_overlap"] = overlap_vol(base, lid)
    checks["base_door_overlap"] = overlap_vol(base, door)
    checks["panel_lid_overlap"] = overlap_vol(panel, lid)
    checks["panel_base_overlap"] = overlap_vol(panel, base)
    checks["panel_connector_overlap"] = overlap_vol(panel, conn)
    checks["panel_board_overlap"] = overlap_vol(panel, board)
    checks["board_lid_overlap"] = overlap_vol(board, lid)
    checks["board_base_overlap"] = overlap_vol(board, base)
    checks["connector_lid_overlap"] = overlap_vol(conn, lid)
    checks["connector_base_overlap"] = overlap_vol(conn, base)

    # Support-frame contact locations: lid material just below panel underside
    support_pts = {
        "left_border_1": (6.0, 20.0, 7.45),
        "top_border_1": (20.0, 5.4, 7.45),
        "bottom_border_1": (10.0, 34.5, 7.45),
        "right_border_upper": (37.0, 30.0, 7.45),
        "right_border_lower": (37.0, 11.0, 7.45),
        "aa_open": (20.0, 20.0, 7.45),
        "tail_gap": (40.0, 20.0, 7.45),
        "switch_gap": (20.0, 34.8, 7.45),
        "left_bridge_top": (2.5, 5.0, 7.45),
        "left_bridge_bottom": (2.5, 35.1, 7.45),
        "uv_baffle": (2.854, 7.816, 7.45),
        # point testing: True means solid lid material at the probe point
        "aa_flare_lower_has_material": (6.5, 20.0, 9.3),
        "aa_flare_top_has_material": (6.5, 20.0, 10.3),
    }
    for k, (x, y, z) in support_pts.items():
        report["support"][k] = inside(lid, x, y, z)
    checks["aa_flare_lower_is_open"] = not report["support"]["aa_flare_lower_has_material"]
    checks["aa_flare_top_land_is_solid"] = report["support"]["aa_flare_top_has_material"]

    # Component blockers
    blockers = component_blockers()
    comp_hits = []
    comp_panel_hits = []
    for des, blk, ext in blockers:
        v = overlap_vol(blk, lid)
        if isinstance(v, float):
            if v > 1e-4:
                comp_hits.append((des, v, ext))
        else:
            comp_hits.append((des, v, ext))
        vp = overlap_vol(blk, panel)
        if isinstance(vp, float):
            if vp > 1e-4:
                comp_panel_hits.append((des, vp, ext))
        else:
            comp_panel_hits.append((des, vp, ext))
    checks["component_blocker_count"] = len(blockers)
    checks["component_lid_intersections"] = comp_hits
    checks["component_panel_intersections"] = comp_panel_hits
    checks["component_max_assumed_top_non_switch"] = 6.5
    checks["component_MAX_assumed_top_switch_U7"] = 7.2
    checks["component_to_shelf_bottom_clearance_non_switch"] = B.SUPPORT_Z0 - 6.5
    checks["component_to_panel_clearance_non_switch"] = B.PANEL_Z0 - 6.5
    checks["component_to_panel_clearance_switch_U7"] = B.PANEL_Z0 - 7.2

    # FPC correlated tolerance cases: (tail total, stiffener length, flex)
    for label, L, stiff_len in (
        ("short_worst_total14.0_stiff6.3_flex7.7", 7.70, 6.30),
        ("nominal_total14.3_stiff6.0_flex8.3", 8.30, 6.00),
        ("long_worst_total14.6_stiff5.7_flex8.9", 8.90, 5.70),
    ):
        fpc, info = make_fpc(L, stiff_len)
        info["valid"] = bool(shape(fpc).isValid())
        info["overlap_lid"] = overlap_vol(fpc, lid)
        info["overlap_base"] = overlap_vol(fpc, base)
        info["overlap_panel"] = overlap_vol(fpc, panel)
        info["overlap_connector"] = overlap_vol(fpc, conn)
        # explicit minimum clearances to chamber surfaces and shelf
        info["clearance_to_shelf_top"] = info["bbox"][4] - B.SPLIT_Z
        info["clearance_to_chamber_roof"] = B.CHAMBER_Z1 - info["bbox"][5]
        info["clearance_to_chamber_side_y"] = min(B.TAIL_Y0 - B.CHAMBER_Y0,
                                                   B.CHAMBER_Y1 - B.TAIL_Y1)
        report["fpc"][label] = info
        if label.startswith("nominal_"):
            cq.exporters.export(fpc, os.path.join(HERE, "fpc-path-validation.step"))
            cq.exporters.export(fpc, os.path.join(HERE, "fpc-path-validation.stl"))

    # screw engagement / pilot wall checks (analytic, from actual design dims)
    checks["screw_lid_M2x12"] = {
        "bearing_z": B.LID_OUTER_Z - B.CBORE_DEPTH,
        "tip_z": B.LID_OUTER_Z - B.CBORE_DEPTH - 12.0,
        "boss_top_z": B.STANDOFF,
        "pilot_bottom_z": B.BOSS_HOLE_BOTTOM_Z,
        "thread_engagement": B.STANDOFF - (B.LID_OUTER_Z - B.CBORE_DEPTH - 12.0),
        "tip_clearance_to_pilot_bottom": (B.LID_OUTER_Z - B.CBORE_DEPTH - 12.0) - B.BOSS_HOLE_BOTTOM_Z,
        "wall_to_battery_pilot_top": B.BOSS_HOLE_BOTTOM_Z - (B.DOOR_TOP + B.BAY_SCREW_DEPTH),
    }
    door_bearing = B.BAY_BOT + B.BAY_SCREW_CB_D
    door_tip = door_bearing + 3.0          # screw goes upward (+Z)
    door_pilot_bottom = B.DOOR_TOP + B.BAY_SCREW_DEPTH
    checks["screw_door_M2x3"] = {
        "bearing_z": door_bearing,
        "tip_z": door_tip,
        "post_top_z": B.DOOR_TOP,
        "pilot_bottom_z": door_pilot_bottom,
        "thread_engagement": door_tip - B.DOOR_TOP,
        "tip_clearance_to_pilot_bottom": door_pilot_bottom - door_tip,
        "pilot_length_in_post": B.BAY_SCREW_DEPTH,
    }
    checks["panel_roof_thickness"] = B.LID_OUTER_Z - B.EPD_ROOF_Z
    checks["panel_to_roof_clearance_nominal"] = B.EPD_ROOF_Z - B.PANEL_Z1
    checks["panel_to_roof_clearance_max_sheet_tol"] = B.EPD_ROOF_Z - (B.PANEL_Z0 + 0.85 + 0.15)
    checks["main_right_wall_above_panel"] = B.LID_MAIN_XMAX - (B.EPD_X1 + B.EPD_POCKET_CLR)
    checks["ear_wall_thickness"] = B.EAR_X1 - B.CHAMBER_X1
    checks["chamber_roof_thickness"] = B.LID_OUTER_Z - B.CHAMBER_Z1
    checks["chamber_y_clearance_each_side"] = min(B.TAIL_Y0 - B.CHAMBER_Y0,
                                                   B.CHAMBER_Y1 - B.TAIL_Y1)
    checks["fpc_tip_insertion_depth"] = B.FPC_MOUTH_X - B.FPC_TIP_X
    checks["fpc_stiffener_outside_mouth_nominal"] = B.STIFF_X0 - B.FPC_MOUTH_X
    checks["fpc_stiffener_outside_mouth_range"] = [0.2, 0.8]
    checks["fpc_tail_total_range"] = [14.0, 14.6]
    checks["fpc_stiffener_range"] = [5.7, 6.3]
    checks["fpc_flexible_range"] = [7.7, 8.9]

    out_json = os.path.join(HERE, "validation.json")
    with open(out_json, "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
