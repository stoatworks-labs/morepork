"""
Helpers for the hand pass on the frozen Rev A board (README, "Hand pass").
Coordinates are board mm, origin at the board's top-left corner, like
layout_lib. Everything these scripts add is locked, so a Freerouting run
afterwards keeps it, and so does a careless drag in the GUI.

The pcbnew trap from layout_lib still applies: after any Remove() the process
loses its type registry, so removal happens in a separate Python (strip()).
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import pcbnew  # noqa: E402

import layout_lib as L  # noqa: E402

MM = L.MM


def offset(points, d):
    """The polyline `points` moved sideways by d (positive: to the right of the
    direction of travel, y pointing down), with mitred corners, so a pair drawn
    as offset(c, +g) and offset(c, -g) keeps its gap through every bend."""
    def normal(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        return -dy / n, dx / n
    out = []
    for i, p in enumerate(points):
        if i == 0:
            nx, ny = normal(points[0], points[1])
        elif i == len(points) - 1:
            nx, ny = normal(points[-2], points[-1])
        else:
            n0, n1 = normal(points[i - 1], p), normal(p, points[i + 1])
            k = 1 + n0[0] * n1[0] + n0[1] * n1[1]
            nx, ny = (n0[0] + n1[0]) / k, (n0[1] + n1[1]) / k
        out.append((p[0] + d * nx, p[1] + d * ny))
    return out


def length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def track(b, net, pts, width, layer=pcbnew.F_Cu):
    n = b.FindNet(net)
    if n is None:
        sys.exit(f"no net {net}")
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(L.at(x0, y0))
        t.SetEnd(L.at(x1, y1))
        t.SetWidth(MM(width))
        t.SetLayer(layer)
        t.SetNet(n)
        t.SetLocked(True)
        b.Add(t)


def via(b, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(L.at(x, y))
    v.SetWidth(MM(d))
    v.SetDrill(MM(drill))
    v.SetNet(b.FindNet(net))
    v.SetIsFree(True)            # keeps the net we gave it (Cuckoo's via trap)
    v.SetLocked(True)
    b.Add(v)


def footprints(b):
    return {f.GetReference(): f for f in b.GetFootprints()}


def pad(f, number):
    return next(p for p in f.Pads() if p.GetNumber() == number)


def pad_xy(f, number):
    return L.board_xy(pad(f, number).GetPosition())


def place(b, ref, x, y, net_north=None, rot=None):
    """Put a two-pad part at (x, y), upright, with the pad on `net_north` at
    the top (0603: orientation 90 puts pad 1 at the bottom), or at `rot`."""
    f = footprints(b)[ref]
    if rot is None:
        p1 = pad(f, "1").GetNetname()
        rot = -90 if p1 == net_north else 90
    f.SetOrientationDegrees(rot)
    f.SetPosition(L.at(x, y))
    f.SetLocked(True)
    return f


def set_netclass(b, name, track_w, clearance, via_d, via_drill, nets, dp_w=None, dp_gap=None):
    """Make (or remake) net class `name` and give it `nets`, taking them out of
    any class they were in. A net matched by two classes' patterns gets a
    composite class ("Fine,USB90") with each value from whichever wins, so the
    old assignment has to go. The SWIG wrapper can't read the assignments
    back, so they come from the project file (read only) and are re-made
    through the API, in order, without the ones being replaced."""
    ns = b.GetDesignSettings().m_NetSettings
    nc = pcbnew.NETCLASS(name)
    nc.SetTrackWidth(MM(track_w))
    nc.SetClearance(MM(clearance))
    nc.SetViaDiameter(MM(via_d))
    nc.SetViaDrill(MM(via_drill))
    if dp_w:
        nc.SetDiffPairWidth(MM(dp_w))
        nc.SetDiffPairGap(MM(dp_gap))
    ns.SetNetclass(name, nc)
    with open(L.BOARD.replace(".kicad_pcb", ".kicad_pro"), encoding="utf-8") as f:
        old = json.load(f)["net_settings"].get("netclass_patterns", [])
    ns.ClearNetclassPatternAssignments()
    for a in old:
        if a["pattern"] not in nets:
            ns.SetNetclassPatternAssignment(a["pattern"], a["netclass"])
    for net in nets:
        ns.SetNetclassPatternAssignment(net, name)
    ns.RecomputeEffectiveNetclasses()
    b.SynchronizeNetsAndNetClasses(True)


_STRIP = r"""
import json, math, sys, os
import layout_lib as L, pcbnew
a = json.loads(sys.argv[1])
b = L.load()
T = pcbnew.ToMM
def xy(v): return T(v.x) - L.OX, T(v.y) - L.OY
def near(p, q, r): return math.hypot(p[0] - q[0], p[1] - q[1]) <= r
def in_box(p, box, m=0.0):
    return box[0] - m <= p[0] <= box[2] + m and box[1] - m <= p[1] <= box[3] + m
def seg_hits(p, q, box, m):
    # Sample the segment: boxes are a few mm, tracks are short.
    k = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.05))
    return any(in_box((p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k), box, m)
               for i in range(k + 1))
def same(p, q): return abs(p[0] - q[0]) < 0.01 and abs(p[1] - q[1]) < 0.01
gone = set()
tracks = list(b.GetTracks())
for t in tracks:
    n = t.GetNetname()
    for g in a["segments"]:
        if g[0] != n:
            continue
        if len(g) == 3 and t.GetClass() == "PCB_VIA" and same(xy(t.GetPosition()), g[1:]):
            gone.add(t.m_Uuid.AsString())
        elif len(g) == 5 and t.GetClass() == "PCB_TRACK":
            e = (xy(t.GetStart()), xy(t.GetEnd()))
            if (same(e[0], g[1:3]) and same(e[1], g[3:5])) or (same(e[1], g[1:3]) and same(e[0], g[3:5])):
                gone.add(t.m_Uuid.AsString())
for t in tracks:
    n = t.GetNetname()
    if n in a["nets"]:
        gone.add(t.m_Uuid.AsString()); continue
    boxed = a["boxes"] and n not in a["box_keep"] and (not a["box_only"] or n in a["box_only"])
    if t.GetClass() == "PCB_TRACK":
        ends = (xy(t.GetStart()), xy(t.GetEnd()))
        m = T(t.GetWidth()) / 2
        front = t.GetLayer() == pcbnew.F_Cu
        if boxed and any(seg_hits(ends[0], ends[1], bx, m) for bx in a["boxes"]
                         if front or bx[4] == "all"):
            gone.add(t.m_Uuid.AsString())
        if any(near(e, q, a["r"]) for e in ends for q in a["points"]):
            gone.add(t.m_Uuid.AsString())
    else:
        p = xy(t.GetPosition())
        if boxed and any(in_box(p, bx, T(t.GetWidth()) / 2) for bx in a["boxes"]):
            gone.add(t.m_Uuid.AsString())
# Vias left with no track: the fanout vias of the stubs just removed.
kept = [t for t in tracks if t.m_Uuid.AsString() not in gone and t.GetClass() == "PCB_TRACK"]
for v in tracks:
    if v.GetClass() != "PCB_VIA" or v.m_Uuid.AsString() in gone:
        continue
    p = xy(v.GetPosition())
    if not any(near(p, q, 3.0) for q in a["points"]):
        continue
    if not any(near(p, xy(t.GetStart()), 0.01) or near(p, xy(t.GetEnd()), 0.01) for t in kept):
        gone.add(v.m_Uuid.AsString())
n = 0
for t in tracks:
    if t.m_Uuid.AsString() in gone:
        b.Remove(t); n += 1
L.save(b)
print(n); sys.stdout.flush(); os._exit(0)
"""


def strip(nets=(), points=(), r=0.3, boxes=(), box_keep=(), box_only=(), segments=()):
    """Remove, in a separate Python: every track and via on `nets`; every
    track with an end within r of one of `points` (the old pads of parts that
    move), and the vias that leaves with nothing attached; and every track or
    via that touches one of `boxes` (x0, y0, x1, y1, "F" or "all": the box
    clears F.Cu tracks only, or tracks on every layer), whatever its net,
    unless the net is in `box_keep` (or, given `box_only`, not in that); and
    the `segments` named exactly: (net, x0, y0, x1, y1) for a track, (net,
    x, y) for a via. Returns the count."""
    arg = json.dumps(dict(nets=list(nets), points=[list(p) for p in points], r=r,
                          boxes=[list(x) for x in boxes], box_keep=list(box_keep),
                          box_only=list(box_only), segments=[list(g) for g in segments]))
    res = subprocess.run([sys.executable, "-c", _STRIP, arg], cwd=os.path.dirname(HERE),
                         capture_output=True, text=True)
    lines = [l for l in res.stdout.splitlines() if l.strip().isdigit()]
    if res.returncode or not lines:
        sys.exit(f"strip failed:\n{res.stdout}\n{res.stderr}")
    return int(lines[-1])


PAIR_CLASSES = ("Eth100", "USB90")


def pour_gap(b, names=("GND top", "GND bottom")):
    """The closest the filled outer pours come to an impedance-controlled
    track's edge, mm: the pairs' 0.5 mm rule, measured."""
    pair = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"
            and any(c in t.GetNet().GetNetClassName().split(",") for c in PAIR_CLASSES)]
    worst = None
    for z in b.Zones():
        if z.GetZoneName() not in names:
            continue
        fill = z.GetFilledPolysList(z.GetLayer())
        for t in pair:
            if t.GetLayer() != z.GetLayer():
                continue
            s, e = t.GetStart(), t.GetEnd()
            k = max(2, int(pcbnew.ToMM(t.GetLength()) / 0.05))
            for i in range(k + 1):
                p = pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * i / k), int(s.y + (e.y - s.y) * i / k))
                d = 0.0 if fill.Contains(p) else pcbnew.ToMM(int(math.sqrt(fill.SquaredDistance(p))))
                d -= pcbnew.ToMM(t.GetWidth()) / 2
                worst = d if worst is None else min(worst, d)
    return worst


def pour_gap_isolated():
    """pour_gap() in a fresh Python: a process that has removed anything (the
    pours, say) can't read the board back."""
    r = subprocess.run([sys.executable, "-c", "import hand_lib as H, sys, os\n"
                        "print('GAP', H.pour_gap(H.L.load())); sys.stdout.flush(); os._exit(0)"],
                       cwd=HERE, capture_output=True, text=True)
    g = [l.split()[1] for l in r.stdout.splitlines() if l.startswith("GAP ")]
    return float(g[-1]) if g and g[-1] != "None" else None


def done():
    sys.stdout.flush()
    os._exit(0)
