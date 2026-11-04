#!/usr/bin/env python3
"""
Rev A placement. Everything on the top side.

1. ANCHORS go where the box needs them: connectors by their panel datum
   (layout_lib.DATUMS: the XLRs, button and LEDs on the front edge, DC in, RJ45
   and USB-C on the rear, the ESP32's antenna on the right edge) and the ICs
   where their connectors are.
2. Every other part is placed AUTOMATICALLY next to what it serves: the pads,
   on parts already placed from the SAME schematic sheet, that it shares a
   signal net with (rails and ground don't count). HINTS name the pad for the
   parts the netlist can't place by itself: decoupling caps, the OR diodes.
   Each part goes to the nearest spot, spiralling out, where its courtyard
   clears every other courtyard and the board edge, in whichever of the four
   rotations makes its ratsnest shortest.

Re-running it re-places everything (anchors and all), so it is also how an XLR
gender swap is laid out: change the footprint in plan.py and the schematic,
run pcb_sync.py, run this; the datum keeps the panel face where it was.
"""
import json
import math
import os
import sys

import pcbnew

import layout_lib as L
import board_setup

W, H = L.W, L.H
FRONT, REAR, RIGHT = (0, 1), (0, -1), (1, 0)

# ref: (x, y, facing, overhang mm)
EDGE = {
    "J5": (22.0, H, FRONT, 0.0),    # XLR OUT A
    "J6": (54.0, H, FRONT, 0.0),    # XLR OUT B
    "J7": (86.0, H, FRONT, 0.0),    # XLR IN
    "SW3": (106.0, H, FRONT, 0.0),  # identify, right-angle; plunger 3.3 mm through the panel
    "J1": (14.0, 0.0, REAR, 0.0),   # DC in
    "J3": (56.0, 0.0, REAR, 0.0),   # RJ45
    "J4": (86.0, 0.0, REAR, 0.8),   # USB-C, 0.8 mm proud so a plug seats through a 2 mm panel
    "U4": (W, 42.0, RIGHT, 0.0),    # ESP32 module, antenna end on the right edge
}

# ref: (x, y, rotation) - centre positions
FIXED = {
    "U2": (20.0, 56.0, 0), "U3": (52.0, 56.0, 0),   # eFuses behind OUT A / OUT B
    "U8": (75.0, 63.0, 0),                          # RS-232, between the XLRs it serves
    "U1": (30.0, 26.0, 0), "L1": (40.0, 26.0, 0),   # 3V3 buck beside DC in
    "U5": (60.0, 38.0, 0),                          # W5500 behind the RJ45
    "U6": (86.0, 14.0, 0),                          # USB ESD, behind the USB-C
    # NFC coil in the rear-right corner, terminals facing the tag.
    # (Below the ESP32 its keep-out blocked every route from the module's
    # bottom row to the RS-232 driver and the front LEDs.)
    "AE1": (115.5, 14.5, 0),
    "U7": (96.0, 18.0, 0),
    # Front-panel LEDs (light pipes): each output's pair in the gap beside its XLR.
    "D5": (37.85, 86.5, 90), "D6": (37.85, 83.0, 90),    # OUT A fault / powered
    "D7": (69.85, 86.5, 90), "D8": (69.85, 83.0, 90),    # OUT B fault / powered
    "D9": (114.0, 87.5, 0), "D10": (119.0, 87.5, 0), "D11": (124.0, 87.5, 0),  # status, net, power
}

HINTS = {
    "C17": "U4.2", "C18": "U4.2", "C19": "U4.3", "R24": "U4.3", "SW1": "U4.3",
    "R25": "U4.27", "SW2": "U4.27", "J2": "U4.37", "TP1": "U4.34", "TP2": "U4.35",
    "R1": "U4.39", "R2": "U4.39", "C7": "U4.39",      # VIN sense next to the ADC pin
    "FB1": "U5.4", "C21": "U5.4", "C22": "U5.4", "C23": "U5.11", "C24": "U5.17",
    "C25": "U5.21", "C26": "U5.28",
    "C37": "U7.8",
    "C42": "U8.16",
    "D2": "U1.3", "D3": "U1.3", "D4": "U1.3", "C2": "U1.3", "C3": "U1.3", "C4": "U1.6",
    "C5": "L1.2", "C6": "L1.2",
    "D1": "J1.1", "C1": "J1.1", "R3": "J1.2", "C8": "J1.2",
    "C11": "U2.1", "C12": "U2.15", "C15": "U3.1", "C16": "U3.15",
    # Straight off the TPS26600's 0.65 mm-pitch signal pins: placed by their
    # RTN end too, they landed above the chip and the router couldn't get in.
    "R7": "U2.11", "C9": "U2.12", "R8": "U2.10", "R17": "U3.11", "C13": "U3.12", "R18": "U3.10",
    "C35": "J4.A4",
    "D12": "J5.3", "D13": "J6.3", "D14": "J7.3", "D15": "J5.2", "D16": "J6.2",
    "R26": "SW3.1", "C20": "SW3.1",
}

XLR_GENDERS = {
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal": "Jack_XLR_Neutrik_NC3MAH_Horizontal",
    "Jack_XLR_Neutrik_NC3MAH_Horizontal": "Jack_XLR_Neutrik_NC3FAH2_Horizontal",
}

UBIQUITOUS = {"GND", "+3V3", "+VDC", "Earth", "VBUS", "/Ethernet/3V3A"}
CLEAR = 0.25        # courtyard-to-courtyard, mm
EDGE_KEEP = 0.6     # courtyard to board edge, mm
STEP = 0.5
MAX_R = 40.0


def plan_sheets():
    plan = json.load(open(os.path.join(L.REV, "plan.json"), encoding="utf-8"))
    return {p["ref"]: p["sheet"] for p in plan["parts"]}


def pad_xy(p):
    return L.board_xy(p.GetPosition())


class Placer:
    def __init__(self, board):
        self.b = board
        self.fps = {f.GetReference(): f for f in board.GetFootprints()}
        self.sheet = plan_sheets()
        self.placed = {}          # ref -> (bbox, poly)
        self.inside = L.rect_poly(EDGE_KEEP, EDGE_KEEP, W - EDGE_KEEP, H - EDGE_KEEP)

    # ------------------------------------------------------------ geometry
    def footprint_shape(self, f):
        poly = L.courtyard(f, CLEAR / 2)
        return poly.BBox(), poly

    def commit(self, ref):
        self.placed[ref] = self.footprint_shape(self.fps[ref])

    def collides(self, ref, edge=True):
        f = self.fps[ref]
        bb, poly = self.footprint_shape(f)
        for other, (obb, opoly) in self.placed.items():
            if other != ref and bb.Intersects(obb) and L.overlaps(poly, opoly):
                return True
        if not edge:
            return False
        outside = pcbnew.SHAPE_POLY_SET(poly)
        outside.BooleanSubtract(self.inside)
        return outside.OutlineCount() > 0 and outside.Area() > 1e3

    # ------------------------------------------------------------ targets
    def targets(self, ref):
        """[(net name, x, y)] of pads this part should sit near."""
        hint = HINTS.get(ref)
        if hint:
            r, pin = hint.split(".")
            if r in self.placed:
                for p in self.fps[r].Pads():
                    if p.GetNumber() == pin:
                        x, y = pad_xy(p)
                        return [(p.GetNetname(), x, y)]
            return []
        mine = {p.GetNetname() for p in self.fps[ref].Pads() if p.GetNetname()}
        mine -= UBIQUITOUS
        out = []
        for r in self.placed:
            if self.sheet.get(r) != self.sheet.get(ref):
                continue
            for p in self.fps[r].Pads():
                if p.GetNetname() in mine:
                    x, y = pad_xy(p)
                    out.append((p.GetNetname(), x, y))
        return out

    def cost(self, ref, targets):
        """Sum, over this part's pads, of the distance to the nearest target
        pad on the same net (or to the target centroid for rail pads)."""
        cx = sum(t[1] for t in targets) / len(targets)
        cy = sum(t[2] for t in targets) / len(targets)
        total = 0.0
        for p in self.fps[ref].Pads():
            x, y = pad_xy(p)
            same = [(tx, ty) for n, tx, ty in targets if n == p.GetNetname()]
            if same:
                total += min(math.hypot(x - tx, y - ty) for tx, ty in same)
            else:
                total += 0.3 * math.hypot(x - cx, y - cy)
        return total

    def place_near(self, ref, targets):
        f = self.fps[ref]
        cx = sum(t[1] for t in targets) / len(targets)
        cy = sum(t[2] for t in targets) / len(targets)
        r = 0.0
        while r <= MAX_R:
            n = max(1, int(2 * math.pi * r / STEP))
            best = None
            for k in range(n):
                a = 2 * math.pi * k / n
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                for rot in (0, 90, 180, 270):
                    f.SetOrientationDegrees(rot)
                    f.SetPosition(L.at(x, y))
                    if self.collides(ref):
                        continue
                    c = self.cost(ref, targets)
                    if best is None or c < best[0]:
                        best = (c, x, y, rot)
            if best:
                _, x, y, rot = best
                f.SetOrientationDegrees(rot)
                f.SetPosition(L.at(round(x / 0.05) * 0.05, round(y / 0.05) * 0.05))
                self.commit(ref)
                return True
            r += STEP
        return False

    # ------------------------------------------------------------ passes
    def reserve_other_gender(self, ref, x, y, facing, over):
        """An XLR reserves the room BOTH genders need at its datum, so no part
        is ever placed where the swap would put the other one."""
        name = self.fps[ref].GetFPID().GetLibItemName().wx_str()
        other = XLR_GENDERS.get(name)
        if not other:
            return
        alt = pcbnew.FootprintLoad(L.STOCK + "/Connector_Audio.pretty", other)
        L.place_by_datum(alt, x, y, facing, over)
        bb, poly = self.placed[ref]
        both = pcbnew.SHAPE_POLY_SET(poly)
        both.BooleanAdd(L.courtyard(alt, CLEAR / 2))
        self.placed[ref] = (both.BBox(), both)

    def anchors(self):
        for ref, (x, y, facing, over) in EDGE.items():
            L.place_by_datum(self.fps[ref], x, y, facing, over)
            self.commit(ref)
            self.reserve_other_gender(ref, x, y, facing, over)
        for ref, (x, y, rot) in FIXED.items():
            f = self.fps[ref]
            f.SetOrientationDegrees(rot)
            f.SetPosition(L.at(x, y))
            self.commit(ref)
        for ref in ("H1", "H2", "H3", "H4"):
            if ref in self.fps:
                self.commit(ref)
        # Edge connectors hang past the board edge on purpose: check overlaps only.
        clashes = [r for r in self.placed if self.collides(r, edge=False)]
        if clashes:
            print("WARNING anchor courtyards overlap:", ", ".join(sorted(clashes)))

    def rest(self):
        todo = [r for r in self.fps if r not in self.placed]
        failed = []
        while todo:
            scored = [(len(self.targets(r)), r) for r in todo]
            scored.sort(key=lambda s: (-s[0], s[1]))
            n, ref = scored[0]
            if n == 0:
                # Nothing on its sheet placed yet that it connects to: fall back
                # to whatever placed part it shares any net with.
                mine = {p.GetNetname() for p in self.fps[ref].Pads()} - {""}
                t = [(p.GetNetname(), *pad_xy(p)) for r in self.placed
                     for p in self.fps[r].Pads() if p.GetNetname() in mine - {"GND"}]
                if not t:
                    t = [("", W / 2, H / 2)]
            else:
                t = self.targets(ref)
            if not self.place_near(ref, t):
                failed.append(ref)
            todo.remove(ref)
        return failed


def main():
    b = L.load()
    pl = Placer(b)
    pl.anchors()
    failed = pl.rest()
    board_setup.nfc_keepout(b)
    L.save(b)
    print(f"placed {len(pl.placed)} footprints" + (f"; COULD NOT PLACE {failed}" if failed else ""))


if __name__ == "__main__":
    main()
    # Leave without Python's teardown: pcbnew segfaults destroying objects it
    # took ownership of (zone outlines). Everything is saved by now.
    sys.stdout.flush()
    os._exit(0)
