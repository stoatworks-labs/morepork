"""Write the board's shape into board_rev_a.scad for the enclosure.

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
        board_to_scad.py ../rev-a/countdown-driver.kicad_pcb board_rev_a.scad

Run it with KiCad's own Python (it needs pcbnew) after any change to the outline, a panel
connector, a mounting hole, an LED, a button, the coil or a part near an edge. It reads the
outline, every footprint's courtyard and through-hole pads, the mounting holes, the coil's
and the antenna's keep-outs, and asks kicad-cli for the populated board as an STL to measure
how tall each part stands. Parts with no 3D model file (KiCad 10's library is missing the
XLRs, the RJ45, the DC jack and the USB-C socket) take their height from FALLBACK below,
which cites the drawing each number came from.

The panel connectors are found by their datum, the point where each one's front meets the
panel, from the layout's own table (rev-a/scripts/layout_lib.DATUMS). place.py put each datum
on the board edge (the USB-C 0.8 mm past it), so the panels' inner faces are the board edges.

The case frame: X = kicad_x - left edge, Y = front edge - kicad_y (so Y = 0 is the front,
the XLR edge, and Y grows towards the rear), Z = 0 on the board's underside. Heights are from
the face a part sits on: up from the top for F parts, down from the underside for B parts.
"""
import math
import os
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rev-a", "scripts"))
from layout_lib import DATUMS, _rot  # noqa: E402  the layout's own panel datums

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KICAD_MODELS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels"

# Parts KiCad has no 3D model for: height above the face they sit on, from their drawings.
FALLBACK = {
    # Neutrik ST-NC3FAH2 index C and ST-NC3MAH index C (read 2026-11-04): the A-series front
    # is 12.8 above the axis and 12.5 below it, and the housing stands on the PCB [?].
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal": 25.3,
    "Jack_XLR_Neutrik_NC3MAH_Horizontal": 25.3,
    # HanRun HR911105A, as reproduced in Handson Technology's data sheet: 15.88 x 21.40 x 13.50.
    "RJ45_Hanrun_HR911105A_Horizontal": 13.5,
    # Kycon KLDX-0202-xC rev D5: body 9.0 wide, 10.8 tall, 14.5 long.
    "BarrelJack_Kycon_KLDX-0202-xC_Horizontal": 10.8,
    # HRO TYPE-C-31-M-12 drawing (LCSC C165948): shell 8.94 wide, 3.26 tall (as Cuckoo).
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": 3.26,
    # APV ANR4030T3R9M, what parts.csv fits on this land: 4 x 4 x 3.0 mm.
    "L_Taiyo-Yuden_NR-40xx": 3.0,
    # ST25DV04K in UFDFPN8 2x3: 0.6 max is usual for the package [?].
    "DFN-8-1EP_3x2mm_P0.5mm_EP1.36x1.46mm": 0.6,
    # HUSB238 in DFN-10 3x3: 0.8 max is usual for the package [?].
    "WDFN-10-1EP_3x3mm_P0.5mm_EP1.8x2.5mm": 0.8,
    "NFC_Coil_ST25DV_30x20mm": 0.0,       # copper
    "MountingHole_3.2mm_M3_Pad_Via": 0.0,
    "TestPoint_Pad_D1.0mm": 0.0,          # a pad
}
# How far through-hole pins with no model poke out of the far face, where a drawing says.
PIN_OUT = {
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal": 3.4 - 1.6,   # ST-NC3FAH2: 3.4 +-0.2 below the seat
    "Jack_XLR_Neutrik_NC3MAH_Horizontal": 3.5 - 1.6,    # ST-NC3MAH: 3.5 below the seat
    "BarrelJack_Kycon_KLDX-0202-xC_Horizontal": 3.9 - 1.6,  # Kycon: 3.6 +-0.3 below the seat
}
PIN_DEFAULT = 2.5  # everything else with no model, hand-soldered and not trimmed [?]

# The panel connectors, by footprint: the kind of opening each needs. Their faces' sizes are
# in the scad, from the same drawings (board_rev_a.scad writes them out with their sources).
PANEL = {
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal": "xlr",
    "Jack_XLR_Neutrik_NC3MAH_Horizontal": "xlr",
    "RJ45_Hanrun_HR911105A_Horizontal": "rj45",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "usbc",
    "BarrelJack_Kycon_KLDX-0202-xC_Horizontal": "dc",
    "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS": "button",
}
LED_REACH = 10.0   # LEDs this close to the front edge get light pipes
TOP_BUTTONS = ("SW_SPST_TL3342",)   # top-actuated buttons reached through the lid


def has_model(fp, project_dir):
    """True if one of the footprint's 3D models is a file kicad-cli will find."""
    for m in fp.Models():
        path = m.m_Filename.replace("${KICAD10_3DMODEL_DIR}", KICAD_MODELS)
        path = path.replace("${KIPRJMOD}", project_dir)
        if os.path.exists(path):
            return True
    return False


def mm(v):
    return round(pcbnew.ToMM(v), 3)


def read_stl(path):
    """kicad-cli writes ASCII STL."""
    vs = [tuple(map(float, l.split()[1:4])) for l in open(path) if l.strip().startswith("vertex")]
    return [vs[i:i + 3] for i in range(0, len(vs), 3)]


def main(pcb_path, out_path):
    board = pcbnew.LoadBoard(pcb_path)
    edges = [d for d in board.GetDrawings() if d.GetLayerName() == "Edge.Cuts"]
    plain = (len(edges) == 1 and edges[0].GetShape() == pcbnew.SHAPE_T_RECT) or \
            (len(edges) == 4 and all(d.GetShape() == pcbnew.SHAPE_T_SEGMENT for d in edges))
    if not plain:
        sys.exit("the enclosure expects a plain rectangular outline")
    # The outline's own line centres, not its bounding box (which includes the line width).
    ex = [mm(p.x) for d in edges for p in (d.GetStart(), d.GetEnd())]
    ey = [mm(p.y) for d in edges for p in (d.GetStart(), d.GetEnd())]
    x0, x1, y0, y1 = min(ex), max(ex), min(ey), max(ey)
    W, H = round(x1 - x0, 3), round(y1 - y0, 3)
    T = mm(board.GetDesignSettings().GetBoardThickness())

    def X(kx):
        return round(kx - x0, 3)

    def Y(ky):
        return round(y1 - ky, 3)

    def rect(l, t, r, b):  # KiCad box -> [X0, Y0, X1, Y1] in the case frame
        return [X(l), Y(b), X(r), Y(t)]

    # The populated board, to measure. kicad-cli's STL has KiCad's y negated.
    with tempfile.TemporaryDirectory() as tmp:
        stl = os.path.join(tmp, "parts.stl")
        subprocess.run([KICAD_CLI, "pcb", "export", "stl", "-f", "--no-board-body", "-o", stl,
                        pcb_path], check=True, capture_output=True)
        tris = read_stl(stl)
        body = os.path.join(tmp, "body.stl")
        subprocess.run([KICAD_CLI, "pcb", "export", "stl", "-f", "--board-only", "-o", body,
                        pcb_path], check=True, capture_output=True)
        body_z = [v[2] for t in read_stl(body) for v in t]

    project_dir = os.path.dirname(os.path.abspath(pcb_path))
    fps = []
    for fp in board.GetFootprints():
        flipped = fp.IsFlipped()
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if flipped else pcbnew.F_CrtYd).BBox()
        box = (mm(cy.GetLeft()), mm(cy.GetTop()), mm(cy.GetRight()), mm(cy.GetBottom()))
        # What owns the model's triangles: the courtyard and the fab outline together, since
        # an overhanging plunger (SW3's) can stand outside its courtyard.
        own = cy
        for g in fp.GraphicalItems():
            if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayerName() in ("F.Fab", "B.Fab"):
                own.Merge(g.GetBoundingBox())
        fps.append(dict(ref=fp.GetReference(), fp=fp, side="B" if flipped else "F",
                        name=fp.GetFPID().GetLibItemName().wx_str(), box=box,
                        own=(mm(own.GetLeft()), mm(own.GetTop()), mm(own.GetRight()), mm(own.GetBottom())),
                        model=has_model(fp, project_dir), z=[], beyond=[]))

    # Give each triangle to the footprint with a model whose courtyard holds its centre (or
    # comes nearest, within 0.3 mm), on the side its centre is on. Where courtyards nest (the
    # ESP32's reaches over its neighbours), the smallest one that holds it wins.
    for f in fps:
        l, t, r, b = f["own"]
        f["area"] = (r - l) * (b - t)

    def owner(cx, cy, top):
        best, best_k = None, (0.3, 0.0)
        for f in fps:
            l, t, r, b = f["own"]
            d = max(l - cx, cx - r, t - cy, cy - b, 0.0)
            k = (d, f["area"])
            if f["model"] and (f["side"] == "F") == top and d <= 0.3 and (best is None or k < best_k):
                best, best_k = f, k
        return best

    zs_top = []
    for tri in tris:
        cx = sum(v[0] for v in tri) / 3
        cy = -sum(v[1] for v in tri) / 3
        cz = sum(v[2] for v in tri) / 3
        f = owner(cx, cy, cz > T / 2) or owner(cx, cy, cz <= T / 2)
        if f:
            f["z"].extend(v[2] for v in tri)
            f["beyond"].extend(v for v in tri if -v[1] > y1 + 0.01 or -v[1] < y0 - 0.01)
    for f in fps:
        if f["z"] and not any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in f["fp"].Pads()):
            if f["side"] == "F":
                zs_top.append(min(f["z"]))
    # Where parts sit in the export. SMD parts on top sit on the outer copper and mask, above
    # the body's dielectric (0 to 1.51 in kicad-cli 10.0.4). Rev A has no parts underneath, so
    # the underside face is the body's, moved out by the same copper and mask: -0.085, which
    # makes the exported board 1.68 thick, as on Cuckoo.
    face_top = sorted(zs_top)[len(zs_top) // 2]
    face_bot = min(body_z) - (face_top - max(body_z))

    def clip(r):  # courtyards that reach far past the edge (the ESP32's antenna clearance)
        return [max(r[0], -4.0), max(r[1], -4.0), min(r[2], W + 4.0), min(r[3], H + 4.0)]

    parts, pins, missing = [], [], []
    for f in fps:
        if f["z"]:
            h = max(f["z"]) - face_top if f["side"] == "F" else face_bot - min(f["z"])
        else:
            if f["name"] not in FALLBACK:
                sys.exit(f"{f['ref']} ({f['name']}) has no 3D model and no FALLBACK height")
            h = FALLBACK[f["name"]]
            missing.append(f["ref"])
        f["h"] = round(h, 3)
        parts.append([f["ref"], f["side"], clip(rect(*f["box"])), f["h"]])
        # Through-hole pins poke out of the far face; measure how far where there is a model.
        far = [z for z in f["z"] if (z < face_bot - 0.01 if f["side"] == "F" else z > face_top + 0.01)]
        if far:
            depth = face_bot - min(far) if f["side"] == "F" else max(far) - face_top
        else:
            depth = PIN_OUT.get(f["name"], PIN_DEFAULT)
        for p in f["fp"].Pads():
            # Real pins only: not the mounting holes, the coil's via, or thermal vias.
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and not f["ref"].startswith("H") \
                    and f["name"] not in ("NFC_Coil_ST25DV_30x20mm",) and mm(p.GetDrillSize().x) >= 0.5:
                pb = p.GetBoundingBox()
                pins.append([f["ref"], "B" if f["side"] == "F" else "F",
                             rect(mm(pb.GetLeft()), mm(pb.GetTop()), mm(pb.GetRight()), mm(pb.GetBottom())),
                             round(depth, 3)])

    by_ref = {f["ref"]: f for f in fps}

    # Panel connectors: the datum on the board, the edge it faces and how far past the edge it
    # sits. The datum is the middle of each one's front, so its X is the opening's centre.
    ports = []
    for f in sorted(fps, key=lambda f: f["ref"]):
        if f["name"] not in PANEL:
            continue
        dx, dy, fx, fy = DATUMS[f["name"]]
        deg = f["fp"].GetOrientationDegrees()
        ox, oy = _rot(dx, dy, deg)
        rfx, rfy = (round(v) for v in _rot(fx, fy, deg))
        kx = mm(f["fp"].GetPosition().x) + ox
        ky = mm(f["fp"].GetPosition().y) + oy
        if (rfx, rfy) == (0, 1):
            edge, proud = "front", ky - y1
        elif (rfx, rfy) == (0, -1):
            edge, proud = "rear", y0 - ky
        else:
            sys.exit(f"{f['ref']} faces a side edge; the enclosure has panels front and rear only")
        if proud < -0.05:
            sys.exit(f"{f['ref']}'s front is {-proud:.2f} mm inside the board edge")
        ports.append([f["ref"], PANEL[f["name"]], edge, X(kx), round(proud, 3)])

    # The angled identify button, from its model: past the front edge there is a square boss
    # (up to 1 mm out) and the plunger in front of it.
    sw3 = None
    for f in fps:
        if PANEL.get(f["name"]) == "button":
            past = [(v, -v[1] - y1) for v in f["beyond"] if -v[1] > y1 + 0.01]
            tip = [v for v, d in past if d > 1.0]
            boss = [(v, d) for v, d in past if d <= 1.0]
            if not tip or not boss:
                sys.exit(f"{f['ref']}'s model has no plunger past the front edge")

            def span(vs, k, off):
                return [round(min(v[k] for v in vs) - off, 3), round(max(v[k] for v in vs) - off, 3)]
            sw3 = [f["ref"], span(tip, 0, x0), span(tip, 2, face_top), round(max(d for v, d in past), 3),
                   span([v for v, d in boss], 0, x0), span([v for v, d in boss], 2, face_top),
                   round(max(d for v, d in boss), 3)]

    # Top-mount LEDs near the front edge: light pipes to the front panel.
    leds = []
    for f in sorted(fps, key=lambda f: f["ref"]):
        if f["name"].startswith("LED_") and f["side"] == "F":
            p = f["fp"].GetPosition()
            if Y(mm(p.y)) <= LED_REACH:
                fab = [g for g in f["fp"].GraphicalItems()
                       if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayerName() == "F.Fab"]
                fb = fab[0].GetBoundingBox()
                for g in fab[1:]:
                    fb.Merge(g.GetBoundingBox())
                leds.append([f["ref"], [X(mm(p.x)), Y(mm(p.y))],
                             rect(mm(fb.GetLeft()), mm(fb.GetTop()), mm(fb.GetRight()), mm(fb.GetBottom())),
                             f["h"]])

    buttons = [[f["ref"], [X(mm(f["fp"].GetPosition().x)), Y(mm(f["fp"].GetPosition().y))], f["h"]]
               for f in sorted(fps, key=lambda f: f["ref"]) if f["name"] in TOP_BUTTONS]

    holes = []
    for f in sorted(fps, key=lambda f: f["ref"]):
        if f["name"].startswith("MountingHole"):
            big = max(f["fp"].Pads(), key=lambda p: p.GetDrillSize().x)
            holes.append([f["ref"], [X(mm(big.GetPosition().x)), Y(mm(big.GetPosition().y))],
                          mm(big.GetSize().x), mm(big.GetDrillSize().x)])

    nfc = antenna = None
    for z in board.Zones():
        if z.GetIsRuleArea() and "NFC" in z.GetZoneName():
            zb = z.GetBoundingBox()
            nfc = rect(mm(zb.GetLeft()), mm(zb.GetTop()), mm(zb.GetRight()), mm(zb.GetBottom()))
    for f in fps:
        if f["name"].startswith("ESP32"):
            for z in f["fp"].Zones():
                if z.GetIsRuleArea():
                    zb = z.GetBoundingBox()
                    a = rect(mm(zb.GetLeft()), mm(zb.GetTop()), mm(zb.GetRight()), mm(zb.GetBottom()))
                    antenna = [max(a[0], 0.0), max(a[1], 0.0), min(a[2], W), min(a[3], H)]
            module = f
    if nfc is None or antenna is None:
        sys.exit("no NFC coil keep-out or ESP32 antenna keep-out found")
    tps = sorted([f["ref"], X(mm(f["fp"].GetPosition().x)), Y(mm(f["fp"].GetPosition().y))]
                 for f in fps if f["ref"].startswith("TP"))

    def scad(v):
        if isinstance(v, str):
            return '"%s"' % v
        if isinstance(v, (list, tuple)):
            return "[" + ", ".join(scad(i) for i in v) + "]"
        return ("%.3f" % v).rstrip("0").rstrip(".")

    out = [
        "// Generated by board_to_scad.py from %s. Do not edit; run the script again."
        % os.path.relpath(pcb_path, os.path.dirname(os.path.abspath(out_path))),
        "// Case frame: X from the left edge, Y from the front (XLR) edge towards the rear,",
        "// Z = 0 on the underside. Heights are from the face a part sits on.",
        "// No 3D model, heights from FALLBACK: %s." % ", ".join(sorted(missing)),
        "",
        "board = %s;  // outline, mm" % scad([W, H]),
        "board_t = %s;" % scad(T),
        "",
        "// [ref, side, [x0, y0, x1, y1] courtyard (clipped 4 mm past the edges), height]",
        "parts = [\n" + ",\n".join("    " + scad(p) for p in sorted(parts)) + "\n];",
        "",
        "// Through-hole pins out of the far face: [ref, face they poke from, pad box, how far]",
        "pins = [\n" + ",\n".join("    " + scad(p) for p in pins) + "\n];",
        "",
        "// Panel connectors: [ref, kind, edge, X of the front's middle, front past the board edge]",
        "ports = [\n" + ",\n".join("    " + scad(p) for p in ports) + "\n];",
        "",
        "// The connectors' fronts, from their drawings (all read 2026-11-04):",
        "// Neutrik ST-NC3FAH2 index C and ST-NC3MAH index C, the same A-series front for both:",
        "xlr_axis_h = 12.5;          // axis above the PCB's top face (housing on the PCB) [?]",
        "xlr_nose = [21.9, 2.7];     // nose diameter (+0/-0.5), how far it stands past the flange",
        "xlr_flange = [12.8, 12.5];  // flange to the left of and above the axis / right and below",
        "xlr_ears = [[-9.9, 9.9], [9.9, -9.9]];  // screw holes from the axis, front view (x right, z up)",
        "xlr_ear_hole = 2.35;        // in the housing, for Neutrik's 2.9 mm self-tapping A-screw",
        "xlr_cutout = [22, 3.2, 19.8];  // panel: hole >= 22, screw holes >= 3.2 on a 19.8 square",
        "xlr_body = [19.5, 18.6];    // housing behind the flange face, female / male",
        "// HanRun HR911105A (Handson Technology's copy of the drawing): front 15.88 wide, 13.5 tall.",
        "rj45_face = [15.88, 13.5];",
        "// HRO TYPE-C-31-M-12 (LCSC C165948): shell 8.94 x 3.26, on the PCB [?].",
        "usbc_face = [8.94, 3.26];",
        "// Kycon KLDX-0202-xC rev D5: body 9.0 wide, 10.8 tall; socket 6.4 across, centred 6.4 up.",
        "dc_face = [9.0, 10.8];",
        "dc_socket = [6.4, 6.4];     // diameter, centre above the PCB",
        "",
        "// The identify button past the front edge, from KiCad's PTS645 model: [ref, plunger",
        "// [x0, x1], [h0, h1] above the PCB, how far past the edge, then the same for its boss]",
        "sw3 = %s;" % scad(sw3),
        "// Top-mount LEDs near the front edge: [ref, centre, body box, height]",
        "leds = [\n" + ",\n".join("    " + scad(l) for l in leds) + "\n];",
        "// Buttons on top (RESET, BOOT): [ref, centre, height of the actuator]",
        "buttons = %s;" % scad(buttons),
        "// Mounting holes: [ref, centre, pad diameter, drill]",
        "holes = %s;" % scad(holes),
        "nfc = %s;  // the coil's keep-out (no copper on any layer)" % scad(nfc),
        "antenna = %s;  // the ESP32 antenna's keep-out, on the board" % scad(antenna),
        "test_points = %s;" % scad(tps),
        "",
        "// For check.py: the KiCad point at the case origin, the faces in kicad-cli's STL export",
        "// (it draws the board %s thick), and the parts it has no model for." % scad(round(face_top - face_bot, 3)),
        "kicad_origin = %s;" % scad([x0, y1]),
        "export_faces = %s;" % scad([face_top, face_bot]),
        "no_model = %s;" % scad(sorted(missing)),
        "",
    ]
    open(out_path, "w").write("\n".join(out))
    print("wrote %s: %d parts, %d pins, %d ports, %d LEDs, faces at z %.3f / %.3f in the export"
          % (out_path, len(parts), len(pins), len(ports), len(leds), face_top, face_bot))
    sys.stdout.flush()


if __name__ == "__main__":
    main(*sys.argv[1:3])
    os._exit(0)  # pcbnew's teardown segfaults otherwise
