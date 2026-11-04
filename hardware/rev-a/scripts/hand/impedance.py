#!/usr/bin/env python3
"""
Differential pair geometry for Rev A on JLC's JLC04161H-7628 4-layer stack
(outer layer, referenced to the In1 GND plane through 7628 prepreg).

    python3 -I hardware/rev-a/scripts/hand/impedance.py

The 100 ohm Ethernet pair is JLC's own calculator result for this stack,
recorded on Cuckoo: 0.2113 mm track, 0.1849 mm gap. The 90 ohm USB pair is
worked out from it: IPC-2141's edge-coupled microstrip formula, scaled so it
gives exactly 100 ohm at JLC's point, then solved for 90 ohm. Close to the JLC
point that's a fair estimate, not a field solve: put both into JLC's
calculator before ordering, and order with impedance control.
"""
import math

ER, H, T = 4.4, 0.2104, 0.035      # 7628 prepreg: dielectric constant, thickness mm; 1 oz finished
JLC_100 = (0.2113, 0.1849)          # width, gap mm for 100 ohm (JLC calculator)


def z0(w):
    return 87 / math.sqrt(ER + 1.41) * math.log(5.98 * H / (0.8 * w + T))


def zdiff(w, s):
    return 2 * z0(w) * (1 - 0.48 * math.exp(-0.96 * s / H))


SCALE = 100 / zdiff(*JLC_100)


def solve_w(target, s):
    lo, hi = 0.05, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if SCALE * zdiff(mid, s) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


if __name__ == "__main__":
    print(f"IPC-2141 at JLC's 100 ohm point: {zdiff(*JLC_100):.1f} ohm -> scale {SCALE:.3f}")
    for target, s in ((100, 0.185), (90, 0.15), (90, 0.185)):
        w = solve_w(target, s)
        print(f"{target} ohm, gap {s:.3f} mm: width {w:.3f} mm")
