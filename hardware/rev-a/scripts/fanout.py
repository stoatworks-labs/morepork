"""
Fan out the plane nets before routing: every SMD pad on GND or +3V3 gets a
short stub to a via beside it, so it reaches the In1 (GND) or In2 (+3V3) plane
directly instead of being one more net for Freerouting to thread across the
outer layers. route.py calls fanout() between stripping the old routing and
exporting the DSN; the stubs and vias are locked, so Freerouting keeps them.

The ESP32 module's centre ground pad (U4 pad 41) can't be reached from its
edge: it gets vias inside the pad, tented (Espressif's own layouts do this).
THT pads reach the planes through their barrels and need nothing.
"""
import math

import pcbnew

import layout_lib as L

MM = L.MM
PLANE_NETS = {"GND", "+3V3"}
VIA_D, VIA_DRILL = 0.6, 0.3
STUB_W = 0.2         # fits out of a 0.5 mm-pitch pin
CLEAR = 0.15         # stub copper to other-net copper, mm (the Default class)
VIA_CLEAR = 0.2      # via copper to other-net pads: the Power class wants 0.2
VIA_GAP = 0.25       # via to via, mm
SKIP = {"H1", "H2", "H3", "H4"}


def _boxes(board):
    """(net code, left, top, right, bottom) in mm for every pad's copper."""
    out = []
    for p in board.GetPads():
        bb = p.GetBoundingBox()
        out.append((p.GetNetCode(), TO(bb.GetLeft()), TO(bb.GetTop()),
                    TO(bb.GetRight()), TO(bb.GetBottom())))
    return out


def TO(v):
    return pcbnew.ToMM(v)


def _keepouts(board):
    """Board rule areas and the ones footprints carry (the ESP32's antenna
    keep-out lives inside its footprint)."""
    zones = list(board.Zones())
    for f in board.GetFootprints():
        zones.extend(f.Zones())
    return [z for z in zones if z.GetIsRuleArea() and z.GetDoNotAllowVias()]


def _seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


STUBS = []           # (net code, x0, y0, x1, y1) of the stubs placed so far


def _clear(x, y, net, pads, vias, keepouts, board_poly):
    r = VIA_D / 2
    for code, x0, y0, x1, y1 in STUBS:
        if code != net and _seg_dist(x, y, x0, y0, x1, y1) < r + STUB_W / 2 + CLEAR:
            return False
    if not board_poly.Contains(pcbnew.VECTOR2I(MM(x), MM(y))):
        return False
    for code, l, t, rr, b in pads:
        if code == net:
            continue
        dx = max(l - x, 0, x - rr)
        dy = max(t - y, 0, y - b)
        if math.hypot(dx, dy) < r + VIA_CLEAR:
            return False
    for _, vx, vy in vias:
        if math.hypot(vx - x, vy - y) < VIA_D + VIA_GAP:
            return False
    pt = pcbnew.VECTOR2I(MM(x), MM(y))
    for z in keepouts:
        # The via's whole copper must stay out, not just its centre.
        if z.Outline().Contains(pt) or z.Outline().Collide(pt, MM(r + 0.05)):
            return False
    return True


def _stub_clear(x0, y0, x1, y1, net, pads, vias=()):
    """The stub from the pad to its via keeps CLEAR from other nets' pads, and
    from the other nets' stubs and vias already placed."""
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        y = y0 + (y1 - y0) * i / n
        for code, sx0, sy0, sx1, sy1 in STUBS:
            if code != net and _seg_dist(x, y, sx0, sy0, sx1, sy1) < STUB_W + CLEAR:
                return False
        for vnet, vx, vy in vias:
            if vnet != net and math.hypot(vx - x, vy - y) < VIA_D / 2 + STUB_W / 2 + CLEAR:
                return False
        for code, l, t, r, b in pads:
            if code == net:
                continue
            if math.hypot(max(l - x, 0, x - r), max(t - y, 0, y - b)) < STUB_W / 2 + CLEAR:
                return False
    return True


def _add_via(board, net, x, y, vias):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetWidth(MM(VIA_D))
    v.SetDrill(MM(VIA_DRILL))
    v.SetNet(net)
    v.SetIsFree(True)        # keeps the net we gave it (Cuckoo's via trap)
    v.SetLocked(True)
    board.Add(v)
    vias.append((net.GetNetCode(), x, y))


def _add_stub(board, net, layer, x0, y0, x1, y1):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
    t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    t.SetWidth(MM(STUB_W))
    t.SetLayer(layer)
    t.SetNet(net)
    t.SetLocked(True)
    board.Add(t)
    STUBS.append((net.GetNetCode(), x0, y0, x1, y1))


def decouple_stubs(board, hints, pads, vias):
    """Tie each decoupling cap straight to the IC pin it was placed for
    (place.HINTS: "C26": "U5.28" and so on), when the straight line is clear.
    Deterministic, short, and it means a plane pin with no room for a via of
    its own still reaches the plane through its cap's."""
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    n = 0
    for cref, target in hints.items():
        if not cref.startswith("C") or cref not in fps:
            continue
        iref, pin = target.split(".")
        ip = next((p for p in fps[iref].Pads() if p.GetNumber() == pin), None) if iref in fps else None
        if ip is None:
            continue
        cp = next((p for p in fps[cref].Pads() if p.GetNetCode() == ip.GetNetCode()), None)
        if cp is None:
            continue
        x0, y0 = TO(ip.GetPosition().x), TO(ip.GetPosition().y)
        x1, y1 = TO(cp.GetPosition().x), TO(cp.GetPosition().y)
        if _stub_clear(x0, y0, x1, y1, ip.GetNetCode(), pads, vias):
            _add_stub(board, ip.GetNet(), pcbnew.F_Cu, x0, y0, x1, y1)
            n += 1
    return n


def fanout(board, hints=None):
    pads = _boxes(board)
    vias = []
    keepouts = _keepouts(board)
    edge = L.rect_poly(0.8, 0.8, L.W - 0.8, L.H - 0.8)
    board_poly = pcbnew.SHAPE_POLY_SET(edge)
    done, missed = 0, []
    if hints:
        decouple_stubs(board, hints, pads, vias)

    # Ground first: at 0.5 mm pitch two neighbouring plane pins can't both have
    # an inward via (W5500 pins 28, 29). A ground pin has nowhere else to go,
    # while a 3V3 pin has its decoupling cap beside it, already fanned out.
    order = [(f, p) for f in board.GetFootprints() if f.GetReference() not in SKIP
             for p in f.Pads()
             if p.GetNetname() in PLANE_NETS and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    order.sort(key=lambda fp: fp[1].GetNetname() != "GND")
    for f, p in order:
        ref = f.GetReference()
        net = p.GetNet()
        # Absolute page mm throughout, like the pad boxes and the outline.
        px, py = TO(p.GetPosition().x), TO(p.GetPosition().y)
        bb = p.GetBoundingBox()
        hw, hh = TO(bb.GetWidth()) / 2, TO(bb.GetHeight()) / 2
        if ref == "U4" and p.GetNumber() == "41":
            # Inside the centre pad, tented: only the grid points clear of
            # the module's own edge pins.
            if _clear(px, py, -1, [], vias, [], board_poly):
                _add_via(board, net, px, py, vias)
                done += 1
            continue
        layer = p.GetLayer() if p.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu) else pcbnew.F_Cu
        # Try the eight directions, nearest first: out of the pad's short
        # sides, then its long sides, then the corners.
        placed = False
        for step in (0.0, 0.4, 0.8, 1.2, 1.6, 2.0, 2.5):    # far enough to reach under a QFP
            for ang in (0, 180, 90, 270, 45, 135, 225, 315):
                a = math.radians(ang)
                reach = abs(math.cos(a)) * hw + abs(math.sin(a)) * hh
                d = reach + VIA_D / 2 + 0.15 + step
                vx, vy = px + d * math.cos(a), py + d * math.sin(a)
                if (_clear(vx, vy, p.GetNetCode(), pads, vias, keepouts, board_poly)
                        and _stub_clear(px, py, vx, vy, p.GetNetCode(), pads, vias)):
                    _add_via(board, net, vx, vy, vias)
                    _add_stub(board, net, layer, px, py, vx, vy)
                    placed = True
                    break
            if placed:
                break
        if not placed:
            # No room for a via of its own: share the nearest same-net via
            # already placed (a decoupling cap's, a neighbour pin's) through a
            # clear stub.
            same = [(vx, vy) for vn, vx, vy in vias if vn == p.GetNetCode()]
            same += [((l + r) / 2, (t + b) / 2) for code, l, t, r, b in pads
                     if code == p.GetNetCode() and not (l <= px <= r and t <= py <= b)]
            near = sorted((math.hypot(vx - px, vy - py), vx, vy) for vx, vy in same)
            for dist, vx, vy in near:
                if dist > 6.0:
                    break
                if _stub_clear(px, py, vx, vy, p.GetNetCode(), pads, vias):
                    _add_stub(board, net, layer, px, py, vx, vy)
                    placed = True
                    break
        if placed:
            done += 1
        else:
            missed.append(f"{ref}.{p.GetNumber()}")
    return done, missed
