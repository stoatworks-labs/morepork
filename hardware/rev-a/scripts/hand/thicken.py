#!/usr/bin/env python3
"""
Hand pass: widen the power tracks Freerouting necked down. Wherever it ran
out of room it fell back to 0.15 mm (its neck width), so VBUS ran 50 mm at
0.15 mm, and parts of the 12 V outputs and +VDC were left thinner than their
class. Each track on these nets narrower than its class width is widened to
the class width, or as far as the copper round it allows, keeping each net's
own class clearance (pads, other tracks and vias on that layer; the pours
reflow round whatever is there). DRC afterwards is the check.

    <KiCad python> hardware/rev-a/scripts/hand/thicken.py
"""
import math

import os
import sys

import hand_lib as H
from hand_lib import L, pcbnew

sys.path.insert(0, os.path.dirname(H.HERE))
import board_setup  # noqa: E402

# Class clearances: the generator's, and the two the hand pass added.
CLEAR = {name: c[1] for name, c in board_setup.NETCLASSES.items()}
CLEAR.update({"Eth100": 0.15, "USB90": 0.10})

# VBUS feeds the USB-C PD buck (pd.py) as well as the logic: up to about 1.2 A at 15 V.
TARGET = {"+VDC": 0.6, "OUTA_12V": 0.6, "OUTB_12V": 0.6, "/Power in/VLOGIC": 0.6,
          "XLR_IN_PWR": 0.6, "VBUS": 0.8, "Earth": 0.4}
MARGIN = 0.02           # a little more than the rule, against rounding
STEP = 0.05             # widths are rounded down to this


def seg_dist(p, q, a, b):
    """Distance between segments pq and ab."""
    def pt(x, s0, s1):
        dx, dy = s1[0] - s0[0], s1[1] - s0[1]
        l2 = dx * dx + dy * dy
        t = 0 if l2 == 0 else max(0, min(1, ((x[0] - s0[0]) * dx + (x[1] - s0[1]) * dy) / l2))
        return math.hypot(x[0] - s0[0] - t * dx, x[1] - s0[1] - t * dy)
    def cross(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    d1, d2 = cross(p, q, a), cross(p, q, b)
    d3, d4 = cross(a, b, p), cross(a, b, q)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0
    return min(pt(p, a, b), pt(q, a, b), pt(a, p, q), pt(b, p, q))


def main():
    b = L.load()
    T = pcbnew.ToMM
    def clearance(net):
        n = b.FindNet(net) if net else None
        names = n.GetNetClassName().split(",") if n else ["Default"]
        return max(CLEAR.get(x.strip(), CLEAR["Default"]) for x in names)
    def xy(v):
        return (T(v.x), T(v.y))
    tracks = [t for t in b.GetTracks()]
    pads = list(b.GetPads())
    widened, kept = 0, []
    for t in tracks:
        n = t.GetNetname()
        if t.GetClass() != "PCB_TRACK" or n not in TARGET or t.IsLocked():
            continue
        w0 = T(t.GetWidth())
        if w0 >= TARGET[n] - 1e-6:
            continue
        p, q = xy(t.GetStart()), xy(t.GetEnd())
        layer = t.GetLayer()
        reach = TARGET[n] / 2 + 0.5
        lo = (min(p[0], q[0]) - reach, min(p[1], q[1]) - reach, max(p[0], q[0]) + reach, max(p[1], q[1]) + reach)
        room = TARGET[n] / 2
        for o in tracks:
            if o.GetNetname() == n or o.m_Uuid.AsString() == t.m_Uuid.AsString():
                continue
            c = max(clearance(n), clearance(o.GetNetname())) + MARGIN
            if o.GetClass() == "PCB_VIA":
                v = xy(o.GetPosition())
                if not (lo[0] < v[0] < lo[2] and lo[1] < v[1] < lo[3]):
                    continue
                d = seg_dist(p, q, v, v) - T(o.GetWidth(pcbnew.F_Cu)) / 2 - c
            else:
                if o.GetLayer() != layer:
                    continue
                a, e = xy(o.GetStart()), xy(o.GetEnd())
                if max(a[0], e[0]) < lo[0] or min(a[0], e[0]) > lo[2] or max(a[1], e[1]) < lo[1] or min(a[1], e[1]) > lo[3]:
                    continue
                d = seg_dist(p, q, a, e) - T(o.GetWidth()) / 2 - c
            room = min(room, d)
        for pd in pads:
            if pd.GetNetname() == n or not pd.IsOnLayer(layer):
                continue
            bb = pd.GetBoundingBox()
            if T(bb.GetRight()) < lo[0] or T(bb.GetLeft()) > lo[2] or T(bb.GetBottom()) < lo[1] or T(bb.GetTop()) > lo[3]:
                continue
            poly = pd.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE)
            c = max(clearance(n), clearance(pd.GetNetname()) if pd.GetNetname() else 0.15) + MARGIN
            k = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.05))
            for i in range(k + 1):
                s = pcbnew.VECTOR2I(int(pcbnew.FromMM(p[0] + (q[0] - p[0]) * i / k)),
                                    int(pcbnew.FromMM(p[1] + (q[1] - p[1]) * i / k)))
                d = 0.0 if poly.Contains(s) else T(int(math.sqrt(poly.SquaredDistance(s))))
                room = min(room, d - c)
        w = math.floor(min(TARGET[n], 2 * room) / STEP) * STEP
        if w > w0 + 1e-6:
            t.SetWidth(pcbnew.FromMM(w))
            widened += 1
        else:
            kept.append((n, w0, round(T(t.GetLength()), 2)))
    L.save(b)
    print(f"widened {widened} tracks")
    for n, w0, ln in kept:
        print(f"  left {n} at {w0} mm over {ln} mm: no room")


if __name__ == "__main__":
    main()
    H.done()
