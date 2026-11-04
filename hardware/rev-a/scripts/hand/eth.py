#!/usr/bin/env python3
"""
Hand pass, Ethernet: the W5500's two pairs as 100 ohm edge-coupled pairs on
F.Cu over the In1 ground plane, with the passives re-placed in line with them.

    <KiCad python> hardware/rev-a/scripts/hand/eth.py

Run once, on the board as build_board.sh left it (891af62); the README's
"Hand pass" section says what comes after.

The geometry, south (W5500) to north (RJ45):
- Each pair leaves its pins westward and turns north, so the pin nearer the
  top of the chip (TXN, RXN) ends up on the east side of its pair. That is
  also the side the RJ45 wants it on: TXN goes to pad 2 and RXN to pad 6 from
  below, while TXP and RXP go up the gaps beside them (pads 4-2 and 8-6) and
  along the channel between the RJ45's two pin rows to pads 1 and 3.
- RX is the outer pair: it runs further west, jogs back east past the TX
  pair's diagonal and meets its parts in two rows: R37/R38 (33 ohm, series)
  with the 49.9 ohm terminations R39/R40 beside them, then C33/C34 (6n8,
  series). TX meets R32/R33 (33 ohm) with the 49.9 ohm pull-ups R34/R35
  beside them, in the same row as C33/C34.
- The pairs are coupled (0.211 mm track, 0.185 mm gap) wherever they run
  together; they part only to land on a pair of 0603 pads (1.6 mm pitch) and
  at the RJ45, whose pins are where they are.
- Pins 3 (AGND) and 4 (AVDD) come out between the two pairs: pin 4 gets its
  100 nF (C22) right there, pin 3 reaches ground through C22's via, and the
  3V3A feed from the ferrite FB1 comes in between the pairs.
Everything else on the Ethernet sheet (centre taps, LEDs, the rest of 3V3A)
is left for complete.py's Freerouting run, with all of this locked.
"""
import hand_lib as H
from hand_lib import L, pcbnew

E = "/Ethernet/"
W, G = 0.211, 0.198              # track width; half the centre-to-centre pitch (0.211 + 0.185)
RAIL, SIG = 0.2, 0.2

PAIR_NETS = [E + n for n in ("TXP_W", "TXN_W", "TXP_J", "TXN_J", "RXP_PHY", "RXN_PHY",
                             "RXP_W", "RXN_W", "RXP_J", "RXN_J")]
STRIP_NETS = PAIR_NETS + [E + n for n in ("TX_CT", "RX_CT", "3V3A", "ACT_K", "LINK_K",
                                          "ETH_ACTLED", "ETH_LINKLED")]
# Old pads of the parts that move and had ground or 3V3 fanout, and U5 pin 3,
# whose fanout went where the pairs now run.
OLD_PLANE_PADS = [(53.45, 38.45), (53.8, 33.12), (54.0, 24.83), (50.0, 24.62),
                  (55.85, 31.46), (55.84, 36.25)]

ROW_C = 23.45                    # C33/C34 and the TX resistors: just clear of J3's courtyard
ROW_R = 26.55                    # R37-R40: one 0603 courtyard further south
PAD = 0.825                      # 0603 pad centre from the part's centre
PARTS = [
    # ref, x, y, net on the north pad
    ("C34", 52.65, ROW_C, E + "RXP_J"), ("C33", 54.25, ROW_C, E + "RXN_J"),
    ("R35", 56.15, ROW_C, E + "TXP_J"), ("R33", 57.75, ROW_C, E + "TXP_J"),
    ("R32", 59.35, ROW_C, E + "TXN_J"), ("R34", 60.95, ROW_C, E + "TXN_J"),
    ("R40", 51.05, ROW_R, E + "RXP_W"), ("R38", 52.65, ROW_R, E + "RXP_W"),
    ("R37", 54.25, ROW_R, E + "RXN_W"), ("R39", 55.85, ROW_R, E + "RXN_W"),
    ("C22", 52.85, 35.30, "GND"),          # pin 4's 100 nF, between the pairs
    ("C21", 48.90, 33.20, E + "3V3A"),     # the 10 uF, west of RX
    ("R42", 64.85, 24.35, E + "ACT_K"),    # beside R41, out of the pairs' way
]
TURNED = [
    # ref, x, y, orientation
    ("FB1", 56.00, 29.60, 180),            # 3V3A pad west, +3V3 east
    ("C32", 48.50, 27.375, 180),           # RX_CT pad east, toward R40
    ("C31", 48.50, 25.15, 180),            # TX_CT pad east
    ("R36", 48.45, 23.25, 0),              # TX_CT pad east, above C31's
]

# Pair centrelines, chip to connector. offset(+G) is the pin nearer the top
# of the chip (TXN, RXN), offset(-G) the other.
TX = [(55.0, 35.5), (54.75, 35.5), (54.45, 35.2), (54.45, 33.6), (58.55, 29.5), (58.55, 25.4)]
RX = [(55.0, 37.5), (51.5, 37.5), (51.2, 37.2), (51.2, 31.5), (53.45, 29.25), (53.45, 28.6)]


def splay(end, x_pad, y_pad):
    """From a pair track's end, 45 degrees out to a pad column, then north into it."""
    x, y = end
    return [(x_pad, y - abs(x_pad - x)), (x_pad, y_pad)]


def main():
    n = H.strip(nets=STRIP_NETS, points=OLD_PLANE_PADS)
    b = L.load()
    H.set_netclass(b, "Eth100", W, 0.15, 0.6, 0.3, PAIR_NETS, dp_w=W, dp_gap=0.185)
    for ref, x, y, north in PARTS:
        H.place(b, ref, x, y, net_north=north)
    for ref, x, y, rot in TURNED:
        H.place(b, ref, x, y, rot=rot)
    fp = H.footprints(b)
    u5 = fp["U5"]
    south = ROW_R + PAD                   # R37/R38 chip-side pads
    north_r, south_c, north_c = ROW_R - PAD, ROW_C + PAD, ROW_C - PAD

    # TX: chip to R32/R33.
    txn, txp = H.offset(TX, +G), H.offset(TX, -G)
    H.track(b, E + "TXN_W", [H.pad_xy(u5, "1")] + txn + splay(txn[-1], 59.35, ROW_C + PAD), W)
    H.track(b, E + "TXP_W", [H.pad_xy(u5, "2")] + txp + splay(txp[-1], 57.75, ROW_C + PAD), W)
    # TX: R32/R33 to the RJ45, the pull-ups R34/R35 alongside.
    H.track(b, E + "TXP_J", [(57.75, north_c), (57.75, 22.2), (57.91, 22.04), (57.91, 18.9),
                             H.pad_xy(fp["J3"], "1")], W)
    H.track(b, E + "TXP_J", [(56.15, north_c), (57.75, north_c)], W)
    H.track(b, E + "TXN_J", [(59.35, north_c), (59.35, 21.0), (59.18, 20.83),
                             H.pad_xy(fp["J3"], "2")], W)
    H.track(b, E + "TXN_J", [(60.95, north_c), (59.35, north_c)], W)

    # RX: chip to R37/R38.
    rxn, rxp = H.offset(RX, +G), H.offset(RX, -G)
    H.track(b, E + "RXN_PHY", [H.pad_xy(u5, "5")] + rxn + splay(rxn[-1], 54.25, south), W)
    H.track(b, E + "RXP_PHY", [H.pad_xy(u5, "6")] + rxp + splay(rxp[-1], 52.65, south), W)
    # RX: the W node (R37/R38 to C33/C34, the terminations R39/R40 beside).
    H.track(b, E + "RXP_W", [(52.65, north_r), (52.65, south_c)], W)
    H.track(b, E + "RXP_W", [(51.05, north_r), (52.65, north_r)], W)
    H.track(b, E + "RXN_W", [(54.25, north_r), (54.25, south_c)], W)
    H.track(b, E + "RXN_W", [(55.85, north_r), (54.25, north_r)], W)
    # RX: C33/C34 to the RJ45. RXP runs up the 8-6 gap and along the channel.
    H.track(b, E + "RXP_J", [(52.65, north_c), (52.65, 22.2), (52.83, 22.02), (52.83, 18.53),
                             (57.27, 18.53), H.pad_xy(fp["J3"], "3")], W)
    H.track(b, E + "RXN_J", [(54.25, north_c), (54.25, 21.2), (54.10, 21.05),
                             H.pad_xy(fp["J3"], "6")], W)

    # Pins 3 and 4, between the pairs; the 3V3A feed from FB1.
    H.track(b, E + "3V3A", [H.pad_xy(u5, "4"), (53.35, 36.75), (52.85, 36.25)], RAIL)
    H.track(b, E + "3V3A", [H.pad_xy(fp["C22"], "1"), (52.3, 36.075), (52.0, 35.775), (52.0, 33.0),
                            (55.21, 29.79)], RAIL)
    H.via(b, E + "3V3A", 53.6, 31.4)           # to B.Cu, for the rest of 3V3A
    H.track(b, "GND", [H.pad_xy(u5, "3"), (53.85, 36.25), (53.85, 34.525),
                       H.pad_xy(fp["C22"], "2")], SIG)
    H.track(b, "GND", [H.pad_xy(fp["C22"], "2"), (52.85, 33.45)], SIG)
    H.via(b, "GND", 52.85, 33.45)
    H.track(b, "+3V3", [H.pad_xy(fp["FB1"], "1"), (56.79, 28.6)], RAIL)
    H.via(b, "+3V3", 56.79, 28.6)

    # The moved caps' ground, and the centre-tap parts' local links.
    for ref, vx, vy in (("C21", 48.9, 35.4), ("C32", 46.7, 27.375), ("C31", 46.7, 25.15)):
        H.track(b, "GND", [H.pad_xy(fp[ref], "2"), (vx, vy)], SIG)
        H.via(b, "GND", vx, vy)
    H.track(b, E + "RX_CT", [H.pad_xy(fp["C32"], "1"), H.pad_xy(fp["R40"], "2")], SIG)
    H.track(b, E + "TX_CT", [H.pad_xy(fp["R36"], "2"), H.pad_xy(fp["C31"], "1")], SIG)

    L.save(b)
    lengths = {}
    for name, pts in (("TXN", txn), ("TXP", txp), ("RXN", rxn), ("RXP", rxp)):
        lengths[name] = H.length(pts)
    print(f"stripped {n} tracks/vias; coupled runs: "
          + ", ".join(f"{k} {v:.2f} mm" for k, v in lengths.items()))


if __name__ == "__main__":
    main()
    H.done()
