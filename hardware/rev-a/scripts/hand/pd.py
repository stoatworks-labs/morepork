#!/usr/bin/env python3
"""
Hand pass: the USB-C PD input. U9 (HUSB238) asks the charger for up to 20 V,
U10 (LMR51430) bucks VBUS to 12 V, and D18 ORs that onto +VDC, the eFuses'
rail, with the DC jack, which now comes in through D17 (SCHEMATIC-PLAN.md
section 2). Run after pcb_sync.py has put the new parts on the board (parked
at the origin) and given every pad its net.

- D17 goes into the +VDC trunk on the left edge, under C1. The jack's side of
  it is the new net DC_IN, so J1, C1 and D1's copper is re-drawn on DC_IN; the
  J1 to C1 link was a 0.2 mm fanout stub, now 1.0 mm (it carries the input).
- The buck sits in the empty patch between the trunk and the eFuses' feed
  (x 14-29, y 36-50): SW straight into L2 on the west, C45 and C44 under VIN,
  the boot cap over the top, the EN and FB dividers on the east at their pins,
  C47/C48 under L2, and D18 into the trunk. VBUS comes from D3's anode down a
  B.Cu column (x 21.5) to vias at C44.
- U9 goes right of the USB-C socket, turned so CC1 and CC2 face up: both come
  across under the USB pair on B.Cu (CC2 at y 9.75, CC1 at y 8.75). R54/C43
  filter its VIN, fed from VBUS's via by C35 on B.Cu. Its ground pad has two
  vias, and ISET is tied to it (1.25 A).
- U6's VBUS pin moves to +3V3: its stub and via there become +3V3 (the via
  meets the In2 plane) and the B.Cu link to VBUS goes.
- D19, the VBUS clamp, sits left of the socket, tapped off VBUS's west run.
- C35's ground via goes to make room for CC1/CC2; its pad joins the pour.
- The new passives' references go to F.Fab, as finish.py put every other
  passive's: the silkscreen keeps the parts a person looks for.

Stitching vias in the way are stripped first; stitch.py runs again after this
and fills in round the new parts.

    <KiCad python> hardware/rev-a/scripts/hand/pd.py
"""
import hand_lib as H
from hand_lib import L, pcbnew

from finish import SILK_KEEP, SILK_LEDS  # noqa: E402  (scripts/, on hand_lib's path)

P, U = "/Power in/", "/USB and NFC/"
DC, SW, BST, EN, FB, V12 = (P + n for n in ("DC_IN", "SW_12V", "BST_12V", "EN_12V", "FB_12V", "USB_12V"))
CC1, CC2, PDV = U + "CC1", U + "CC2", U + "PD_VIN"
B = pcbnew.B_Cu

PLACE = [
    # ref, x, y, orientation
    ("D17", 13.42, 23.0, 90),       # anode (DC_IN) north, cathode (+VDC) south, in the trunk
    ("U10", 22.0, 40.0, 0),         # GND, SW, VIN on the west; CB, EN, FB on the east
    ("L2", 16.6, 40.0, 180),        # pad 1 (SW) east, toward U10
    ("C46", 21.6, 37.2, 180),       # BST pad east, SW pad west
    ("C45", 21.7, 42.6, 0),         # VBUS west under VIN, GND east
    ("C44", 21.6, 45.1, 0),
    ("R61", 26.0, 38.5, -90),       # VBUS top, EN bottom
    ("R62", 26.0, 41.7, -90),       # EN top, GND bottom
    ("R59", 26.0, 44.9, 90),        # FB top, USB_12V bottom
    ("R60", 27.8, 44.9, -90),       # FB top, GND bottom
    ("C47", 15.0, 44.6, -90),       # USB_12V top, GND bottom
    ("C48", 17.2, 44.6, -90),
    ("D18", 17.0, 48.6, 0),         # cathode (+VDC) west into the trunk
    ("U9", 93.6, 11.0, -90),        # CC2, CC1, D-, D+, VIN along the top
    ("R54", 96.6, 9.6, 90),         # VBUS bottom, PD_VIN top
    ("C43", 95.6, 7.2, 0),          # PD_VIN west, GND east
    ("D19", 77.6, 12.6, 0),         # cathode (VBUS) west
]
# What the new copper replaces: the trunk segment D17 goes into, the jack's
# copper (re-drawn on DC_IN), U6's VBUS link, C35's ground via.
REPLACE = [
    ("+VDC", 13.42, 19.61, 13.42, 33.6), ("+VDC", 14.0, 13.9, 13.42, 17.3),
    ("+VDC", 13.42, 17.3, 13.42, 17.45), ("+VDC", 13.42, 17.45, 10.55, 17.45),
    ("+VDC", 13.42, 17.45, 13.42, 19.61),
    ("VBUS", 86.6, 14.0, 87.6, 15.0), ("VBUS", 86.46, 15.0, 87.6, 15.0), ("VBUS", 87.6, 15.0),
    ("GND", 90.18, 9.25, 91.2, 9.25), ("GND", 91.2, 9.25),
]
# Stitching vias (GND) out of the way of the new parts and the VBUS column.
CLEAR = [(11.4, 19.3, 15.5, 26.8, "all"), (13.8, 35.8, 29.0, 50.0, "all"), (20.6, 20.8, 22.4, 47.5, "all"),
         (91.6, 6.3, 97.9, 13.3, "all"), (73.9, 10.6, 81.4, 14.6, "all")]


def main():
    n = H.strip(segments=REPLACE)
    if n != len(REPLACE):
        raise SystemExit(f"found {n} of the {len(REPLACE)} tracks/vias to replace: the board differs")
    m = H.strip(boxes=CLEAR, box_only=["GND"])
    print(f"stripped {n} tracks/vias and {m} ground vias")
    # set_netclass re-makes every assignment from the project file on disk, so each
    # class change is saved before the next one reads it.
    b = L.load()
    H.set_netclass(b, "Power", 0.6, 0.2, 0.8, 0.4, [DC, V12, SW])
    L.save(b)
    b = L.load()
    H.set_netclass(b, "Fine", 0.15, 0.1, 0.45, 0.2, [PDV])
    for ref, x, y, rot in PLACE:
        H.place(b, ref, x, y, rot=rot)
    fp = H.footprints(b)
    for ref, *_ in PLACE:
        if not ref.startswith(SILK_KEEP) and ref not in SILK_LEDS:
            fp[ref].Reference().SetLayer(pcbnew.F_Fab)
    pxy = lambda ref, num: H.pad_xy(fp[ref], num)

    # DC in: J1 to C1 to D17's anode, and D1; D17's cathode back onto the trunk.
    H.track(b, DC, [pxy("J1", "1"), pxy("C1", "1"), (13.42, 19.61), pxy("D17", "2")], 1.0)
    H.track(b, DC, [(13.42, 17.45), pxy("D1", "1")], 0.8)
    H.track(b, "+VDC", [pxy("D17", "1"), (13.42, 33.6)], 0.8)

    # The buck. SW: U10 pin 2 into L2, and the boot cap's SW end into L2's top.
    H.track(b, SW, [pxy("U10", "2"), pxy("L2", "1")], 0.6)
    H.track(b, SW, [pxy("C46", "2"), (18.45, 37.2), (18.45, 38.3)], 0.4)
    H.track(b, BST, [pxy("C46", "1"), (23.137, 37.9), pxy("U10", "6")], 0.3)
    # VIN: pin 3 to C45 to C44; VBUS up from two vias under C44.
    H.track(b, "VBUS", [pxy("U10", "3"), pxy("C45", "1"), (20.125, 43.8), pxy("C44", "1")], 0.6)
    H.track(b, "VBUS", [(21.5, 47.1), (20.5, 47.1), (20.125, 46.3)], 0.8)
    for vx in (20.5, 21.5):
        H.via(b, "VBUS", vx, 47.1)
    # VBUS from D3's anode: two vias west of it, B.Cu down x 21.5; R61's top by its own via.
    H.track(b, "VBUS", [pxy("D3", "2"), (21.5, 22.3)], 1.0)
    for vy in (21.8, 22.8):
        H.via(b, "VBUS", 21.5, vy)
    H.track(b, "VBUS", [(21.5, 21.8), (21.5, 47.1), (20.5, 47.1)], 0.8, layer=B)
    H.track(b, "VBUS", [(26.0, 36.4), pxy("R61", "1")], 0.3)
    H.via(b, "VBUS", 26.0, 36.4)
    H.track(b, "VBUS", [(26.0, 36.4), (21.5, 36.4)], 0.4, layer=B)
    # EN and FB: the dividers at their pins.
    H.track(b, EN, [pxy("U10", "5"), (26.0, 40.0)], 0.3)
    H.track(b, EN, [pxy("R61", "2"), pxy("R62", "1")], 0.3)
    H.track(b, FB, [pxy("U10", "4"), (23.9, 40.95), (24.5, 41.55), (24.5, 44.075), pxy("R60", "1")], 0.25)
    # Output: L2 to C47, C48 and D18's anode; the FB sense from D18's anode; D18 into the trunk.
    H.track(b, V12, [pxy("L2", "2"), (14.9, 42.0), (14.9, 43.4), pxy("C47", "1")], 0.8)
    H.track(b, V12, [pxy("C47", "1"), pxy("C48", "1"), (18.7, 43.65), (18.7, 47.9), pxy("D18", "2")], 0.8)
    H.track(b, V12, [pxy("R59", "1"), (26.0, 48.6), (19.6, 48.6)], 0.25)
    H.track(b, "+VDC", [pxy("D18", "1"), (13.42, 48.6)], 0.8)
    # Ground: vias by U10's GND pin and each cap and divider's ground pad (the pour joins the rest).
    H.track(b, "GND", [pxy("U10", "1"), (19.75, 38.5)], 0.4)
    for vx, vy in ((19.75, 38.5), (23.6, 42.6), (24.0, 46.0), (15.0, 46.6), (17.2, 46.6), (27.0, 42.6), (27.8, 46.7)):
        H.via(b, "GND", vx, vy)
    H.track(b, "GND", [pxy("C45", "2"), (23.6, 42.6)], 0.4)
    H.track(b, "GND", [pxy("R62", "2"), (27.0, 42.6)], 0.3)
    H.track(b, "GND", [pxy("R60", "2"), (27.8, 46.7)], 0.3)
    for ref, (vx, vy) in (("C44", (24.0, 46.0)), ("C47", (15.0, 46.6)), ("C48", (17.2, 46.6))):
        H.track(b, "GND", [pxy(ref, "2"), (vx, vy)], 0.4)

    # U9: CC1 and CC2 across under the USB pair on B.Cu, down into the top-row pads.
    H.via(b, CC1, 87.5, 9.3, 0.45, 0.2)
    H.track(b, CC1, [(87.5, 9.3), (88.05, 8.75), (93.1, 8.75)], 0.15, layer=B)
    H.via(b, CC1, 93.1, 8.75, 0.45, 0.2)
    H.track(b, CC1, [(93.1, 8.75), pxy("U9", "4")], 0.15)
    # (east of the pad line: VBUS's B.Cu link down x 83.55 is 0.8 mm wide)
    H.track(b, CC2, [(84.25, 9.3), (84.55, 9.75)], 0.15)
    H.via(b, CC2, 84.55, 9.75, 0.45, 0.2)
    H.track(b, CC2, [(84.55, 9.75), (91.6, 9.75)], 0.15, layer=B)
    H.via(b, CC2, 91.6, 9.75, 0.45, 0.2)
    H.track(b, CC2, [(91.6, 9.75), (92.2, 9.525), pxy("U9", "5")], 0.15)
    # VIN through R54 and C43; VBUS to R54 from the via by C35, on B.Cu.
    H.track(b, PDV, [pxy("R54", "2"), (94.6, 8.775), pxy("U9", "1")], 0.2)
    H.track(b, PDV, [pxy("C43", "1"), (94.6, 7.7), (94.6, 8.775)], 0.2)
    H.track(b, "VBUS", [(89.77, 10.83), (91.55, 12.6), (95.6, 12.6), (96.6, 11.6)], 0.4, layer=B)
    H.via(b, "VBUS", 96.6, 11.6)
    H.track(b, "VBUS", [(96.6, 11.6), pxy("R54", "1")], 0.4)
    # Ground: two vias in the exposed pad, ISET tied to it, C43's ground pad.
    for vx in (93.0, 94.2):
        H.via(b, "GND", vx, 11.0, 0.45, 0.2)
    H.track(b, "GND", [pxy("U9", "9"), (94.1, 11.6)], 0.15)
    H.via(b, "GND", 97.5, 7.2)
    H.track(b, "GND", [pxy("C43", "2"), (97.5, 7.2)], 0.4)

    # U6's VBUS pin onto +3V3: the stub to the via between its pad rows, and that via.
    H.track(b, "+3V3", [pxy("U6", "5"), (87.6, 15.0)], 0.4)
    H.via(b, "+3V3", 87.6, 15.0, 0.45, 0.2)

    # D19: cathode down onto VBUS's west run, anode to ground.
    H.track(b, "VBUS", [pxy("D19", "1"), (75.6, 15.77)], 0.6)
    H.track(b, "GND", [pxy("D19", "2"), (79.6, 14.4)], 0.6)
    H.via(b, "GND", 79.6, 14.4)
    L.save(b)


if __name__ == "__main__":
    main()
    H.done()
