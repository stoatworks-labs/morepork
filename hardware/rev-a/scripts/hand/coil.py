#!/usr/bin/env python3
"""
Hand pass: AE1 from the 30 x 20 mm placeholder to the coil itself
(countdown:NFC_Coil_ST25DV_30x20mm, nfc_coil_footprint.py), in the same place.
Pads 1 and 2 and the courtyard are where the placeholder had them, so ANT0 and
ANT1 still end on them and the board's NFC keep-out still fits round it.

The old footprint comes off in a separate Python (the SWIG trap: no removal in
a process that reads the board afterwards); what the new one needs from it (its
place, its link to the schematic symbol, its fields and pad nets) is read
first and handed over. Its fields come from plan.json, the netlist, which
the schematic matches (check_schematic.py).

    <KiCad python> hardware/rev-a/scripts/hand/coil.py
"""
import json
import os
import subprocess
import sys

import hand_lib as H
from hand_lib import L, pcbnew

LIB = os.path.normpath(os.path.join(H.HERE, "..", "..", "..", "lib", "countdown.pretty"))
PLAN = os.path.normpath(os.path.join(H.HERE, "..", "..", "plan.json"))
NAME = "NFC_Coil_ST25DV_30x20mm"

_TAKE_OFF = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import layout_lib as L, pcbnew
b = L.load()
f = next(x for x in b.GetFootprints() if x.GetReference() == "AE1")
keep = {"pos": [f.GetPosition().x, f.GetPosition().y], "angle": f.GetOrientationDegrees(),
        "path": f.GetPath().AsString(), "sheetname": f.GetSheetname(), "sheetfile": f.GetSheetfile(),
        "value": f.GetValue(), "locked": f.IsLocked(), "fpid": f.GetFPIDAsString(),
        "nets": {p.GetNumber(): p.GetNetname() for p in f.Pads()}}
b.Remove(f)
L.save(b)
print(json.dumps(keep))
sys.stdout.flush()
os._exit(0)
"""


def main():
    b = L.load()
    old = H.footprints(b)["AE1"]
    if old.GetFPID().GetLibItemName().wx_str() == NAME:
        print("AE1 is the coil already")
        return
    del b, old
    out = subprocess.run([sys.executable, "-c", _TAKE_OFF, os.path.dirname(H.HERE)],
                         check=True, capture_output=True, text=True).stdout
    keep = json.loads(out.strip().splitlines()[-1])
    b = L.load()
    f = pcbnew.FootprintLoad(LIB, NAME)
    if f is None:
        raise SystemExit(f"no {NAME} in {LIB}: run scripts/nfc_coil_footprint.py")
    f.SetFPID(pcbnew.LIB_ID("countdown", NAME))
    f.SetReference("AE1")
    f.SetValue(keep["value"])
    f.SetPath(pcbnew.KIID_PATH(keep["path"]))
    f.SetSheetname(keep["sheetname"])
    f.SetSheetfile(keep["sheetfile"])
    plan = json.load(open(PLAN))
    part = next(p for p in plan["parts"] if p["ref"] == "AE1")
    if part["footprint"] != "countdown:" + NAME:
        raise SystemExit(f"plan.json has AE1 on {part['footprint']}: update plan.py first")
    for name, value in part["fields"].items():
        fld = pcbnew.PCB_FIELD(f, f.GetNextFieldOrdinal(), name)
        fld.SetText(value)
        fld.SetVisible(False)
        f.Add(fld)
    b.Add(f)
    f.SetPosition(pcbnew.VECTOR2I(*keep["pos"]))
    f.SetOrientationDegrees(keep["angle"])
    for p in f.Pads():
        p.SetNet(b.FindNet(keep["nets"][p.GetNumber()]))
    f.SetLocked(True)
    L.save(b)
    print(f"AE1: {keep['fpid']} -> countdown:{NAME}, pads " +
          ", ".join(f"{p.GetNumber()} {p.GetNetname() or '(no net)'}" for p in f.Pads()))


if __name__ == "__main__":
    main()
    H.done()
