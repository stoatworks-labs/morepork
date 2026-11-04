#!/usr/bin/env python3
"""
Hand pass, last: fill every zone and save, so the board file carries pours that
match its copper. DRC and the Gerber export refill on their own, but the saved
fill is what KiCad shows on opening and what kicad-cli's renders draw; before
this, it still had the clearance round the +VDC trunk power.py replaced.

    <KiCad python> hardware/rev-a/scripts/hand/fill.py
"""
import hand_lib as H
from hand_lib import L, pcbnew


def main():
    b = L.load()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    L.save(b)
    print(f"filled {len(list(b.Zones()))} zones")


if __name__ == "__main__":
    main()
    H.done()
