#!/usr/bin/env python3
"""
Finish Rev A after routing: ground pours on both outer layers, then a
zone refill and DRC with schematic parity through kicad-cli, which writes the
filled zones back into the board. Prints a summary; the full report is
route/drc.json.

    <KiCad python> finish.py
"""
import collections
import json
import os
import subprocess
import sys

import pcbnew

import layout_lib as L

MM = L.MM
POURS = [(pcbnew.F_Cu, "GND top"), (pcbnew.B_Cu, "GND bottom")]


def pours(b):
    names = {n for _, n in POURS}
    for z in list(b.Zones()):
        if z.GetZoneName() in names:
            b.Remove(z)
    gnd = b.FindNet("GND")
    for layer, name in POURS:
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetZoneName(name)
        poly = L.rect_poly(0.3, 0.3, L.W - 0.3, L.H - 0.3)
        poly.thisown = 0                 # SetOutline keeps the pointer
        z.SetOutline(poly)
        z.SetMinThickness(MM(0.2))
        z.SetLocalClearance(MM(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(0)
        b.Add(z)


# Reference designators that stay on the silkscreen: what a person finds by
# eye on the bench. Everything else (passives, TVS, the OR diodes) moves to
# F.Fab, the assembly drawing, where it can't sit on copper or on a neighbour.
SILK_KEEP = ("J", "U", "SW", "TP", "AE", "H")
SILK_LEDS = {"D5", "D6", "D7", "D8", "D9", "D10", "D11"}


def silk(b):
    moved = 0
    for f in b.GetFootprints():
        ref = f.GetReference()
        keep = ref.startswith(SILK_KEEP) or ref in SILK_LEDS
        t = f.Reference()
        if not keep and t.GetLayer() == pcbnew.F_SilkS:
            t.SetLayer(pcbnew.F_Fab)
            moved += 1
    return moved


def drop_dangling(rep):
    """Freerouting leaves a via behind where it gave up on a connection. Remove
    the ones DRC calls dangling, in a separate Python (the SWIG trap: no
    removal in a process that reads the board afterwards)."""
    spots = [(i["pos"]["x"], i["pos"]["y"]) for v in rep.get("violations", [])
             if v["type"] == "via_dangling" for i in v["items"]]
    if not spots:
        return 0
    code = ("import layout_lib as L, sys, os, pcbnew\n"
            f"spots = {spots!r}\n"
            "b = L.load()\n"
            "vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and not t.IsLocked()]\n"
            "gone = [v for v in vias if any(abs(pcbnew.ToMM(v.GetPosition().x) - x) < 0.01 and "
            "abs(pcbnew.ToMM(v.GetPosition().y) - y) < 0.01 for x, y in spots)]\n"
            "[b.Remove(v) for v in gone]\n"
            "L.save(b)\n"
            "print(len(gone)); sys.stdout.flush(); os._exit(0)\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=os.path.dirname(os.path.abspath(__file__)),
                       capture_output=True, text=True)
    n = [l for l in r.stdout.splitlines() if l.strip().isdigit()]
    return int(n[-1]) if n else 0


def drc():
    out = os.path.join(L.REV, "route", "drc.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = subprocess.run([L.KICAD_CLI, "pcb", "drc", "--schematic-parity", "--refill-zones",
                        "--save-board", "--severity-all", "--format", "json", "-o", out, L.BOARD],
                       capture_output=True, text=True)
    if not os.path.exists(out):
        sys.exit(f"DRC failed:\n{r.stdout}\n{r.stderr}")
    rep = json.load(open(out, encoding="utf-8"))
    kinds = collections.Counter((v["severity"], v["type"]) for v in rep.get("violations", []))
    unconnected = len(rep.get("unconnected_items", []))
    parity = len(rep.get("schematic_parity", []))
    print(f"DRC: {sum(kinds.values())} violations, {unconnected} unconnected, {parity} parity")
    for (sev, typ), n in sorted(kinds.items()):
        print(f"  {n:4} {sev:8} {typ}")
    return rep


def main():
    b = L.load()
    moved = silk(b)
    pours(b)
    L.save(b)
    print(f"{moved} passive references moved to F.Fab")
    rep = drc()
    gone = drop_dangling(rep)
    if gone:
        print(f"removed {gone} dangling vias; DRC again:")
        drc()


if __name__ == "__main__":
    main()
    # Leave without Python's teardown: pcbnew segfaults destroying objects it
    # took ownership of (zone outlines). Everything is saved by now.
    sys.stdout.flush()
    os._exit(0)
