#!/usr/bin/env python3
"""
Write hardware/lib/countdown.pretty/NFC_Coil_ST25DV_30x20mm.kicad_mod, AE1,
the ST25DV's NFC coil, with KiCad's own footprint API. The geometry and the
sums are nfc_coil.py's; this draws them.

The coil shorts its two terminals together at DC, which is what a coil does,
and KiCad needs telling. The F.Cu spiral, from pad 1 (ANT0, SMD) to the hole in
the middle, is copper drawn in the footprint, and the footprint is a net tie
(pads 1 and 2), KiCad's way of letting a footprint's copper join two nets. The
hole is pad 2 (ANT1), and the B.Cu spiral from it out to the terminal is part
of pad 2 itself: the terminal pad is plated through, a 1.5 mm square on F.Cu
where ANT1 arrives, and on B.Cu a custom shape that is the whole spiral, under
solder mask (no B.Mask opening). Two pads 2 that overlap are one pad to KiCad,
so it asks for no track between them; a second pad 2 that only drawn copper
joined left KiCad wanting a track, and the other ways round that (duplicate pad
numbers as jumpers, or a hole numbered 3 or unnumbered) all made DRC call the
coil a short. Same pads 1 and 2, same places, same 30.5 x 20.5 mm courtyard as
the placeholder it replaces, so the board's routing and keep-out stay as they
are. Nothing to place: it is out of the position files.

Before writing, it checks the drawn copper against nfc_coil.py's rules: every
gap between two non-adjacent pieces on a layer at least the coil's spacing,
and every piece EDGE_GAP inside the keep-out, notch included.

Run with KiCad's bundled Python:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \\
        hardware/rev-a/scripts/nfc_coil_footprint.py
"""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nfc_coil as C  # noqa: E402

LIB = os.path.normpath(os.path.join(HERE, "..", "..", "lib", "countdown.pretty"))
NAME = "NFC_Coil_ST25DV_30x20mm"
MM = pcbnew.FromMM
PAD, PAD_DRILL, PAD_RING = 1.5, 0.4, 1.0       # terminal: F.Cu square, drill, ring on the other layers


def point_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    u = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)


def seg_seg(a, b):
    """Distance between two axis-aligned segments (x0, y0, x1, y1, ...)."""
    p, q, r, s = a[:2], a[2:4], b[:2], b[2:4]
    if (a[1] == a[3]) != (b[1] == b[3]):          # perpendicular: do they cross?
        h, v = (a, b) if a[1] == a[3] else (b, a)
        if min(h[0], h[2]) <= v[0] <= max(h[0], h[2]) and min(v[1], v[3]) <= h[1] <= max(v[1], v[3]):
            return 0.0
    return min(point_seg(p, r, s), point_seg(q, r, s), point_seg(r, p, q), point_seg(s, p, q))


def check(segs, w, s):
    for z in (0.0, -C.Z_B):
        layer = [g for g in segs if g[4] == z]
        for i, a in enumerate(layer):
            for b in layer[i + 2:]:
                gap = seg_seg(a, b) - w
                if gap < s - 1e-6:
                    raise SystemExit(f"coil copper {gap:.3f} mm apart (< {s}) at {a[:4]} / {b[:4]}")
    m = C.EDGE_GAP + w / 2 - 1e-6
    for g in segs:
        for x, y in (g[:2], g[2:4]):
            if not (C.AREA[0] + m <= x <= C.AREA[2] - m and C.AREA[1] + m <= y <= C.AREA[3] - m):
                raise SystemExit(f"coil copper at ({x}, {y}) is outside the keep-out less {C.EDGE_GAP} mm")
    # the notch: only the pads' own leads go in
    nl, nt, nr = C.NOTCH[0] - m, C.NOTCH[1] - m, C.NOTCH[2] + m
    for g in segs:
        lead = g[0] == g[2] and (g[0], max(g[1], g[3])) in (C.PAD1, C.PAD2)
        if lead:
            continue
        x0, x1, y1 = min(g[0], g[2]), max(g[0], g[2]), max(g[1], g[3])
        if x1 > nl and x0 < nr and y1 > nt:
            raise SystemExit(f"coil copper {g[:4]} runs into the notch")


def shape(fp, layer, a, b, width):
    s = pcbnew.PCB_SHAPE(fp)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
    s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(layer)
    s.SetWidth(MM(width))
    fp.Add(s)


def rect(fp, layer, w, h, width):
    s = pcbnew.PCB_SHAPE(fp)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(pcbnew.VECTOR2I(MM(-w / 2), MM(-h / 2)))
    s.SetEnd(pcbnew.VECTOR2I(MM(w / 2), MM(h / 2)))
    s.SetLayer(layer)
    s.SetWidth(MM(width))
    fp.Add(s)


def text(fp, layer, txt, y, size):
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(txt)
    t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(0, MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    fp.Add(t)


def pad(fp, num, xy, size, drill=None, shape=pcbnew.PAD_SHAPE_RECT):
    p = pcbnew.PAD(fp)
    p.SetNumber(num)
    if drill:                   # the hole in the middle: tented, like a via
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetLayerSet(pcbnew.LSET.AllCuMask())
        p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
    else:
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        mask = pcbnew.LSET()
        for layer in (pcbnew.F_Cu, pcbnew.F_Mask):     # bare copper, no paste: nothing solders here
            mask.AddLayer(layer)
        p.SetLayerSet(mask)
    p.SetShape(shape)
    p.SetSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    p.SetPosition(pcbnew.VECTOR2I(MM(xy[0]), MM(xy[1])))
    fp.Add(p)
    return p


def b_spiral_pad(fp, segs, width):
    """Pad 2: plated through at the terminal, square on F.Cu, a ring on the
    inner layers, and on B.Cu the B.Cu spiral as a custom shape, masked over."""
    p = pcbnew.PAD(fp)
    p.SetNumber("2")
    p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    layers = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu, pcbnew.F_Mask):
        layers.AddLayer(layer)
    p.SetLayerSet(layers)
    p.SetDrillSize(pcbnew.VECTOR2I(MM(PAD_DRILL), MM(PAD_DRILL)))
    p.SetPosition(pcbnew.VECTOR2I(MM(C.PAD2[0]), MM(C.PAD2[1])))
    p.Padstack().SetMode(pcbnew.PADSTACK.MODE_FRONT_INNER_BACK)
    p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
    p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(PAD), MM(PAD)))
    p.SetShape(pcbnew.In1_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.In1_Cu, pcbnew.VECTOR2I(MM(PAD_RING), MM(PAD_RING)))
    p.SetShape(pcbnew.B_Cu, pcbnew.PAD_SHAPE_CUSTOM)
    p.SetAnchorPadShape(pcbnew.B_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.B_Cu, pcbnew.VECTOR2I(MM(PAD_RING), MM(PAD_RING)))
    for g in segs:              # primitives are relative to the pad
        s = pcbnew.PCB_SHAPE(None, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(MM(g[0] - C.PAD2[0]), MM(g[1] - C.PAD2[1])))
        s.SetEnd(pcbnew.VECTOR2I(MM(g[2] - C.PAD2[0]), MM(g[3] - C.PAD2[1])))
        s.SetWidth(MM(width))
        s.thisown = 0
        p.AddPrimitiveShape(pcbnew.B_Cu, s)
    fp.Add(p)
    return p


def main():
    r = C.report()
    segs, f_pts, b_pts, via = C.path(C.TURNS, C.WIDTH, C.SPACE)
    check(segs, C.WIDTH, C.SPACE)
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("countdown", NAME))
    fp.SetLibDescription(
        f"NFC coil for the ST25DV (AE1), 13.56 MHz with the tag's 28.5 pF: {C.TURNS} turns on F.Cu and "
        f"{C.TURNS} on B.Cu in series, {C.WIDTH} mm track, {C.SPACE} mm gap, in 30 x 20 mm. "
        f"{r['L_uH']:.2f} uH computed (Greenhouse), {r['f_MHz']:.2f} MHz with {C.CPAR * 1e12:.1f} pF of its own; "
        f"C36 across it tunes down. Made by hardware/rev-a/scripts/nfc_coil_footprint.py; not measured.")
    fp.SetKeywords("NFC antenna coil ST25DV 13.56MHz net tie")
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    fp.AddNetTiePadGroup("1,2")

    pad(fp, "1", C.PAD1, PAD)
    pad(fp, "2", via, C.VIA, C.VIA_DRILL, pcbnew.PAD_SHAPE_CIRCLE)
    b_spiral_pad(fp, [g for g in segs if g[4] != 0.0], C.WIDTH)
    for g in segs:
        if g[4] == 0.0:
            shape(fp, pcbnew.F_Cu, g[:2], g[2:4], C.WIDTH)

    rect(fp, pcbnew.F_CrtYd, 30.5, 20.5, 0.05)
    rect(fp, pcbnew.F_SilkS, 30.0, 20.0, 0.12)
    rect(fp, pcbnew.F_Fab, 30.0, 20.0, 0.1)
    text(fp, pcbnew.F_SilkS, "NFC", -1.5, 1.5)
    text(fp, pcbnew.F_Fab, "${REFERENCE}", 1.5, 1.0)
    fp.Reference().SetPosition(pcbnew.VECTOR2I(0, MM(-20.5 / 2 - 1.5)))
    fp.Value().SetPosition(pcbnew.VECTOR2I(0, MM(20.5 / 2 + 1.5)))
    fp.Value().SetLayer(pcbnew.F_Fab)

    os.makedirs(LIB, exist_ok=True)
    path = os.path.join(LIB, NAME + ".kicad_mod")
    if os.path.exists(path):
        os.remove(path)
    # Name the plugin: guessing it from the path fails on an empty .pretty folder.
    io = pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP)
    io.FootprintSave(LIB, fp)
    print(f"wrote {path}: {len(segs)} segments, {r['L_uH']:.3f} uH, {r['f_MHz']:.2f} MHz, via at {via}")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
