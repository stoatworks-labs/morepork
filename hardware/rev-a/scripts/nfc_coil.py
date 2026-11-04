#!/usr/bin/env python3
"""
The ST25DV's NFC coil (AE1): its geometry and its inductance, worked out here
and drawn by nfc_coil_footprint.py.

The tag (ST25DV04K) has its tuning capacitor inside, Ctun = 28.5 pF typical
(datasheet), so the coil sets the resonance: f = 1 / (2 pi sqrt(L C)). With
the coil's own capacitance on top, 13.56 MHz wants about 4.4 uH. The coil
aims a little low (resonance a little above 13.56 MHz, where a tag still
reads well), because C36, DNP, across the coil can only pull it down.

It fills the 30 x 20 mm area the layout reserved (the NFC keep-out, no copper
on any layer), 0.5 mm in from its edge, and steps up round the notch where
ANT0/ANT1 come in from below to pads 1 and 2. One layer can't reach 4.4 uH in
that area (about 2 uH at most), so it is two in series: a rectilinear spiral
on F.Cu from pad 1 inward, a via, and the same spiral mirrored left to right
on B.Cu from the via back out to pad 2. Mirrored and run backwards, it turns
the same way as the F.Cu one, so the two add; and as the pads sit either side
of the centre line, it ends on pad 2 with nothing to cross.

Inductance by the Greenhouse method: the sum of each straight segment's
self-inductance and the mutual inductance of every pair of parallel segments
(perpendicular ones have none), exact for centre-line filaments; and, as a
check on one layer, AN2972's closed form for a plain rectangular coil of the
same outside size (which ignores the notch, so it reads a little high).

    python3 hardware/rev-a/scripts/nfc_coil.py          # the chosen coil's report
    python3 hardware/rev-a/scripts/nfc_coil.py --sweep  # turns and widths that fit
"""
import math
import sys

MU0 = 4e-7 * math.pi
CTUN = 28.5e-12          # ST25DV04K internal tuning capacitance, typical
# The coil's own capacitance, estimated: the stacked F.Cu and B.Cu turns are
# about 5 pF through 1.55 mm of FR4 (er 4.4), but turn k on one layer and its
# twin on the other sit (2N-1-2k)/2N of the coil's voltage apart, which makes
# about a third of that across the pads, plus turn-to-turn and the pads.
CPAR = 2.5e-12
F_NFC = 13.56e6
T_CU = 0.035             # 1 oz outer copper, mm
Z_B = 1.55               # F.Cu to B.Cu, mm (JLC04161H-7628, 1.6 mm)

# Footprint coordinates (mm, y down), origin at AE1's centre, which place.py
# puts at board (115.5, 14.5). The keep-out is the courtyard, 30.5 x 20.5, with
# a notch over the pads 6.44 wide from 6.05 below the centre down. All of it is
# symmetric about x = 0, which the mirrored B.Cu spiral relies on.
AREA = (-15.25, -10.25, 15.25, 10.25)
NOTCH = (-3.22, 6.05, 3.22)               # left, top, right
EDGE_GAP = 0.5                            # copper edge to the keep-out's edge
PAD1, PAD2 = (-1.27, 8.0), (1.27, 8.0)    # the terminals the board's ANT0/ANT1 reach

# The chosen coil: turns per layer, track, gap
TURNS, WIDTH, SPACE = 6, 0.4, 0.35
VIA, VIA_DRILL = 0.6, 0.3
VIA_UP = 0.3                              # the via sits this far above the last edge


def lines(k, w, s):
    """Where turn k's edges run (centre lines): the area's outline less the
    notch, k pitches in. Returns x0 (left), y0 (top), x1 (right), y1 (bottom),
    and the notch's left wall, top and right wall."""
    m = EDGE_GAP + w / 2 + k * (w + s)
    return (AREA[0] + m, AREA[1] + m, AREA[2] - m, AREA[3] - m,
            NOTCH[0] - m, NOTCH[1] - m, NOTCH[2] + m)


def spiral(turns, w, s):
    """The F.Cu spiral's corners, pad 1 to the via. Each turn runs left along
    the notch's top, down its left wall, left along the bottom, up the left
    side, along the top, down the right side, left along the bottom and up the
    notch's right wall, every edge one pitch inside the same edge a turn
    earlier, so a corner is where one turn's edge meets the next's."""
    pts = [PAD1, (PAD1[0], lines(0, w, s)[5])]
    for k in range(turns):
        x0, y0, x1, y1, nl, nt, nr = lines(k, w, s)
        if nt - y0 < 3 * (w + s) or nl - x0 < 3 * (w + s):
            raise ValueError(f"turn {k} has no room")
        pts += [(nl, nt), (nl, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1), (nr, y1)]
        nt_next = lines(k + 1, w, s)[5]
        pts.append((nr, nt_next))
    # the last edge runs on along the next turn's notch top, then a stub up to
    # the via (clear of the corner a pitch below), where the mirrored spiral starts
    pts.append((lines(turns - 1, w, s)[4], pts[-1][1]))
    pts.append((pts[-1][0], pts[-1][1] - VIA_UP))
    return pts


def path(turns, w, s):
    """The coil as (x0, y0, x1, y1, z) straight segments in the order current
    flows, pad 1 to pad 2: z 0 on F.Cu, -Z_B on B.Cu. Returns them, the F.Cu
    and B.Cu corner lists, and the via."""
    f = spiral(turns, w, s)
    via = f[-1]
    b = [via] + [(-x, y) for x, y in reversed(f[:-2])]
    if abs(b[1][0] - via[0]) > 1e-9:
        raise ValueError("the mirrored spiral doesn't start under the via")
    segs = [(p[0], p[1], q[0], q[1], 0.0) for p, q in zip(f, f[1:])]
    segs += [(p[0], p[1], q[0], q[1], -Z_B) for p, q in zip(b, b[1:])]
    return [g for g in segs if math.hypot(g[2] - g[0], g[3] - g[1]) > 1e-9], f, b, via


def self_l(l, w):
    """Straight rectangular bar, length l, width w, thickness T_CU (mm), in H."""
    l, wt = l * 1e-3, (w + T_CU) * 1e-3
    return MU0 * l / (2 * math.pi) * (math.log(2 * l / wt) + 0.50049 + wt / (3 * l))


def mutual(a, b):
    """Mutual inductance of two straight filaments (x0, y0, x1, y1, z), mm, in H:
    zero unless parallel; current direction gives the sign."""
    ha, hb = a[1] == a[3], b[1] == b[3]
    if ha != hb:
        return 0.0
    if ha:
        a1, b1, a2, b2 = sorted((a[0], a[2])) + sorted((b[0], b[2]))
        sa, sb = math.copysign(1, a[2] - a[0]), math.copysign(1, b[2] - b[0])
        d = math.hypot(a[1] - b[1], a[4] - b[4])
    else:
        a1, b1, a2, b2 = sorted((a[1], a[3])) + sorted((b[1], b[3]))
        sa, sb = math.copysign(1, a[3] - a[1]), math.copysign(1, b[3] - b[1])
        d = math.hypot(a[0] - b[0], a[4] - b[4])

    def g(u):
        u *= 1e-3
        if d < 1e-9:         # collinear: the ln(d) terms cancel between the four
            return abs(u) * math.log(2 * abs(u)) - abs(u) if u else 0.0
        dd = d * 1e-3
        return u * math.asinh(u / dd) - math.hypot(u, dd)

    return sa * sb * MU0 / (4 * math.pi) * (g(b1 - a2) - g(a1 - a2) - g(b1 - b2) + g(a1 - b2))


def greenhouse(segs, w):
    total = sum(self_l(math.hypot(s[2] - s[0], s[3] - s[1]), w) for s in segs)
    for i, a in enumerate(segs):
        for b in segs[i + 1:]:
            total += 2 * mutual(a, b)
    return total


def an2972(turns, w, s):
    """AN2972's rectangular coil on one layer, outside a0 x b0 (mm), in H;
    p = 1.8 for etched coils."""
    m = EDGE_GAP
    a0, b0 = AREA[2] - AREA[0] - 2 * m, AREA[3] - AREA[1] - 2 * m
    a, b = (a0 - turns * (w + s)) * 1e-3, (b0 - turns * (w + s)) * 1e-3
    d = 2 * (T_CU + w) * 1e-3 / math.pi
    c = math.hypot(a, b)
    x1 = a * math.log(2 * a * b / (d * (a + c)))
    x2 = b * math.log(2 * a * b / (d * (b + c)))
    x3 = 2 * (a + b - c)
    x4 = (a + b) / 4
    return MU0 / math.pi * (x1 + x2 - x3 + x4) * turns ** 1.8


def resonance(l, c=CTUN + CPAR):
    return 1 / (2 * math.pi * math.sqrt(l * c))


def resistance(segs, w):
    """DC resistance, ohms (copper 1.72e-8 ohm m)."""
    length = sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs) * 1e-3
    return 1.72e-8 * length / (w * 1e-3 * T_CU * 1e-3)


def report(turns=TURNS, w=WIDTH, s=SPACE):
    segs, f, b, via = path(turns, w, s)
    l = greenhouse(segs, w)
    f_only = [g for g in segs if g[4] == 0.0]
    return {"turns": turns, "width": w, "space": s, "L_uH": l * 1e6,
            "one_layer_uH": greenhouse(f_only, w) * 1e6, "one_layer_AN2972_uH": an2972(turns, w, s) * 1e6,
            "f_MHz": resonance(l) / 1e6, "f_Ctun_only_MHz": resonance(l, CTUN) / 1e6,
            "C36_for_13.56_pF": (1 / ((2 * math.pi * F_NFC) ** 2 * l) - CTUN - CPAR) * 1e12,
            "R_dc_ohm": resistance(segs, w), "via": via, "segments": len(segs)}


def main():
    if "--sweep" in sys.argv:
        print(" N  w     s     L(uH)  1 layer (AN2972)  f(MHz)  C36 for 13.56 (pF)")
        for turns in range(3, 9):
            for w in (0.3, 0.4, 0.5):
                for s in (0.3, 0.35, 0.4):
                    try:
                        r = report(turns, w, s)
                    except ValueError:
                        continue
                    print(f"{turns:2d}  {w:.2f}  {s:.2f}  {r['L_uH']:.3f}  {r['one_layer_uH']:.3f} ({r['one_layer_AN2972_uH']:.3f})  "
                          f"{r['f_MHz']:.2f}   {r['C36_for_13.56_pF']:+.1f}")
        return
    r = report()
    for k, v in r.items():
        print(f"{k:20s} {v:.3f}" if isinstance(v, float) else f"{k:20s} {v}")


if __name__ == "__main__":
    main()
