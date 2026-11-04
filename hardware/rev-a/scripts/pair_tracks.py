"""Write where the impedance-controlled pairs run, for the impedance sheet (KiCad's API).

Usage: <KiCad's python3> pair_tracks.py board.kicad_pcb out.json
Writes {"board": [x0, y0, x1, y1], "pairs": {class: [[x0, y0, x1, y1, layer], ...]},
"widths": {class: [mm]}, "layers": {class: [layer]}, "parts": {ref: [x0, y0, x1, y1]}} in
mm, board coordinates (y down), for every track whose net class includes Eth100 or USB90 (the
hand pass's pair classes, scripts/hand/hand_lib.py), and the parts at their ends.
"""
import json
import os
import sys

import pcbnew

PAIRS = ("Eth100", "USB90")
ENDS = ("J3", "U5", "J4", "U6", "U4")

board_path, out_path = sys.argv[1:3]
b = pcbnew.LoadBoard(board_path)
T = pcbnew.ToMM
bb = b.GetBoardEdgesBoundingBox()
out = {"board": [T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())],
       "pairs": {c: [] for c in PAIRS}, "widths": {}, "layers": {}, "parts": {}}
for f in b.GetFootprints():
    if f.GetReference() in ENDS:
        q = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        out["parts"][f.GetReference()] = [T(q.GetLeft()), T(q.GetTop()), T(q.GetRight()), T(q.GetBottom())]
for t in b.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    classes = [c.strip() for c in t.GetNet().GetNetClassName().split(",")]
    for c in PAIRS:
        if c in classes:
            s, e = t.GetStart(), t.GetEnd()
            out["pairs"][c].append([T(s.x), T(s.y), T(e.x), T(e.y), b.GetLayerName(t.GetLayer())])
            out["widths"].setdefault(c, set()).add(round(T(t.GetWidth()), 3))
            out["layers"].setdefault(c, set()).add(b.GetLayerName(t.GetLayer()))
out["widths"] = {c: sorted(v) for c, v in out["widths"].items()}
out["layers"] = {c: sorted(v) for c, v in out["layers"].items()}
json.dump(out, open(out_path, "w"), indent=1)
sys.stdout.flush()
os._exit(0)
