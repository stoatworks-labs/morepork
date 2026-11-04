"""Write each footprint's pad centre, the middle of its pads' copper (KiCad's API).

Usage: <KiCad's python3> pad_centres.py board.kicad_pcb out.json
Writes {reference: [x, y]} in mm, board coordinates (y down). fab.py places JLC's parts by it:
JLC puts a part by its pads, and some footprints have KiCad's origin elsewhere (the ESP32
module's is its body's centre, above its pads; the USB-C receptacle's is off its pads too).
From Cuckoo's (another Stoatworks board). For a pad with
a custom shape it takes the anchor, not the shape: the coil's pad 2 is its whole B.Cu spiral.
"""
import json
import os
import sys

import pcbnew

board_path, out_path = sys.argv[1:3]
centres = {}
for f in pcbnew.LoadBoard(board_path).GetFootprints():
    xs, ys = [], []
    for p in f.Pads():
        q = p.GetBoundingBox() if p.GetShape(pcbnew.F_Cu) != pcbnew.PAD_SHAPE_CUSTOM else None
        if q is None:
            c, r = p.GetPosition(), p.GetSize(pcbnew.F_Cu)
            xs += [c.x - r.x // 2, c.x + r.x // 2]; ys += [c.y - r.y // 2, c.y + r.y // 2]
        else:
            xs += [q.GetLeft(), q.GetRight()]; ys += [q.GetTop(), q.GetBottom()]
    if xs:
        centres[f.GetReference()] = [round((min(xs) + max(xs)) / 2e6, 4), round((min(ys) + max(ys)) / 2e6, 4)]
json.dump(centres, open(out_path, 'w'), indent=1, sort_keys=True)
sys.stdout.flush()
os._exit(0)
