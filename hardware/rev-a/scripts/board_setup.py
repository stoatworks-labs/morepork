#!/usr/bin/env python3
"""
Board setup for Rev A: layers, rules, net classes, outline, mounting holes,
the inner planes and the NFC coil's keep-out. Idempotent: it removes what it
made last time (by layer, name or reference) before making it again.

Run after pcb_sync.py and before place.py (layout_lib.py says which Python).

Stackup: 4 copper layers, F.Cu signal / In1.Cu GND plane / In2.Cu +3V3 plane /
B.Cu signal, 1.6 mm. Both inner layers are typed "power", so Freerouting
leaves them whole. (In2 was "mixed" for a while: signals on it cut the 3V3
plane into islands. fanout.py freeing the outer layers made that unnecessary.) Order on JLC's JLC04161H-7628 (as Cuckoo and nanODE do);
nothing here is impedance-controlled yet (see SCHEMATIC-PLAN.md, layout notes).
"""
import os
import sys

import pcbnew

import layout_lib as L

MM = L.MM

# Rules any 4-layer fab takes without extra cost.
# The TPS26600 footprint's thermal vias are 0.2 mm; JLC's 4-layer process takes them.
# 0.1 mm track and space: the USB-C pins need it, and JLC's 4-layer process takes it.
RULES = dict(track_min=0.10, clearance_min=0.10, via_min=0.45, drill_min=0.2,
             edge=0.3, hole_to_hole=0.25, hole_clearance=0.2)  # JLC multilayer: hole to copper 0.2

NETCLASSES = {
    # name: (track, clearance, via pad, via drill, nets)
    "Default": (0.20, 0.15, 0.6, 0.3, []),
    # DC in, the two 12 V outputs (0.56 A limit each), the OR-ed logic rail,
    # USB VBUS, a controller's pin 3, the buck's switch node and output.
    "Power": (0.60, 0.20, 0.8, 0.4,
              ["+VDC", "OUTA_12V", "OUTB_12V", "/Power in/VLOGIC", "XLR_IN_PWR",
               "/Power in/SW_3V3"]),
    # USB VBUS carries 0.5 A at most and has to leave a USB-C pin beside the CC pins.
    "USB power": (0.40, 0.15, 0.6, 0.3, ["VBUS"]),
    # The 3V3 rails are mostly the In2 plane; their stubs have to reach the
    # W5500's 0.5 mm-pitch pins, so they stay narrow.
    "Rail": (0.20, 0.12, 0.6, 0.3, ["+3V3", "/Ethernet/3V3A"]),
    # The HRO USB-C footprint has 0.27 mm between its GND pins and its shell.
    "Chassis": (0.40, 0.20, 0.8, 0.4, ["Earth"]),
    # USB-C's D+/D- and CC pins are 0.5 mm pitch and D+/D- interleave
    # (B7 A6 A7 B6): a 0.2 mm track at 0.15 mm can't leave a pad. The
    # TPS26600's 0.65 mm-pitch signal pins (ILIM, dVdT, IMON) had the same
    # trouble: a 0.2 mm track can only enter them end-on.
    # Its vias are the smallest JLC's standard 4-layer process drills: joining
    # USB-C's two D- contacts across a D+ pad needs a via pair at 0.5 mm pitch.
    "Fine": (0.15, 0.10, 0.45, 0.2, ["USB_DP", "USB_DN", "/USB and NFC/CC1", "/USB and NFC/CC2",
                                    "/Output power/ILIM_*", "/Output power/DVDT_*",
                                    "/Output power/IMON_*_RAW",
                                    # The ST25DV is a 0.5 mm-pitch DFN: same trouble.
                                    "/USB and NFC/ANT0", "/USB and NFC/ANT1", "NFC_GPO",
                                    "I2C_SDA", "I2C_SCL"]),
}

PLANES = [  # (layer, net, name)
    (pcbnew.In1_Cu, "GND", "GND plane"),
    (pcbnew.In2_Cu, "+3V3", "3V3 plane"),
]
OURS = {name for _, _, name in PLANES} | {"NFC coil keep-out"}

HOLES = [("H1", L.HOLE_INSET, L.HOLE_INSET), ("H2", L.W - L.HOLE_INSET, L.HOLE_INSET),
         ("H3", L.HOLE_INSET, L.H - L.HOLE_INSET), ("H4", L.W - L.HOLE_INSET, L.H - L.HOLE_INSET)]


def setup_layers(b):
    b.SetCopperLayerCount(4)
    b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    b.SetLayerName(pcbnew.In1_Cu, "In1.Cu")
    b.SetLayerName(pcbnew.In2_Cu, "In2.Cu")


def setup_rules(b):
    ds = b.GetDesignSettings()
    ds.m_TrackMinWidth = MM(RULES["track_min"])
    ds.m_MinClearance = MM(RULES["clearance_min"])
    ds.m_ViasMinSize = MM(RULES["via_min"])
    ds.m_MinThroughDrill = MM(RULES["drill_min"])
    ds.m_CopperEdgeClearance = MM(RULES["edge"])
    ds.m_HoleToHoleMin = MM(RULES["hole_to_hole"])
    ds.m_HoleClearance = MM(RULES["hole_clearance"])
    ns = ds.m_NetSettings
    for name, (track, clr, via, drill, nets) in NETCLASSES.items():
        nc = ns.GetDefaultNetclass() if name == "Default" else pcbnew.NETCLASS(name)
        nc.SetTrackWidth(MM(track))
        nc.SetClearance(MM(clr))
        nc.SetViaDiameter(MM(via))
        nc.SetViaDrill(MM(drill))
        if name != "Default":
            ns.SetNetclass(name, nc)
        for net in nets:
            ns.SetNetclassPatternAssignment(net, name)
    ns.RecomputeEffectiveNetclasses()
    b.SynchronizeNetsAndNetClasses(True)


DRU = """(version 1)
# Written by scripts/board_setup.py: edit it there.

# Pads beside a track can't always get two thermal spokes into the outer ground
# pours; one is enough for a 0603, a connector's ground pin or a header pin.
(rule "Pads: one spoke is enough"
  (condition "A.Type == 'Pad'")
  (constraint min_resolved_spokes 1))
"""


def rules_file():
    with open(L.BOARD.replace(".kicad_pcb", ".kicad_dru"), "w", encoding="utf-8") as f:
        f.write(DRU)


def bom_flags(b):
    """The stock test-point footprint excludes itself from the BOM; the symbol
    doesn't, and parity reports the difference. A test point is a pad with
    nothing to buy, so the schematic is the one that's wrong; this matches the
    footprint to it until the symbol is changed in the GUI."""
    for f in b.GetFootprints():
        if f.GetReference().startswith("TP"):
            f.SetAttributes(f.GetAttributes() & ~pcbnew.FP_EXCLUDE_FROM_BOM)


def outline(b):
    for d in list(b.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            b.Remove(d)
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(L.at(0, 0))
    s.SetEnd(L.at(L.W, L.H))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    b.Add(s)


def holes(b):
    have = {f.GetReference(): f for f in b.GetFootprints()}
    for ref, x, y in HOLES:
        f = have.get(ref)
        if f is None:
            f = pcbnew.FootprintLoad(L.STOCK + "/MountingHole.pretty", "MountingHole_3.2mm_M3_Pad_Via")
            f.SetFPIDAsString("MountingHole:MountingHole_3.2mm_M3_Pad_Via")
            b.Add(f)
            f.SetReference(ref)
            f.SetValue("M3")
        # Board-only: pcb_sync.py never prunes them, and they're no BOM line.
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM)
        f.SetPosition(L.at(x, y))
        gnd = b.FindNet("GND")
        for p in f.Pads():
            p.SetNet(gnd)
        f.SetLocked(True)


def zones(b):
    for z in list(b.Zones()):
        if z.GetZoneName() in OURS:
            b.Remove(z)
    for layer, net, name in PLANES:
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(b.FindNet(net))
        z.SetZoneName(name)
        poly = L.rect_poly(0.3, 0.3, L.W - 0.3, L.H - 0.3)
        poly.thisown = 0          # ZONE.SetOutline keeps the pointer: KiCad owns it now
        z.SetOutline(poly)
        z.SetMinThickness(MM(0.2))
        z.SetLocalClearance(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetAssignedPriority(0)
        b.Add(z)


def nfc_keepout(b):
    """The coil's area: no tracks, vias or pours, so the coil can be drawn there
    later without moving anything. A notch over AE1's two pads lets them be
    reached. Needs AE1 placed, so place.py calls this."""
    # Read AE1 before removing anything (the SWIG trap in main()).
    ae1 = next((f for f in b.GetFootprints() if f.GetReference() == "AE1"), None)
    if ae1 is None:
        return
    area = L.courtyard(ae1)
    pads = pcbnew.SHAPE_POLY_SET()
    for p in ae1.Pads():
        # the terminals, not the coil's hole in the middle (also a pad 2)
        if p.GetSize(pcbnew.F_Cu).x >= MM(1.0):
            pads.Append(p.GetEffectivePolygon(pcbnew.F_Cu, pcbnew.ERROR_INSIDE))
    for z in list(b.Zones()):
        if z.GetZoneName() == "NFC coil keep-out":
            b.Remove(z)
    pads.Inflate(MM(1.2), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, MM(0.05))
    # Open the notch to the nearest edge of the area, so tracks can come in.
    bb = pads.BBox()
    abb = area.BBox()
    cx, cy = (bb.GetLeft() + bb.GetRight()) // 2, (bb.GetTop() + bb.GetBottom()) // 2
    notch = pcbnew.SHAPE_POLY_SET()
    notch.NewOutline()
    if abs(cy - abb.GetTop()) < abs(abb.GetBottom() - cy):
        y0, y1 = abb.GetTop() - MM(1), bb.GetBottom()
    else:
        y0, y1 = bb.GetTop(), abb.GetBottom() + MM(1)
    for px, py in ((bb.GetLeft(), y0), (bb.GetRight(), y0), (bb.GetRight(), y1), (bb.GetLeft(), y1)):
        notch.Append(px, py)
    area.BooleanSubtract(notch)
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetZoneName("NFC coil keep-out")
    ls = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    area.thisown = 0              # SetOutline keeps the pointer
    z.SetOutline(area)
    b.Add(z)


def main():
    b = L.load()
    # SWIG trap (pcb_sync.py, head_clean.py in ANTeater): after any Remove() in a
    # process, pcbnew loses its footprint type, so every footprint is touched
    # before the first removal.
    bom_flags(b)
    holes(b)
    setup_layers(b)
    setup_rules(b)
    outline(b)
    zones(b)
    rules_file()
    L.save(b)
    print(f"board {L.W} x {L.H} mm, 4 layers, {len(HOLES)} holes, planes: "
          + ", ".join(f"{n} on {b.GetLayerName(l)}" for l, n, _ in PLANES))


if __name__ == "__main__":
    main()
    # Leave without Python's teardown: pcbnew segfaults destroying objects it
    # took ownership of (zone outlines). Everything is saved by now.
    sys.stdout.flush()
    os._exit(0)
