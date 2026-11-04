#!/usr/bin/env python3
"""
Hand pass, USB: D+/D- from the USB-C socket J4 through the ESD array U6 to
the ESP32 module's pins 13/14, as a 90 ohm edge-coupled pair on F.Cu over the
In1 ground plane (0.24 mm track, 0.15 mm gap; impedance.py).

    <KiCad python> hardware/rev-a/scripts/hand/usb.py

Run after eth.py. The ESP32-S3's USB is Full Speed (12 Mbit/s), so none of
this is critical; it is done properly because it costs nothing.

- J4 has two contacts for each line, interleaved (B6 D+, A7 D-, A6 D+,
  B7 D-). The B row is the pair that leaves in the right order (D+ west);
  A6 joins B6 on F.Cu just below the pads and A7 joins B7 through a via pair
  and a jumper on B.Cu.
- U6 is turned 180 degrees from where build_board.sh put it, so the pair
  flows straight through it with D- on the north row of pins and D+ on the
  south. That's the order that lets the pair turn east and then south into
  the module (D+ on pin 14, west of D- on pin 13) without crossing. Its VBUS
  pin, boxed in between the two lines, gets a via under the package; its
  ground pin gets one between the lines as they leave.
- From U6 the pair runs south past the NFC chip, then east along the south
  edge of the NFC coil's keep-out, then south into the module.
Whatever else had tracks along that corridor is cleared off it here and
re-routed by complete.py.
"""
import hand_lib as H
from hand_lib import L

UW, UD = 0.24, 0.195             # track width; half the centre-to-centre pitch (0.24 + 0.15)
FINE, VB = 0.15, 0.4             # the Fine and USB power class widths
DP, DN, U = "USB_DP", "USB_DN", "/USB and NFC/"

CORRIDOR = [
    (80.5, 7.6, 92.5, 17.2, "all"),    # J4 to U6: everything, both layers
    (90.6, 14.2, 93.2, 27.8, "F"),     # south past the NFC chip
    (90.6, 26.0, 117.0, 27.8, "F"),    # east under the coil's keep-out
    (115.3, 26.0, 118.0, 32.4, "F"),   # south into the module
]
OLD_PLANE_PADS = [(83.18, 9.25), (86.57, 9.15), (84.86, 14.0)]    # R45.2, C35.2, U6.2

# Chip to module: offset(+UD) is D+ (south while heading east), offset(-UD) D-.
RUN = [(91.155, 15.0), (91.5, 15.0), (91.8, 15.3), (91.8, 26.6), (92.1, 26.9),
       (116.0, 26.9), (116.3, 27.2), (116.3, 31.2)]


def main():
    n = H.strip(nets=[DP, DN, U + "CC1", U + "CC2"], points=OLD_PLANE_PADS,
                boxes=CORRIDOR, box_keep=["GND", "+3V3", DP, DN])
    b = L.load()
    H.set_netclass(b, "USB90", UW, 0.10, 0.45, 0.2, [DP, DN], dp_w=UW, dp_gap=0.15)
    H.place(b, "U6", 87.6, 15.0, rot=180)
    H.place(b, "C35", 89.4, 9.25, rot=0)               # VBUS pad west, by J4's VBUS pins
    H.place(b, "R45", 88.2, 11.6, net_north=U + "CC1")
    fp = H.footprints(b)
    j4, u6, u4 = fp["J4"], fp["U6"], fp["U4"]

    # J4: B6/B7 are the pair; A6 joins B6 below the pads, A7 joins B7 on B.Cu.
    H.track(b, DP, [H.pad_xy(j4, "A6"), (86.25, 8.7), (85.25, 8.7)], UW)
    H.track(b, DN, [H.pad_xy(j4, "A7"), (85.75, 8.05)], UW)
    H.via(b, DN, 85.75, 8.05, 0.45, 0.2)
    H.via(b, DN, 86.75, 8.05, 0.45, 0.2)
    H.track(b, DN, [(85.75, 8.05), (86.75, 8.05)], UW, layer=H.pcbnew.B_Cu)

    # J4 to U6's west pins: D+ wraps round the outside to pin 6.
    H.track(b, DP, [H.pad_xy(j4, "B6"), (85.25, 9.3), (85.4, 9.45), (85.4, 15.95),
                    H.pad_xy(u6, "6")], UW)
    H.track(b, DN, [H.pad_xy(j4, "B7"), (86.75, 9.6), (85.79, 10.56), (85.79, 12.9),
                    (86.46, 13.57), H.pad_xy(u6, "4")], UW)
    # Through U6, under the package.
    H.track(b, DN, [H.pad_xy(u6, "4"), H.pad_xy(u6, "3")], UW)
    H.track(b, DP, [H.pad_xy(u6, "6"), H.pad_xy(u6, "1")], UW)

    # U6 to the module.
    dp, dn = H.offset(RUN, +UD), H.offset(RUN, -UD)
    x3, y3 = H.pad_xy(u6, "3")
    x1, y1 = H.pad_xy(u6, "1")
    H.track(b, DN, [(x3, y3), (90.4, y3), dn[0]] + dn[1:] + [(117.27, dn[-1][1] + 0.775),
                                                          H.pad_xy(u4, "13")], UW)
    H.track(b, DP, [(x1, y1), (90.4, y1), dp[0]] + dp[1:] + [(116.0, dp[-1][1] + 0.105),
                                                          H.pad_xy(u4, "14")], UW)

    # U6's VBUS (boxed in: a via under the package) and ground pins.
    H.track(b, "VBUS", [H.pad_xy(u6, "5"), (87.6, 15.0)], VB)
    H.via(b, "VBUS", 87.6, 15.0, 0.45, 0.2)      # the small via: 0.2 mm from the ground pin
    H.track(b, "GND", [H.pad_xy(u6, "2"), (90.0, 15.0)], 0.2)
    H.via(b, "GND", 90.0, 15.0)
    # J4's VBUS: the west pins through a via, the east pins to C35.
    H.track(b, "VBUS", [H.pad_xy(j4, "A9"), (83.55, 8.4)], VB)
    H.via(b, "VBUS", 83.55, 8.4)
    H.track(b, "VBUS", [H.pad_xy(j4, "A4"), (88.45, 8.6), H.pad_xy(fp["C35"], "1")], VB)
    H.track(b, "GND", [H.pad_xy(fp["C35"], "2"), (91.2, 9.25)], 0.2)
    H.via(b, "GND", 91.2, 9.25)
    # CC pull-downs: CC1 east of the pair, CC2 west.
    H.track(b, U + "CC1", [H.pad_xy(j4, "A5"), (87.25, 7.9), (87.5, 8.15), (87.5, 10.45),
                           (87.825, 10.775), H.pad_xy(fp["R45"], "1")], FINE)
    H.track(b, "GND", [H.pad_xy(fp["R45"], "2"), (89.4, 12.425)], 0.2)
    H.via(b, "GND", 89.4, 12.425)
    H.track(b, U + "CC2", [H.pad_xy(j4, "B5"), (84.25, 9.3), H.pad_xy(fp["R46"], "1")], FINE)

    L.save(b)
    print(f"stripped {n} tracks/vias; coupled run D+ {H.length(dp):.2f} mm, D- {H.length(dn):.2f} mm")


if __name__ == "__main__":
    main()
    H.done()
