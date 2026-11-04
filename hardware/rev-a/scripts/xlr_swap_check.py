#!/usr/bin/env python3
"""
Prove the XLR genders are still swappable on the board as laid out: on a
scratch copy, swap each of J5, J6, J7 for the other Neutrik A-series gender
at the same panel datum, and check that

  * the panel datum (flange front face on the connector axis) hasn't moved,
  * the swapped connector's courtyard clears every other part's,
  * its pads 1, 2, 3 and G stay inside the board.

Routing is not part of the check: the pads move with the gender, so a swap is
re-routed (route.py), not patched. Never writes the real board.

    <KiCad python> xlr_swap_check.py
"""
import os
import shutil
import sys
import tempfile

import pcbnew

import layout_lib as L
import place

GENDERS = {
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal": "Jack_XLR_Neutrik_NC3MAH_Horizontal",
    "Jack_XLR_Neutrik_NC3MAH_Horizontal": "Jack_XLR_Neutrik_NC3FAH2_Horizontal",
}


def datum_of(fp):
    name = fp.GetFPID().GetLibItemName().wx_str()
    dx, dy, _, _ = L.DATUMS[name]
    ox, oy = L._rot(dx, dy, fp.GetOrientationDegrees())
    x, y = L.board_xy(fp.GetPosition())
    return round(x + ox, 3), round(y + oy, 3)


def main():
    tmp = tempfile.mkdtemp()
    scratch = os.path.join(tmp, "swap.kicad_pcb")
    shutil.copy(L.BOARD, scratch)
    b = pcbnew.LoadBoard(scratch)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    others = {r: L.courtyard(f, 0.1) for r, f in fps.items() if r not in ("J5", "J6", "J7")}
    ok = True
    for ref in ("J5", "J6", "J7"):
        old = fps[ref]
        before = datum_of(old)
        name = old.GetFPID().GetLibItemName().wx_str()
        new_name = GENDERS[name]
        nf = pcbnew.FootprintLoad(L.STOCK + "/Connector_Audio.pretty", new_name)
        b.Add(nf)
        x, y, facing, over = place.EDGE[ref]
        L.place_by_datum(nf, x, y, facing, over)
        after = datum_of(nf)
        moved = (abs(before[0] - after[0]) > 0.01) or (abs(before[1] - after[1]) > 0.01)
        cy = L.courtyard(nf, 0.1)
        hits = sorted(r for r, p in others.items() if L.overlaps(cy, p))
        pads_out = [p.GetNumber() for p in nf.Pads() if p.GetNumber() and not (
            0 < L.board_xy(p.GetPosition())[0] < L.W and 0 < L.board_xy(p.GetPosition())[1] < L.H)]
        verdict = "OK" if not (moved or hits or pads_out) else "FAIL"
        ok &= verdict == "OK"
        print(f"{ref}: {name} -> {new_name}: datum {before} -> {after}"
              f"{' MOVED' if moved else ''}; courtyard clashes {hits or 'none'}; "
              f"pads off board {pads_out or 'none'}: {verdict}")
    shutil.rmtree(tmp)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
