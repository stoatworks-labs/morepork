#!/usr/bin/env python3
"""
Hand pass: the reference designators left on the silkscreen (finish.py keeps
the connectors, ICs, switches, test points, holes and front-panel LEDs there).
The parts the hand pass moved left some of them on a neighbour's outline or
pads, where the fab clips silk away (the Gerbers subtract the mask), and the
mounting holes' sat off the board edge.

Each one that touches another silk item, exposed copper or the edge moves to
the nearest spot beside its own part where it touches none of them with
MARGIN to spare, and isn't under another part's body (courtyard) either, on a
0.25 mm grid out to REACH. Size and angle stay. Every visible reference on
F.Silkscreen is set to 1.0 mm text with a 0.15 mm stroke, JLC's legible
minimum. The connector outlines that run to the edge stay: those parts hang
over it by design.

    <KiCad python> hardware/rev-a/scripts/hand/silk.py
"""
import math

import hand_lib as H
from hand_lib import L, pcbnew

MARGIN = 0.15           # silk text to other silk, to exposed copper, to the edge
STEP, REACH = 0.25, 4.0
SIZE, STROKE = 1.0, 0.15


def poly(item, layer, grow=0.0):
    p = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(p, layer, pcbnew.FromMM(grow), pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE)
    return p


def box(p):
    bb = p.BBox()
    T = pcbnew.ToMM
    return (T(bb.GetLeft()) - L.OX, T(bb.GetTop()) - L.OY, T(bb.GetRight()) - L.OX, T(bb.GetBottom()) - L.OY)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def hits(p, obstacles, grow_box=0.0):
    bp = box(p)
    bp = (bp[0] - grow_box, bp[1] - grow_box, bp[2] + grow_box, bp[3] + grow_box)
    for ob, q in obstacles:
        if overlap(bp, ob):
            i = pcbnew.SHAPE_POLY_SET(p)
            i.BooleanIntersection(q)
            if i.OutlineCount():
                return True
    return False


def main():
    b = L.load()
    S = pcbnew.F_SilkS
    fps = list(b.GetFootprints())
    texts = [f.Reference() for f in fps if f.Reference().GetLayer() == S and f.Reference().IsVisible()]
    for t in texts:
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(SIZE), pcbnew.FromMM(SIZE)))
        t.SetTextThickness(pcbnew.FromMM(STROKE))

    fixed = {}

    def obstacles(grow, skip=None, courtyards=False):
        """Everything a silk reference may not touch, grown by `grow`: other
        silk (outlines, the other references, where they are now), F.Cu pads,
        and optionally the courtyards of every part but the text's own (`skip`,
        a reference: SWIG hands back a new wrapper each call, so `is` fails)."""
        if grow not in fixed:
            fixed[grow] = []
            for f in fps:
                for g in f.GraphicalItems():
                    if g.GetLayer() == S:
                        q = poly(g, S, grow)
                        fixed[grow].append((f, False, box(q), q))
                for p in f.Pads():
                    if p.IsOnLayer(pcbnew.F_Cu):
                        q = poly(p, pcbnew.F_Cu, grow)
                        fixed[grow].append((f, False, box(q), q))
                c = f.GetCourtyard(pcbnew.F_CrtYd)
                if c.OutlineCount():
                    fixed[grow].append((f, True, box(c), c))
        out = [(bb, q) for f, crtyd, bb, q in fixed[grow] if not crtyd or (courtyards and f.GetReference() != skip)]
        for t in texts:
            if t.GetParentFootprint().GetReference() != skip:
                q = poly(t, S, grow)
                out.append((box(q), q))
        return out

    def on_board(p, m):
        x0, y0, x1, y1 = box(p)
        return x0 >= m and y0 >= m and x1 <= L.W - m and y1 <= L.H - m

    moved = []
    for t in texts:
        f = t.GetParentFootprint()
        here = poly(t, S)
        if on_board(here, 0) and not hits(here, obstacles(0, skip=f.GetReference())):
            continue
        obst = obstacles(MARGIN, skip=f.GetReference(), courtyards=True)
        c = f.GetCourtyard(pcbnew.F_CrtYd)
        part = box(c) if c.OutlineCount() else box(poly(f, pcbnew.F_Cu))
        x0, y0 = pcbnew.ToMM(t.GetPosition().x) - L.OX, pcbnew.ToMM(t.GetPosition().y) - L.OY
        tw, th = box(here)[2] - box(here)[0], box(here)[3] - box(here)[1]
        # candidate text centres round the part, nearest the part (then nearest where it was) first
        cands = []
        n = int((REACH + max(tw, th)) / STEP) + 1
        cx, cy = (part[0] + part[2]) / 2, (part[1] + part[3]) / 2
        hw, hh = (part[2] - part[0]) / 2, (part[3] - part[1]) / 2
        for i in range(-int(hw / STEP) - n, int(hw / STEP) + n + 1):
            for j in range(-int(hh / STEP) - n, int(hh / STEP) + n + 1):
                x, y = cx + i * STEP, cy + j * STEP
                gx = max(part[0] - (x + tw / 2), (x - tw / 2) - part[2], 0)
                gy = max(part[1] - (y + th / 2), (y - th / 2) - part[3], 0)
                gap = math.hypot(gx, gy)
                if 0 < gap <= REACH:
                    cands.append((round(gap / STEP), math.hypot(x - x0, y - y0), x, y))
        cands.sort()
        for _, _, x, y in cands:
            t.SetPosition(L.at(x, y))
            p = poly(t, S)
            if on_board(p, MARGIN) and not hits(p, obst):
                moved.append((f.GetReference(), round(x, 2), round(y, 2)))
                break
        else:
            t.SetPosition(L.at(x0, y0))
            raise SystemExit(f"no room for {f.GetReference()}'s reference within {REACH} mm")
    L.save(b)
    print(f"moved {len(moved)} references: " + ", ".join(f"{r} to ({x}, {y})" for r, x, y in moved))


if __name__ == "__main__":
    main()
    H.done()
