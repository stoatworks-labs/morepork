#!/usr/bin/env python3
"""
Hand pass, the connections Freerouting left open at 891af62 (the sixth, a
USB D- contact, went with usb.py's rework):

- NFC antenna, U7 to C36 (the DNP tuning cap) and the coil's pads AE1.1/2.
  However they run, ANT0 stays on the right of ANT1 (U7 has ANT0 above ANT1
  on its west side), but the coil's pads, reached from the south, want it on
  the left: one crossing is unavoidable. Both lines run on F.Cu along the
  coil keep-out's south edge to C36 (turned so ANT0 is its west pad); from
  C36, ANT0 takes B.Cu under ANT1 to a via in the notch over AE1's pads.
  The B.Cu jumper is east of x 103, so the I2C lines still have B.Cu free to
  cross the antenna and USB lines further west.
- U7's ground pin had its via where ANT1 now leaves pin 3: it moves.
- C12's ground pad was boxed in by OUTA_FLT_N, DVDT_A and IMON_A_RAW: it gets
  a small via, and IMON_A_RAW's two tracks across that spot go back to
  complete.py's Freerouting run.
- W5500 pin 28 (VDD): its neighbour pin 29 has the outward room, so pin 28
  takes a via under the package (the W5500 has no centre pad).
- +VDC: C11 and U2's input pins were walled off from the +VDC track above
  them by OV_A (which has to go round the UV_A track to reach R6): a jumper
  on B.Cu through two power-class vias.

    <KiCad python> hardware/rev-a/scripts/hand/opens.py

Run after usb.py.
"""
import hand_lib as H
from hand_lib import L, pcbnew

U = "/USB and NFC/"
FINE = 0.15


def main():
    n = H.strip(nets=[U + "ANT0", U + "ANT1"], points=[(94.5, 18.75)],     # U7.4's ground via
                boxes=[(25.3, 56.1, 26.9, 58.8, "F")], box_only=["/Output power/IMON_A_RAW"])
    b = L.load()
    H.place(b, "C36", 105.15, 25.75, rot=0)          # ANT0 west, ANT1 east
    fp = H.footprints(b)
    u7, c36, ae1 = fp["U7"], fp["C36"], fp["AE1"]

    # U7's ground pin: its via moves south-west, clear of ANT1 leaving pin 3.
    H.track(b, "GND", [H.pad_xy(u7, "4"), (93.75, 19.3)], 0.2)
    H.via(b, "GND", 93.75, 19.3)
    # Both lines west out of U7, south, then east; ANT1 is the inner one.
    H.track(b, U + "ANT1", [H.pad_xy(u7, "3"), (93.0, 18.25), (93.0, 25.05), (116.77, 25.05),
                            H.pad_xy(ae1, "2")], FINE)
    H.track(b, U + "ANT1", [(105.93, 25.05), H.pad_xy(c36, "2")], FINE)
    H.track(b, U + "ANT0", [H.pad_xy(u7, "2"), (92.6, 17.75), (92.6, 25.75),
                            H.pad_xy(c36, "1")], FINE)
    # ANT0 under ANT1 from beside C36 into the notch.
    H.via(b, U + "ANT0", 103.4, 25.75, 0.45, 0.2)
    H.track(b, U + "ANT0", [(103.4, 25.75), (113.73, 25.75), (114.23, 25.25), (114.23, 24.3)],
            FINE, layer=pcbnew.B_Cu)
    H.via(b, U + "ANT0", 114.23, 24.3, 0.45, 0.2)
    H.track(b, U + "ANT0", [(114.23, 24.3), H.pad_xy(ae1, "1")], FINE)

    # C12's ground.
    H.track(b, "GND", [H.pad_xy(fp["C12"], "2"), (25.8, 57.35)], 0.2)
    H.via(b, "GND", 25.8, 57.35, 0.45, 0.2)
    # W5500 pin 28: inward, clear of pin 29's via.
    H.track(b, "+3V3", [H.pad_xy(fp["U5"], "28"), (63.42, 39.25), (62.75, 39.7)], 0.2)
    H.via(b, "+3V3", 62.75, 39.7)
    # +VDC: C11 down through a via, along B.Cu, up into the +VDC track.
    H.track(b, "+VDC", [H.pad_xy(fp["C11"], "1"), (15.75, 53.5)], 0.6)
    H.via(b, "+VDC", 15.75, 53.5, 0.8, 0.4)
    H.track(b, "+VDC", [(15.75, 53.5), (13.6, 51.35), (13.6, 50.42)], 0.6, layer=pcbnew.B_Cu)
    H.via(b, "+VDC", 13.6, 50.42, 0.8, 0.4)

    L.save(b)
    print(f"stripped {n} tracks/vias")


if __name__ == "__main__":
    main()
    H.done()
