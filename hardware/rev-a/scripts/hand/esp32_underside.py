#!/usr/bin/env python3
"""
Hand pass, after leftovers.py: nothing under the ESP32 module.

Freerouting had put F.Cu tracks and vias on 14 nets under the module's body,
between its edge pins and its centre ground pad (the README's review list).
They sit against the module's solder-masked underside, an easy short if the
mask is scratched or the module sits proud on a blob of paste. This:

- adds a rule area on F.Cu over the module's underside, inside its pad rows
  and up to the antenna's own keep-out: no tracks, no vias, pours allowed
  (ground under the module is what you want), with a hole round the centre
  pad so its ground vias stay. B.Cu under the module is still free;
- clears those 13 signal nets off the module, its pins and the strip above
  them (the ESP32's pin 2 +3V3 stub and via go too: C17 and C18 already feed
  that pin from above);
- moves the reset button SW1 from that strip to beside the BOOT button SW2.
  It sat right over the top-edge pins and left them a strip 1.2 mm deep to
  get out through, which is why Freerouting went underneath: a first run
  with SW1 in place left six nets unrouted. SW1 is a bench button inside the
  box, so where it sits doesn't matter; C19 and R24, EN's RC, stay at the pin;
- lets complete.freeroute() route them again with everything else locked
  (first_pass). That left four open, so:
- north_by_hand untangles the top-edge pins (EN, IMON_B, LED_STATUS,
  OUTA_TX), replacing what the first run drew there, exactly;
- south_by_hand does RXD0 and NFC_GPO, which a second Freerouting run with
  their neighbours free to move couldn't place either;
- then the scraps, pours, DRC, and the pairs' pour check, as in leftovers.py.

    <KiCad python> hardware/rev-a/scripts/hand/esp32_underside.py
"""
import os
import sys

import hand_lib as H
from hand_lib import L, pcbnew

sys.path.insert(0, os.path.dirname(H.HERE))
import finish  # noqa: E402
from complete import freeroute  # noqa: E402
from leftovers import drop_dangling  # noqa: E402

UNDER = (115.6, 34.1, 134.0, 49.9)     # inside the pad rows, to the antenna keep-out at x 134
HOLE = (122.54, 38.25, 127.04, 42.75)  # the centre pad (pad 41), 0.3 mm round
AREA = "ESP32 underside"
NETS = ["/MCU/BOOT", "/MCU/EN", "/MCU/LED_STATUS", "/MCU/RXD0", "ETH_RST_N", "IMON_B", "IN_RX",
        "NFC_GPO", "OUTA_EN", "OUTA_FLT_N", "OUTA_TX", "OUTB_FLT_N", "OUTB_TX"]
CLEAR = (113.5, 24.9, 134.2, 52.0, "all")   # the module, its pins and the strip above them
SW1_AT = (102.55, 52.75, -90)                # beside SW2, turned the same way
SW1_PATCH = (99.0, 47.5, 106.5, 58.5, "F")   # IMON_A's diagonal crosses one of its pads
SW1_GND = [(125.05, 26.35), (118.75, 26.35)]  # its old ground pads' fanout


def keepout(b):
    poly = L.rect_poly(*UNDER)
    poly.BooleanSubtract(L.rect_poly(*HOLE))
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetLayer(pcbnew.F_Cu)
    z.SetZoneName(AREA)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(False)
    poly.thisown = 0                       # SetOutline keeps the pointer
    z.SetOutline(poly)
    b.Add(z)


# What the first Freerouting run (deterministic for the same board) did that
# the hand fixes below replace, exactly as it drew it.
REPLACE = [
    # IMON_B jogged east over pin 3 to a via at (130.42, 29.84): EN couldn't get out.
    ("IMON_B", 128.70, 33.25, 128.70, 32.25), ("IMON_B", 128.70, 32.25, 129.39, 32.25),
    ("IMON_B", 129.39, 32.25, 130.35, 31.29), ("IMON_B", 130.35, 31.29, 130.35, 29.92),
    ("IMON_B", 130.35, 29.92, 130.42, 29.84), ("IMON_B", 130.42, 29.84),
    ("IMON_B", 130.42, 29.84, 130.42, 58.37),
    # LED_STATUS wrapped round EN's via and came down where IMON_B has to.
    ("/MCU/LED_STATUS", 123.39, 31.93, 124.24, 31.08), ("/MCU/LED_STATUS", 124.24, 31.08, 128.33, 31.08),
    ("/MCU/LED_STATUS", 128.33, 31.08, 128.61, 31.37), ("/MCU/LED_STATUS", 128.61, 31.37, 128.61, 42.34),
    ("/MCU/LED_STATUS", 128.61, 42.34, 118.81, 52.15),
    # EN's via beside C19 and its B.Cu run to J2 pin 6.
    ("/MCU/EN", 127.40, 30.93, 128.05, 31.58), ("/MCU/EN", 128.05, 31.58, 128.13, 31.58),
    ("/MCU/EN", 128.13, 31.58), ("/MCU/EN", 128.13, 31.58, 114.85, 44.86),
    ("/MCU/EN", 114.85, 44.86, 114.85, 54.05),
]
# The bottom-edge nets whose short escapes walled in RXD0 and NFC_GPO.
SOUTH_REPLACE = [
    ("/MCU/LED_NET", 121.08, 50.75, 121.08, 52.64), ("/MCU/LED_NET", 121.08, 52.64, 121.46, 53.02),
    ("/MCU/LED_NET", 121.46, 53.02), ("/MCU/LED_NET", 121.46, 53.02, 121.37, 53.11),
    ("/MCU/BOOT", 116.00, 50.75, 116.00, 52.66), ("/MCU/BOOT", 116.00, 52.66, 117.39, 54.05),
    ("/MCU/RXD0", 119.93, 53.43, 119.93, 54.05),
]


def replace(segments):
    """Strip exactly these, or stop: they are what the first Freerouting run
    drew when this was written, and a run that drew something else needs
    looking at, not patching blind."""
    n = H.strip(segments=segments)
    if n != len(segments):
        sys.exit(f"found {n} of the {len(segments)} tracks/vias to replace: the first run differs")
    print(f"replaced {n} tracks/vias")


def tidy(tag):
    """Pours, DRC, the dangling scraps (leftovers.drop_dangling) until none."""
    b = L.load()
    finish.pours(b)
    L.save(b)
    rep = finish.drc()
    for _ in range(5):
        gone = drop_dangling(rep)
        if not gone:
            break
        print(f"{tag}: removed {gone} dangling tracks/vias; DRC again:")
        rep = finish.drc()
    return rep


def first_pass():
    n = H.strip(points=[(131.24, 34.45)] + SW1_GND,      # pin 2's +3V3 stub and via
                boxes=[CLEAR], box_only=NETS)
    n += H.strip(boxes=[SW1_PATCH], box_only=["IMON_A"])
    print(f"cleared {n} tracks/vias")
    b = L.load()
    sw1 = H.place(b, "SW1", SW1_AT[0], SW1_AT[1], rot=SW1_AT[2])
    sw1.Reference().SetPosition(L.at(SW1_AT[0], SW1_AT[1] - 5.3))   # above it, clear of SW2
    sw1.Reference().SetTextAngleDegrees(0)
    keepout(b)
    L.save(b)
    freeroute("hand-underside", "freerouting-underside.log")
    tidy("first run")


def north_by_hand():
    """The top-edge pins the first run left in a knot. West to east under the
    module the B.Cu goes EN's diagonal, LED_STATUS, IMON_B, so they can't
    cross: EN's via moves west of C19, LED_STATUS wraps round it tighter,
    IMON_B drops through a via right over pin 4, and pin 3 runs straight up
    to R24. OUTA_TX takes a via over pin 10 and runs beside OUTB_TX, west of
    it, between it and ETH_RST_N's B.Cu hop."""
    replace(REPLACE)
    b = L.load()
    fp = H.footprints(b)
    u4 = fp["U4"]
    W, B = 0.2, pcbnew.B_Cu
    H.track(b, "/MCU/EN", [H.pad_xy(fp["C19"], "1"), (127.65, 31.65)], W)
    H.via(b, "/MCU/EN", 127.65, 31.65, 0.45, 0.2)
    H.track(b, "/MCU/EN", [(127.65, 31.65), (114.85, 44.45), H.pad_xy(fp["J2"], "6")], W, layer=B)
    H.track(b, "/MCU/EN", [H.pad_xy(u4, "3"), (129.97, 29.15)], W)        # into R24's EN pad
    H.track(b, "/MCU/LED_STATUS", [(123.39, 31.93), (124.57, 30.75), (127.95, 30.75), (128.15, 30.95),
                                   (128.15, 42.81), (118.81, 52.15)], W, layer=B)
    H.track(b, "IMON_B", [H.pad_xy(u4, "4"), (128.75, 32.2)], W)
    H.via(b, "IMON_B", 128.75, 32.2)
    H.track(b, "IMON_B", [(128.75, 32.2), (130.42, 33.87), (130.42, 58.37)], W, layer=B)
    H.track(b, "OUTA_TX", [H.pad_xy(u4, "10"), (121.08, 32.15)], W)
    H.via(b, "OUTA_TX", 121.08, 32.15)
    H.track(b, "OUTA_TX", [(121.08, 32.15), (113.1, 40.13), (113.1, 57.95), (107.40, 63.65)], W, layer=B)
    H.via(b, "OUTA_TX", 107.40, 63.65)
    H.track(b, "OUTA_TX", [(107.40, 63.65), (106.14, 64.91), H.pad_xy(fp["U8"], "11")], W)
    L.save(b)


def south_by_hand():
    """RXD0 and NFC_GPO, which the first run couldn't get out of the comb of
    short escapes between the module's bottom edge and the UART header J2.
    LED_NET and BOOT take their vias right under their pins, which leaves a
    lane along y 52.85 between the pins and J2: NFC_GPO runs west along it,
    hops under BOOT's link between SW2's pads, goes up past SW2 to its old
    F.Cu at y 46 and its old B.Cu column up to the NFC chip. SPARE_IO42 runs
    straight down to TP2, which frees the spot under pin 36: RXD0 drops
    through a via between J2's pins 1 and 2 and runs south of J2 to pin 4,
    crossing LED_NET's B.Cu on F.Cu."""
    replace(SOUTH_REPLACE)
    print(f"cleared SPARE_IO42: {H.strip(nets=['/MCU/SPARE_IO42'])} tracks/vias")
    b = L.load()
    fp = H.footprints(b)
    u4 = fp["U4"]
    W, F, B = 0.2, 0.15, pcbnew.B_Cu
    H.track(b, "/MCU/LED_NET", [H.pad_xy(u4, "31"), (121.08, 52.25)], W)
    H.via(b, "/MCU/LED_NET", 121.08, 52.25)
    H.track(b, "/MCU/LED_NET", [(121.08, 52.25), (121.37, 52.54), (121.37, 53.11)], W, layer=B)
    H.track(b, "/MCU/BOOT", [H.pad_xy(u4, "27"), (116.0, 52.25)], W)
    H.via(b, "/MCU/BOOT", 116.0, 52.25)
    H.track(b, "/MCU/BOOT", [(116.0, 52.25), (117.39, 53.64), H.pad_xy(fp["J2"], "5")], W, layer=B)
    H.track(b, "/MCU/SPARE_IO42", [H.pad_xy(u4, "35"), (126.16, 56.3), (127.0, 57.14),
                                   H.pad_xy(fp["TP2"], "1")], W)
    H.track(b, "/MCU/RXD0", [H.pad_xy(u4, "36"), (127.43, 52.07), (126.95, 52.55)], W)
    H.via(b, "/MCU/RXD0", 126.95, 52.55)
    H.track(b, "/MCU/RXD0", [(126.95, 52.55), (126.28, 53.22), (126.28, 55.7), (125.78, 56.2),
                             (122.4, 56.2)], W, layer=B)
    H.via(b, "/MCU/RXD0", 122.4, 56.2)
    H.track(b, "/MCU/RXD0", [(122.4, 56.2), (120.5, 56.2)], W)
    H.via(b, "/MCU/RXD0", 120.5, 56.2)
    H.track(b, "/MCU/RXD0", [(120.5, 56.2), (119.93, 55.63), H.pad_xy(fp["J2"], "4")], W, layer=B)
    H.track(b, "NFC_GPO", [H.pad_xy(u4, "32"), (122.35, 52.3), (121.8, 52.85), (111.5, 52.85)], F)
    H.via(b, "NFC_GPO", 111.5, 52.85, 0.45, 0.2)
    H.track(b, "NFC_GPO", [(111.5, 52.85), (109.8, 52.85)], F, layer=B)
    H.via(b, "NFC_GPO", 109.8, 52.85, 0.45, 0.2)
    H.track(b, "NFC_GPO", [(109.8, 52.85), (106.45, 52.85), (105.6, 52.0), (105.6, 46.86),
                           (104.75, 46.01), (98.53, 46.01)], F)
    H.via(b, "NFC_GPO", 98.53, 46.01, 0.45, 0.2)
    H.track(b, "NFC_GPO", [(98.53, 46.01), (98.21, 45.69), (98.21, 18.05)], F, layer=B)
    L.save(b)


def main(stages=("first", "north", "south")):
    if "first" in stages:
        first_pass()
    if "north" in stages:
        north_by_hand()
    if "south" in stages:
        south_by_hand()
    tidy("last")
    gap = H.pour_gap_isolated()
    print(f"closest pour to a pair track: {gap:.3f} mm")
    if gap is None or gap < 0.49:
        sys.exit("the pairs' pour rule didn't take: check countdown-driver.kicad_dru parses")


if __name__ == "__main__":
    main()
    H.done()
