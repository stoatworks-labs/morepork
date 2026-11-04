#!/usr/bin/env python3
"""
Hand pass: ground stitching vias, tying the two outer ground pours to the In1
plane (and to each other) so the pours aren't islands hanging off a few pad
connections, and so return currents have a short way down wherever they are.

A via goes on a 4 mm grid over the board, and along the edge at 1.5 mm in,
wherever it fits: clear of every other net's copper on every layer (it is a
through via), out of every rule area that bans vias (the NFC coil, the ESP32's
antenna and underside), out of every part's courtyard, and at least 1 mm from
the impedance-controlled pairs, so it doesn't sit in the gap the pours leave
them.

    <KiCad python> hardware/rev-a/scripts/hand/stitch.py
"""
import math

import hand_lib as H
from hand_lib import L, pcbnew

GRID, EDGE_IN, EDGE_STEP = 4.0, 1.5, 3.0
VIA_D, VIA_DRILL = 0.6, 0.3
CLEAR = 0.25            # via copper to other-net copper (the Power class wants 0.2)
VIA_GAP = 0.4           # via to via
PAIR_GAP = 1.0          # via centre to an impedance-controlled track's edge


def main():
    b = L.load()
    T = pcbnew.ToMM
    def xy(v):
        return (T(v.x) - L.OX, T(v.y) - L.OY)
    gnd = b.FindNet("GND").GetNetCode()
    r = VIA_D / 2
    # Obstacles, board mm: (kind, data, net code)
    segs, vias = [], []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.append((xy(t.GetPosition()), T(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetCode()))
        else:
            segs.append((xy(t.GetStart()), xy(t.GetEnd()), T(t.GetWidth()) / 2, t.GetNetCode(),
                         t.GetNet().GetNetClassName()))
    pads = []
    for p in b.GetPads():
        bb = p.GetBoundingBox()
        pads.append(((T(bb.GetLeft()) - L.OX, T(bb.GetTop()) - L.OY, T(bb.GetRight()) - L.OX,
                      T(bb.GetBottom()) - L.OY), p))
    courtyards = []
    for f in b.GetFootprints():
        for side in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            c = f.GetCourtyard(side)
            if c.OutlineCount():
                courtyards.append(c)
    keepouts = [z for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]
                if z.GetIsRuleArea() and z.GetDoNotAllowVias()]

    def point_seg(pt, a, e):
        dx, dy = e[0] - a[0], e[1] - a[1]
        l2 = dx * dx + dy * dy
        u = 0 if l2 == 0 else max(0, min(1, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / l2))
        return math.hypot(pt[0] - a[0] - u * dx, pt[1] - a[1] - u * dy)

    placed = []

    def fits(x, y):
        if not (1.0 <= x <= L.W - 1.0 and 1.0 <= y <= L.H - 1.0):
            return False
        v = L.at(x, y)
        for c in courtyards:
            if c.Contains(v):
                return False
        for z in keepouts:
            if z.Outline().Contains(v) or z.Outline().Collide(v, pcbnew.FromMM(r + 0.05)):
                return False
        for a, e, hw, net, cls in segs:
            d = point_seg((x, y), a, e) - hw
            if "Eth100" in cls or "USB90" in cls:
                if d < PAIR_GAP:
                    return False
            elif net != gnd and d < r + CLEAR:
                return False
        for (vx, vy), vr, net in vias + [((px, py), r, gnd) for px, py in placed]:
            gap = math.hypot(vx - x, vy - y) - vr - r
            if gap < (VIA_GAP if net == gnd else CLEAR):
                return False
        for (l, t, rr, bt), p in pads:
            if l - 2 < x < rr + 2 and t - 2 < y < bt + 2:
                # Ground pads too: a via in or against an SMD pad wicks its solder away.
                poly = p.GetEffectivePolygon(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu,
                                             pcbnew.ERROR_INSIDE)
                if poly.Contains(v):
                    return False
                if T(int(math.sqrt(poly.SquaredDistance(v)))) < r + CLEAR:
                    return False
                if p.GetDrillSize().x and p.GetNetCode() != gnd:
                    hole = T(p.GetDrillSize().x) / 2
                    cx, cy = xy(p.GetPosition())
                    if math.hypot(cx - x, cy - y) - hole - VIA_DRILL / 2 < 0.3:
                        return False
        return True

    spots = [(GRID / 2 + i * GRID, GRID / 2 + j * GRID)
             for i in range(int(L.W / GRID)) for j in range(int(L.H / GRID))]
    n_x, n_y = int((L.W - 2 * EDGE_IN) / EDGE_STEP), int((L.H - 2 * EDGE_IN) / EDGE_STEP)
    edge = ([(EDGE_IN + k * EDGE_STEP, EDGE_IN) for k in range(n_x + 1)] +
            [(EDGE_IN + k * EDGE_STEP, L.H - EDGE_IN) for k in range(n_x + 1)] +
            [(EDGE_IN, EDGE_IN + k * EDGE_STEP) for k in range(n_y + 1)] +
            [(L.W - EDGE_IN, EDGE_IN + k * EDGE_STEP) for k in range(n_y + 1)])
    for x, y in edge + spots:
        if fits(x, y):
            H.via(b, "GND", x, y, VIA_D, VIA_DRILL)
            placed.append((x, y))
    L.save(b)
    print(f"{len(placed)} stitching vias")


if __name__ == "__main__":
    main()
    H.done()
