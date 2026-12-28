#!/usr/bin/env python3
"""Parse pcb/PCB_monitor.epcb2 and dump PCB geometry for layout checks.

Usage:
  python3 scripts/pcb_parse.py stats          # counts / net summary
  python3 scripts/pcb_parse.py comps          # component positions (designator, x, y, rot, footprint)
  python3 scripts/pcb_parse.py outline        # board outline + holes + keepouts
"""
import json, math, os, sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, 'pcb', 'PCB_monitor.epcb2')


def parse_line(l):
    """Parse one .epcb2 JSONL line -> (head_dict, body_dict) or None."""
    if not l or not l.startswith('{'):
        return None
    if '||' not in l:
        return None
    a, b = l.split('||', 1)
    try:
        head = json.loads(a)
    except Exception:
        return None
    b = b.strip()
    if b.endswith('|'):
        b = b[:-1]
    try:
        body = json.loads(b) if b else {}
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    return head, body


def parse():
    path = os.environ.get('PCB_FILE', PCB)
    lines = open(path, encoding='utf-8').read().splitlines()
    docs = []
    for i, l in enumerate(lines):
        if l.startswith('{"type":"DOCHEAD"'):
            r = parse_line(l)
            if r and r[0].get('type') == 'DOCHEAD':
                docs.append({'idx': i, 'docType': r[1].get('docType'),
                             'uuid': r[1].get('uuid'), 'title': r[1].get('title')})
    pcb = [d for d in docs if d['docType'] == 'PCB']
    start = pcb[0]['idx']
    end = next((d['idx'] for d in docs if d['idx'] > start), len(lines))
    # footprints: docType == FOOTPRINT, keyed by uuid
    fps = {}
    cur_fp = None
    pcb_recs = []  # (type, head, body) for PCB doc
    for i, l in enumerate(lines):
        r = parse_line(l)
        if not r:
            continue
        head, body = r
        t = head.get('type')
        if t == 'DOCHEAD':
            cur_fp = None
            if body.get('docType') == 'FOOTPRINT':
                cur_fp = fps.setdefault(body.get('uuid'), {'uuid': body.get('uuid'), 'title': None,
                                                          'pads': [], 'shapes': [], 'attrs': {}})
            continue
        if cur_fp is not None:
            if t == 'META':
                cur_fp['title'] = body.get('title')
            elif t == 'PAD':
                cur_fp['pads'].append(body)
            elif t == 'ATTR':
                cur_fp['attrs'][body.get('key')] = body.get('value')
            elif t in ('POLY', 'RECT', 'CIRCLE', 'ELLIPSE', 'FILL'):
                cur_fp['shapes'].append((t, body))
        elif start <= i < end:
            pcb_recs.append((t, head, body))
    return {'lines': lines, 'docs': docs, 'start': start, 'end': end, 'fps': fps, 'pcb': pcb_recs}


def get_comps(p):
    comps = {}
    for t, r, b in p['pcb']:
        if t == 'COMPONENT':
            comps[r['id']] = {'id': r['id'], 'x': b.get('x'), 'y': b.get('y'),
                              'angle': b.get('angle', 0), 'layer': b.get('layerId', 1),
                              'attrs': b.get('attrs', {}), 'attrs2': {}}
    for t, r, b in p['pcb']:
        if t == 'ATTR' and b.get('parentId') in comps:
            comps[b['parentId']]['attrs2'][b.get('key')] = b.get('value')
    return comps


def comp_designator(c):
    return c['attrs2'].get('Designator') or c['attrs'].get('Designator') or c['id']


def comp_fp_uuid(c):
    return c['attrs2'].get('Footprint') or c['attrs'].get('Footprint')


def rot(x, y, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'stats'
    p = parse()
    comps = get_comps(p)
    if cmd == 'stats':
        c = Counter(t for t, r, b in p['pcb'])
        print('PCB record types:', dict(c))
        print('components:', len(comps), 'footprints:', len(p['fps']))
    elif cmd == 'comps':
        for cid, c in sorted(comps.items(), key=lambda kv: comp_designator(kv[1])):
            print(f"{str(comp_designator(c)):6s} x={c['x']!s:>8} y={c['y']!s:>8} rot={c['angle']!s:>6} fp={comp_fp_uuid(c)}")
    elif cmd == 'outline':
        for t, r, b in p['pcb']:
            if t == 'POLY' and b.get('polyType') == 'BOARD_OUTLINE':
                print('OUTLINE', r['id'], b.get('path'))
            if t == 'REGION' and b.get('regionType') == 'PROHIBIT':
                print('PROHIBIT', r['id'], 'L', b.get('layerId'), b.get('path'))
            if t == 'PAD' and b.get('layerId') == 12:
                print('HOLE', r['id'], b.get('centerX'), b.get('centerY'),
                      b.get('hole'), 'plated=', b.get('plated'))
