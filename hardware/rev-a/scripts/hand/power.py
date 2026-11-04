#!/usr/bin/env python3
"""
Hand pass, the 3.3 V buck (U1, AP63203) and the power OR-ing round it, laid
out the way the AP63203 datasheet asks rather than the way the placer left
them.

The first pass had L1 10 mm from U1's SW pin, joined by 0.15 mm track (the
switch node: the fastest, noisiest current on the board), the input cap's
ground pad on the far side from U1's ground pin, and the +VDC trunk running
diagonally through the middle of it all. Now:

- C2, the 10 uF input cap, sits right under U1, its pads on VIN (pin 3) and
  GND (pin 4), with two ground vias beside it: the smallest input loop the
  package allows. EN (pin 2) is tied to VIN across the pin ends.
- L1 sits 2 mm from SW (pin 5), joined by 1.2 mm copper; the bootstrap cap
  C4 sits over pins 5-6. C5 and C6, the output caps, sit beside L1 on a
  +3V3 bar with vias to the In2 plane; FB (pin 1) senses the plane.
- The +VDC trunk runs down the empty left edge from C1 to the eFuses, with a
  branch to D2. D2, D3 and D4 (the OR diodes from DC in, USB and a
  controller's XLR pin 3) feed a short VLOGIC bar into C2 and U1.
- XLR_IN_PWR's B.Cu run comes up to D4's new place.

    <KiCad python> hardware/rev-a/scripts/hand/power.py
"""
import hand_lib as H
from hand_lib import L, pcbnew

P = "/Power in/"
VL, SW, BST = P + "VLOGIC", P + "SW_3V3", P + "BST_3V3"
PWR, B = 0.6, pcbnew.B_Cu

PLACE = [
    # ref, x, y, orientation
    ("L1", 35.6, 26.0, 0),
    ("C4", 31.75, 23.45, 0),      # BST pad west, SW pad east
    ("C2", 30.0, 29.45, 0),       # VLOGIC pad under VIN, GND pad under GND
    ("C5", 40.0, 24.6, 0),        # +3V3 pad west, toward L1
    ("C6", 40.0, 27.4, 0),
    ("D2", 24.05, 31.6, -90),     # cathode (VLOGIC) north, toward D3; clear of its silk
    ("D4", 34.5, 32.95, 0),       # cathode (VLOGIC) west, toward C2
]
# The first pass's +VDC trunk through the buck, and XLR_IN_PWR's run to D4's old place.
REPLACE = [
    ("+VDC", 13.42, 19.61, 25.32, 31.50), ("+VDC", 25.32, 31.50, 28.51, 31.50),
    ("+VDC", 28.51, 31.50, 33.85, 31.50), ("+VDC", 33.85, 31.50, 35.55, 29.80),
    ("+VDC", 28.51, 50.42, 28.51, 31.50),
    ("XLR_IN_PWR", 34.61, 22.56, 34.10, 22.05), ("XLR_IN_PWR", 42.39, 22.56, 34.61, 22.56),
    ("XLR_IN_PWR", 42.39, 22.56), ("XLR_IN_PWR", 43.66, 23.84, 42.39, 22.56),
    ("XLR_IN_PWR", 43.66, 66.08, 43.66, 23.84),
]
# Old pads whose fanout goes with them: L1.2, C5.1/2, C6.1/2, C2.2, U1.1, U1.4.
OLD_PADS = [(41.4, 26.0), (43.7, 26.05), (43.7, 27.95), (43.65, 24.25), (43.65, 22.35),
            (26.03, 29.65), (28.86, 25.05), (31.14, 26.95)]


def main():
    n = H.strip(nets=[VL, SW, BST], points=OLD_PADS)
    m = H.strip(segments=REPLACE)
    if m != len(REPLACE):
        raise SystemExit(f"found {m} of the {len(REPLACE)} tracks/vias to replace: the board differs")
    print(f"stripped {n + m} tracks/vias")
    b = L.load()
    for ref, x, y, rot in PLACE:
        H.place(b, ref, x, y, rot=rot)
    fp = H.footprints(b)
    u1, c2 = fp["U1"], fp["C2"]

    # Input: VIN and EN to C2, C2's ground to U1's and two vias.
    H.track(b, VL, [(28.45, 26.0), (28.45, 26.95)], 0.4)                 # EN to VIN
    H.track(b, VL, [H.pad_xy(u1, "3"), (28.525, 27.6), H.pad_xy(c2, "1")], PWR)
    H.track(b, "GND", [H.pad_xy(u1, "4"), (31.475, 27.6), H.pad_xy(c2, "2")], PWR)
    for vx, vy in ((32.65, 28.85), (32.65, 30.05)):
        H.track(b, "GND", [H.pad_xy(c2, "2"), (vx, vy)], 0.4)
        H.via(b, "GND", vx, vy)
    # Switch node and bootstrap.
    H.track(b, SW, [H.pad_xy(u1, "5"), (32.5, 26.0)], 0.6)
    H.track(b, SW, [(32.5, 26.0), H.pad_xy(fp["L1"], "1")], 1.2)
    H.track(b, SW, [H.pad_xy(fp["C4"], "2"), (33.4, 24.3), (33.4, 25.6)], 0.4)
    H.track(b, BST, [H.pad_xy(u1, "6"), (30.975, 24.3), H.pad_xy(fp["C4"], "1")], 0.4)
    # Output: L1 to C5 and C6 on a +3V3 bar with two plane vias; their ground to three.
    H.track(b, "+3V3", [H.pad_xy(fp["L1"], "2"), (38.3, 26.0)], 0.8)
    H.track(b, "+3V3", [H.pad_xy(fp["C5"], "1"), (38.3, 24.6), (38.3, 27.4), H.pad_xy(fp["C6"], "1")], 0.8)
    for vy in (25.4, 26.6):
        H.via(b, "+3V3", 38.3, vy)
    H.track(b, "GND", [H.pad_xy(fp["C5"], "2"), (41.95, 24.6), (41.95, 27.4), H.pad_xy(fp["C6"], "2")], 0.6)
    for vy in (24.6, 26.0, 27.4):
        H.via(b, "GND", 41.95, vy)
    # FB senses the 3V3 plane beside the pin.
    H.track(b, "+3V3", [H.pad_xy(u1, "1"), (28.6, 24.05)], 0.3)
    H.via(b, "+3V3", 28.6, 24.05)
    # VLOGIC: D3 and D2 down the west side, C3 and the pins, D4 round the south of C2.
    d2, d3, d4 = fp["D2"], fp["D3"], fp["D4"]
    H.track(b, VL, [H.pad_xy(d3, "1"), (26.72, 26.3), H.pad_xy(fp["C3"], "1"), H.pad_xy(u1, "2")], PWR)
    H.track(b, VL, [H.pad_xy(d2, "1"), H.pad_xy(d3, "1")], PWR)
    H.track(b, VL, [H.pad_xy(d2, "1"), H.pad_xy(c2, "1")], PWR)
    H.track(b, VL, [H.pad_xy(d4, "1"), (28.9, 32.95), (28.525, 32.575), (28.525, 30.5)], PWR)
    # +VDC: the trunk down the left edge, a branch to D2.
    H.track(b, "+VDC", [(13.42, 19.61), (13.42, 33.6)], PWR)
    H.track(b, "+VDC", [(13.42, 33.6), (13.42, 50.19), (13.19, 50.42)], PWR)
    H.track(b, "+VDC", [(13.42, 33.6), H.pad_xy(d2, "2")], PWR)
    # XLR_IN_PWR: its B.Cu run up to a via level with D4, then F.Cu to D4.
    H.track(b, "XLR_IN_PWR", [(43.66, 66.08), (43.66, 32.95)], PWR, layer=B)
    H.via(b, "XLR_IN_PWR", 43.66, 32.95, 0.8, 0.4)
    H.track(b, "XLR_IN_PWR", [(43.66, 32.95), H.pad_xy(d4, "2")], PWR)
    L.save(b)


if __name__ == "__main__":
    main()
    H.done()
