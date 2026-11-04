#!/usr/bin/env python3
"""
Hand pass, after complete.py: the three connections its Freerouting run
couldn't make, then the scraps it left.

- OUTA_EN and OUTB_EN ran from the ESP32's pins 5/6 west along straight
  F.Cu lines that usb.py's corridor cut where the USB pair comes down into
  the module. Each now crosses under the pair on B.Cu, between SW1 and the
  coil's keep-out, and rejoins its old line (OUTA_EN steps round an Ethernet
  LED via that Freerouting put on it).
- IMON_A_RAW, U2 pin 10 to R8/R9: C12's new ground via sits on its old path
  and OUTA_FLT_N's B.Cu track walls off the other side, so it drops to B.Cu
  under C9 and comes up east of it.
- The 3V3A via eth.py left for a B.Cu feed Freerouting didn't use, and every
  track end and via DRC calls dangling (corridor offcuts), until none is left.
- Last, a check that the pairs' pour rule took: the pours are measured
  against the pair tracks (complete.write_rules says why DRC can't tell).

    <KiCad python> hardware/rev-a/scripts/hand/leftovers.py
"""
import json
import os
import re
import subprocess
import sys

import hand_lib as H
from hand_lib import L, pcbnew

sys.path.insert(0, os.path.dirname(H.HERE))
import finish  # noqa: E402

FINE, SIG = 0.15, 0.2
IMON = "/Output power/IMON_A_RAW"

_DANGLING = r"""
import json, sys, os, pcbnew
import layout_lib as L
items = json.loads(sys.argv[1])
b = L.load()
def at(p, x, y):
    return abs(pcbnew.ToMM(p.x) - x) < 0.01 and abs(pcbnew.ToMM(p.y) - y) < 0.01
gone = []
for t in b.GetTracks():
    if t.IsLocked():
        continue
    for x, y, length in items:
        if t.GetClass() == "PCB_VIA":
            if length is None and at(t.GetPosition(), x, y):
                gone.append(t); break
        elif (length is not None and abs(pcbnew.ToMM(t.GetLength()) - length) < 0.00006   # DRC prints 4 decimals
              and (at(t.GetStart(), x, y) or at(t.GetEnd(), x, y))):
            gone.append(t); break
for t in gone:
    b.Remove(t)
L.save(b)
print(len(gone)); sys.stdout.flush(); os._exit(0)
"""


def drop_dangling(rep):
    """Remove, in a separate Python, the unlocked tracks and vias DRC calls
    dangling (a track by its reported end and its length, so a good track
    sharing that end stays). Only Freerouting's are unlocked; what the hand
    pass drew stays."""
    items = []
    for v in rep.get("violations", []):
        if v["type"] not in ("track_dangling", "via_dangling"):
            continue
        for i in v["items"]:
            m = re.search(r"length ([0-9.]+) mm", i["description"])
            items.append((i["pos"]["x"], i["pos"]["y"], float(m.group(1)) if m else None))
    if not items:
        return 0
    r = subprocess.run([sys.executable, "-c", _DANGLING, json.dumps(items)],
                       cwd=os.path.dirname(H.HERE), capture_output=True, text=True)
    n = [l for l in r.stdout.splitlines() if l.strip().isdigit()]
    if r.returncode or not n:
        sys.exit(f"dangling cleanup failed:\n{r.stdout}\n{r.stderr}")
    return int(n[-1])


def main():
    n = H.strip(points=[(53.6, 31.4)],                       # the unused 3V3A via
                boxes=[(24.55, 58.75, 25.5, 59.0, "F")], box_only=[IMON])
    b = L.load()
    fp = H.footprints(b)

    # OUTA_EN: on along B.Cu from its piece under SW1, up west of the USB
    # pair, then F.Cu along its old line, round the LED via at (65.8, 28.37).
    H.track(b, "OUTA_EN", [(120.71, 28.37), (110.0, 28.37)], SIG, layer=pcbnew.B_Cu)
    H.via(b, "OUTA_EN", 110.0, 28.37)
    H.track(b, "OUTA_EN", [(110.0, 28.37), (66.6, 28.37), (66.0, 28.97), (65.24, 28.97),
                           (64.64, 28.37)], SIG)
    # OUTB_EN: down to B.Cu clear of SW1's pads, under the pair, then F.Cu
    # west, between OUTA_EN's via and ETH_RST_N, to its old piece by the TX pair.
    H.track(b, "OUTB_EN", [(124.94, 31.03), (121.2, 31.03)], SIG)
    H.via(b, "OUTB_EN", 121.2, 31.03)
    H.track(b, "OUTB_EN", [(121.2, 31.03), (120.77, 30.6), (111.5, 30.6)], SIG, layer=pcbnew.B_Cu)
    H.via(b, "OUTB_EN", 111.5, 30.6)
    H.track(b, "OUTB_EN", [(111.5, 30.6), (111.25, 30.85), (58.93, 30.85), (58.75, 31.03)], SIG)
    # IMON_A_RAW: under C9 on B.Cu, up east of it, into R9.
    H.track(b, IMON, [(24.40, 58.68), (24.40, 59.1), (24.75, 59.1)], FINE)    # clear of R7 and C9
    H.via(b, IMON, 24.75, 59.1, 0.45, 0.2)
    H.track(b, IMON, [(24.75, 59.1), (26.9, 59.6)], FINE, layer=pcbnew.B_Cu)
    H.via(b, IMON, 26.9, 59.6, 0.45, 0.2)
    H.track(b, IMON, [(26.9, 59.6), (27.35, 59.15), (27.35, 57.0), (28.1, 56.25),
                      H.pad_xy(fp["R9"], "1")], FINE)
    L.save(b)
    print(f"stripped {n}")

    b = L.load()
    finish.pours(b)
    L.save(b)
    rep = finish.drc()
    for _ in range(5):
        gone = drop_dangling(rep)
        if not gone:
            break
        print(f"removed {gone} dangling tracks/vias; DRC again:")
        rep = finish.drc()

    # The rules file is all or nothing (complete.write_rules): if the pours
    # come closer than 0.5 mm to a pair, kicad-cli didn't read it.
    gap = H.pour_gap(L.load())
    print(f"closest pour to a pair track: {gap:.3f} mm")
    if gap is None or gap < 0.49:
        sys.exit("the pairs' pour rule didn't take: check countdown-driver.kicad_dru parses")


if __name__ == "__main__":
    main()
    H.done()
