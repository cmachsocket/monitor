#!/usr/bin/env python3
"""Dump world-coordinate geometry from pcb/PCB_monitor.epcb2.

Usage:
  python3 scripts/pcb_geom.py boxes         # each comp body bbox + pads bbox (mil)
  python3 scripts/pcb_geom.py summary       # board size, occupancy, edge clearances
  python3 scripts/pcb_geom.py overlaps      # comp body/pad overlap check
  python3 scripts/pcb_geom.py json > /tmp/opencode/layout.json
"""
import json, math, os, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_parse as pp


def xform(px, py, cx, cy, deg, mirror=False):
    """Footprint-local point -> world using component x,y,angle (EasyEDA rotation)."""
    if mirror:
        px = -px
    # EasyEDA: footprint coords are relative to comp origin, rotated by angle (CCW in y-up)
    rx, ry = pp.rot(px, py, deg)
    return cx + rx, cy + ry


def shape_points(shape):
    """Return list of (x,y) points approximating a footprint drawing shape."""
    t, b = shape
    path = b.get('path') or []
    pts = []
    if t == 'POLY' or t == 'FILL':
        # path format: ["CIRCLE",x,y,r] or [x,y,"L",x,y,...,"CIRCLE",...]
        i = 0
        n = len(path)
        while i < n:
            v = path[i]
            if v == 'CIRCLE':
                cx, cy, r = path[i + 1], path[i + 2], path[i + 3]
                pts += [(cx - r, cy - r), (cx + r, cy + r)]
                i += 4
            elif v in ('L', 'ARC', 'A'):
                # skip arc params; take following numeric pairs as points
                i += 1
            else:
                if isinstance(v, (int, float)):
                    # find next numeric pair
                    if i + 2 < n:
                        x, y = path[i], path[i + 1]
                        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                            pts.append((x, y))
                            i += 2
                            continue
                    i += 1
                else:
                    i += 1
    elif t == 'RECT':
        x, y, w, h = b.get('x'), b.get('y'), b.get('width'), b.get('height')
        if None not in (x, y, w, h):
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    elif t == 'CIRCLE':
        x, y, r = b.get('centerX'), b.get('centerY'), b.get('radius')
        if None not in (x, y, r):
            pts = [(x - r, y - r), (x + r, y + r)]
    elif t == 'ELLIPSE':
        x, y = b.get('centerX'), b.get('centerY')
        rx, ry = b.get('radiusX'), b.get('radiusY')
        if None not in (x, y, rx, ry):
            pts = [(x - rx, y - ry), (x + rx, y + ry)]
    return pts


def pad_points(pad):
    cx, cy = pad.get('centerX', 0), pad.get('centerY', 0)
    ang = pad.get('padAngle', 0)
    dp = pad.get('defaultPad') or {}
    w, h = dp.get('width', 0), dp.get('height', 0)
    r = dp.get('radius', 0) or 0
    cx += pad.get('padOffsetX', 0) or 0
    cy += pad.get('padOffsetY', 0) or 0
    # relative angle (pad rotation within footprint) + padAngle
    a = (pad.get('relativeAngle', 0) or 0) + ang
    hw, hh = w / 2, h / 2
    corners = []
    for sx, sy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        rx, ry = pp.rot(sx, sy, a)
        corners.append((cx + rx, cy + ry))
    return corners


def comp_geometry(p, comp, fp):
    cx, cy, ang = comp['x'] or 0, comp['y'] or 0, comp['angle'] or 0
    pts = []
    pads = []
    for t, b in fp.get('shapes', []):
        if b.get('layerId') in (48, 9):  # component shape / assembly
            for x, y in shape_points((t, b)):
                pts.append(xform(x, y, cx, cy, ang))
    # also pads world
    pad_nets = {}
    for t, r, b in p['pcb']:
        if t == 'PAD_NET':
            try:
                _, cid, padid, _ = json.loads(r['id'])
                pad_nets[(cid, padid)] = b.get('padNet')
            except Exception:
                pass
    fp_pads = []
    for pd in fp.get('pads', []):
        num = pd.get('num')
        net = pad_nets.get((comp['id'], num))
        wpts = [xform(x, y, cx, cy, ang) for x, y in pad_points(pd)]
        pads.append({'num': num, 'net': net, 'pts': wpts, 'shape': (pd.get('defaultPad') or {}).get('padType'),
                     'w': (pd.get('defaultPad') or {}).get('width'),
                     'h': (pd.get('defaultPad') or {}).get('height'),
                     'plated': pd.get('plated'), 'hole': pd.get('hole')})
        fp_pads.append(pd)
    return pts, pads


def load_geom():
    p = pp.parse()
    comps = pp.get_comps(p)
    comps = {k: v for k, v in comps.items() if v['x'] is not None}
    comp_geoms = {}
    for cid, c in comps.items():
        fp = p['fps'].get(pp.comp_fp_uuid(c)) or {}
        pts, pads = comp_geometry(p, c, fp)
        if pts:
            xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
            body = (min(xs), min(ys), max(xs), max(ys))
        else:
            body = None
        if pads:
            xs = [q[0] for pt in pads for q in pt['pts']]
            ys = [q[1] for pt in pads for q in pt['pts']]
            pbox = (min(xs), min(ys), max(xs), max(ys))
        else:
            pbox = None
        comp_geoms[cid] = {'des': pp.comp_designator(c), 'x': c['x'], 'y': c['y'], 'angle': c['angle'],
                           'body': body, 'padbox': pbox, 'pads': pads,
                           'fp': pp.comp_fp_uuid(c), 'fp_title': fp.get('title')}
    info = {'comps': comp_geoms}
    for t, r, b in p['pcb']:
        if t == 'POLY' and b.get('polyType') == 'BOARD_OUTLINE':
            info['outline'] = b.get('path')
    return info


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'summary'
    g = load_geom()
    if cmd == 'json':
        json.dump(g, sys.stdout)
    elif cmd == 'boxes':
        for c in sorted(g['comps'].values(), key=lambda c: c['des']):
            b = c['body']; pb = c['padbox']
            print(f"{c['des']:5s} ({c['x']:7.1f},{c['y']:7.1f}) r={c['angle']:5.1f} "
                  f"body={tuple(round(v,1) for v in b) if b else None} "
                  f"pads={tuple(round(v,1) for v in pb) if pb else None} {c['fp_title']}")
