"""Fit checks for the Morepork case against the populated board.

    python -I check.py

Exports every part in the board's frame (OpenSCAD) and the populated board (kicad-cli) into
build/, then checks the case against every part on the board: what touches, what is inside,
how much room is left, whether each part can go on the way the README says, where the plugs
go, and that the exported STLs and the 3MF are the same solids lying flat. Draws six sections
and a plan into check_sections.png. Exits non-zero if a check fails.

kicad-cli has no model for the XLRs, the RJ45, the DC jack, USB-C and a few small parts; they
are stood in for by boxes from their drawings (board_rev_a.scad), so what is checked against
them is only as good as those numbers.

Needs OpenSCAD 2021, KiCad 10's kicad-cli, and numpy, scipy, trimesh, manifold3d, rtree, networkx,
shapely and matplotlib.
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SCAD = HERE / "morepork_case.scad"
BOARD_SCAD = HERE / "board_rev_a.scad"
BOARD = BOARD_SCAD.read_text()
CASE = SCAD.read_text()
PCB = HERE.parent / "rev-a" / "countdown-driver.kicad_pcb"
OPENSCAD = "openscad"
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
DENSITY = 1.14  # g/cm³, Bambu's PA6-GF profile
PIPE_DENSITY = 1.27  # g/cm³, PETG
SCREW_LEN = 10  # M3 x 10 from underneath
INSERT_LEN = 5.7  # M3 heat-set insert [?]
XLR_SCREW = (2.9, 8.0)  # Neutrik A-SCREW-1-8: 2.9 mm self-tapper, 8 mm long
XLR_HEAD = 5.6  # its pan head [?]
TACT_TRAVEL = 0.25  # TL3342 [?]

FAILS = []


def value(text, name):
    m = re.search(rf"^{name}\s*=\s*(.*?);\s*(//.*)?$", text, re.M | re.S)
    return eval(m.group(1).replace("true", "True").replace("false", "False"))


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        FAILS.append(what)


b = {k: value(BOARD, k) for k in (
    "board", "board_t", "parts", "pins", "ports", "leds", "buttons", "holes", "nfc", "antenna",
    "sw3", "kicad_origin", "export_faces", "no_model", "xlr_axis_h", "xlr_nose", "xlr_flange",
    "xlr_ears", "xlr_body", "rj45_face", "usbc_face", "dc_face", "dc_socket")}
c = {k: value(CASE, k) for k in (
    "version", "edge_gap", "top_gap", "pin_gap", "hole_gap", "screw_gap", "port_gap",
    "plunger_gap", "pipe_gap", "btn_gap", "front_t", "rear_t", "usbc_mould", "dc_hole",
    "plastic_only", "insert_depth", "tap_depth", "head_depth", "btn_len", "btn_tip", "pipe_w")}
L, W = b["board"]
T = b["board_t"]
VER = c["version"]
PORT = {p[0]: p for p in b["ports"]}


# ------------------------------------------------------------------ build
def openscad(out, **defs):
    log = BUILD / "frame.log"
    if log.exists() and out.exists() and out.stat().st_mtime > max(SCAD.stat().st_mtime, BOARD_SCAD.stat().st_mtime):
        return log.read_text()
    args = [OPENSCAD, "-o", str(out)]
    for k, v in defs.items():
        args += ["-D", f'{k}="{v}"']
    r = subprocess.run(args + [str(SCAD)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr)
    log.write_text(r.stderr)
    return r.stderr


BUILD.mkdir(exist_ok=True)
NAMES = ["base", "lid", "front_panel", "rear_panel"]
log = ""
for p in NAMES:
    log = openscad(BUILD / f"{p}_fit.stl", part=p, pose="fit")
for l in b["leds"]:
    openscad(BUILD / f"pipe_{l[0]}_fit.stl", part="pipe", led_ref=l[0], pose="fit")
frame = dict(re.findall(r"(\w+)=([-\d.]+)", re.search(r'ECHO: "FRAME (.*)"', log).group(1)))
F = {k: float(v) for k, v in frame.items()}
Z_TOP, Z_BOT, Z_ROOF, Z_FLOOR = F["z_top"], F["z_bot"], F["z_roof"], F["z_floor"]
Y_FP, Y_RP = -c["front_t"], W + c["rear_t"]
print(re.search(r'ECHO: "(CASE .*)"', log).group(1))

parts_stl = BUILD / "board_parts.stl"
if not parts_stl.exists() or parts_stl.stat().st_mtime < PCB.stat().st_mtime:
    subprocess.run([KICAD_CLI, "pcb", "export", "stl", "-f", "--no-board-body", "-o", str(parts_stl),
                    str(PCB)], check=True, capture_output=True)

load = lambda p: trimesh.load(p, force="mesh")
case = {p.replace("_", " "): load(BUILD / f"{p}_fit.stl") for p in NAMES}
pipes = {l[0]: load(BUILD / f"pipe_{l[0]}_fit.stl") for l in b["leds"]}
case.update({f"{r} pipe": m for r, m in pipes.items()})
base, lid, front, rear = (case[n] for n in ("base", "lid", "front panel", "rear panel"))

# The board's parts, moved into the case frame: kicad-cli draws the board 1.68 thick, so
# top-side geometry is moved to sit on a board_t board, underside geometry to Z = 0.
ft, fb = b["export_faces"]
tris = trimesh.load(parts_stl, force="mesh", process=False).triangles.copy()
tris[:, :, 0] -= b["kicad_origin"][0]
tris[:, :, 1] += b["kicad_origin"][1]
top = tris[:, :, 2].mean(1) > (ft + fb) / 2
tris[:, :, 2] += np.where(top, T - ft, -fb)[:, None]
comp = trimesh.Trimesh(tris.reshape(-1, 3), np.arange(3 * len(tris)).reshape(-1, 3), process=False)
comp.export(BUILD / "board_parts_moved.stl")


def owner_refs(pts, top_side, reach=0.3):
    """The ref of the courtyard each point falls in (nearest within `reach`, the smallest
    courtyard if it is in several), on its side if one is there."""
    refs = np.full(len(pts), "?", dtype=object)
    order = sorted(b["parts"], key=lambda p: (p[2][2] - p[2][0]) * (p[2][3] - p[2][1]))
    for same in (True, False):
        best = np.full(len(pts), reach)
        for ref, side, (x0, y0, x1, y1), h in order:
            d = np.maximum.reduce([x0 - pts[:, 0], pts[:, 0] - x1, y0 - pts[:, 1], pts[:, 1] - y1,
                                   np.zeros(len(pts))])
            m = (refs == "?") & (d < best - 1e-9) & ((top_side == (side == "F")) == same)
            refs[m], best[m] = ref, d[m]
    return refs


def boxmesh(x0, y0, z0, x1, y1, z1):
    m = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
    m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return m


def cyl_y(x, z, d, y0, y1, n=96):
    m = trimesh.creation.cylinder(radius=d / 2, height=y1 - y0, sections=n)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    m.apply_translation([x, (y0 + y1) / 2, z])
    return m


def to_manifold(m):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                               tri_verts=np.asarray(m.faces, np.uint32)))


def from_manifold(x):
    mm = x.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts))


def overlap(a, b_):
    return (to_manifold(a) ^ to_manifold(b_)).volume()


def plane_mask(m, axis, at, uv):
    """Which of the 2D points uv lie in m's section on the plane axis = at: (x, y) for a Z
    plane, (x, z) for a Y plane. Cheaper than m.contains() for a big grid."""
    import shapely
    from shapely.ops import unary_union
    if axis == "Z":
        normal, to2d = [0, 0, 1], np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -at], [0, 0, 0, 1.0]])
    else:
        normal, to2d = [0, 1, 0], np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, at], [0, 0, 0, 1.0]])
    origin = [0, 0, at] if axis == "Z" else [0, at, 0]
    sec = m.section(plane_origin=origin, plane_normal=normal)
    if sec is None:
        return np.zeros(len(uv), bool)
    flat, _ = sec.to_2D(to_2D=to2d)
    area = unary_union(list(flat.polygons_full))
    return shapely.contains_xy(area, uv[:, 0], uv[:, 1])


# Stand-ins for the parts kicad-cli has no model for. Panel connectors from their drawings:
# an XLR is its flange's outline from the flange face back to the end of the longer (female)
# housing, plus its nose; the rear ones are their face carried back to the courtyard's end.
proxies = {}
for ref, side, (x0, y0, x1, y1), h in b["parts"]:
    if ref not in b["no_model"] or h <= 0:
        continue
    kind = PORT[ref][1] if ref in PORT else None
    if kind == "xlr":
        X, fl = PORT[ref][3], b["xlr_flange"]
        body = boxmesh(X - fl[0], 0, T, X + fl[1], max(b["xlr_body"]), T + fl[0] + fl[1])
        nose = cyl_y(X, T + b["xlr_axis_h"], b["xlr_nose"][0], -b["xlr_nose"][1], 0.5)
        proxies[ref] = from_manifold(to_manifold(body) + to_manifold(nose))
    elif kind in ("rj45", "dc", "usbc"):
        w, hh = {"rj45": b["rj45_face"], "dc": b["dc_face"], "usbc": b["usbc_face"]}[kind]
        X = PORT[ref][3]
        proxies[ref] = boxmesh(X - w / 2, y0, T, X + w / 2, W + PORT[ref][4], T + hh)
    else:
        proxies[ref] = boxmesh(x0, y0, T, x1, y1, T + h) if side == "F" else boxmesh(x0, y0, -h, x1, y1, 0)

trimesh.util.concatenate(list(proxies.values())).export(BUILD / "board_proxies.stl")  # for preview.scad

# Points on every part: vertices plus an even sampling of their surfaces.
samples, idx = trimesh.sample.sample_surface(comp, 400000, seed=1)
_, first_v = np.unique(np.round(comp.vertices, 4), axis=0, return_index=True)
pts = np.vstack([comp.vertices[first_v], samples])
top_side = np.concatenate([np.repeat(top, 3)[first_v], top[idx]])
refs = owner_refs(pts, top_side)
# SW3's plunger reaches 3 mm past its courtyard, out through the front panel
stray = refs == "?"
refs[stray] = owner_refs(pts[stray], top_side[stray], reach=4.0)
print("        points past their courtyard by 0.3-4 mm: " + (", ".join(sorted(set(refs[stray]))) or "none"))
for ref, m in proxies.items():
    s, _ = trimesh.sample.sample_surface(m, 30000, seed=1)
    s = np.vstack([s, m.vertices])
    pts = np.vstack([pts, s])
    refs = np.concatenate([refs, np.full(len(s), ref, dtype=object)])
unknown = sorted(set(map(tuple, np.round(pts[refs == "?"][:5], 1))))
check(not (refs == "?").any(), "every point of the board's parts belongs to a courtyard"
      + (f" (strays near {unknown})" if unknown else ""))


def surface_tree(m, n=800000):
    s, _ = trimesh.sample.sample_surface(m, n, seed=1)
    return cKDTree(np.vstack([s, m.vertices]))


def nearest(m, p, tree=None, keep=300):
    """Distance from points p to the surface of m: screened on samples, exact for the closest."""
    d, _ = (tree or surface_tree(m)).query(p)
    i = np.argsort(d)[:keep]
    d[i] = trimesh.proximity.closest_point(m, p[i])[1]
    return d


def inside(m, p, tree=None, touch=0.01):
    """Points of p inside m by more than `touch` (a part lying on a face is touching, not in)."""
    d, _ = (tree or surface_tree(m)).query(p, distance_upper_bound=3.0)
    near = np.flatnonzero(d < 0.6)
    res = np.zeros(len(p), bool)
    if len(near):
        con = near[m.contains(p[near])]
        if len(con):
            exact = trimesh.proximity.closest_point(m, p[con])[1]
            res[con[exact > touch]] = True
    return res


# ------------------------------------------------------------------ checks
print("\nSolids")
for name, m in case.items():
    dens = PIPE_DENSITY if "pipe" in name else DENSITY
    check(m.is_watertight and m.is_volume and len(m.split(only_watertight=False)) == 1,
          f"{name}: one closed solid, {m.volume / 1000:.2f} cm³, {m.volume / 1000 * dens:.1f} g")
for name, m in case.items():
    close = cKDTree(m.vertices).query_pairs(0.01)
    check(not close, f"{name}: no two vertices closer than 0.01 mm ({len(close)} pairs)")

print("\nAgainst the board's parts (the board itself is checked below)")
clear, trees = {}, {}
for name, m in case.items():
    trees[name] = tree = surface_tree(m, 200000 if "pipe" in name else 800000)
    bad = sorted(set(refs[inside(m, pts, tree)]))
    check(not bad, f"{name}: no part inside it" + (f" (inside: {', '.join(bad)})" if bad else ""))
    d, _ = tree.query(pts, distance_upper_bound=3.0)
    for r in set(refs[d < 3.0]):
        sel = np.flatnonzero((refs == r) & (d < 3.0))
        clear[(name, r)] = nearest(m, pts[sel], tree, keep=100).min()
for name in case:
    near = sorted(((v, r) for (n, r), v in clear.items() if n == name))[:6]
    if near:
        print(f"        closest to the {name}: " + ", ".join(f"{r} {v:.2f}" for v, r in near))
touching = sorted((n, r) for (n, r), v in clear.items() if v < 0.01)
print("        touching: " + (", ".join(f"{n}/{r}" for n, r in touching) or "nothing"))
flush = {p[0]: "front panel" if p[2] == "front" else "rear panel" for p in b["ports"] if p[4] == 0}
check(all(flush.get(r) == n for n, r in touching),
      "nothing touches the case but connectors whose faces are flush with the board edge, "
      "on their panel's inside face")
for name, m in proxies.items():
    for cname, cm in case.items():
        o = overlap(cm, m)
        if o > 0.001:
            check(False, f"{cname} overlaps the {name} stand-in by {o:.3f} mm³")

print("\nThe board")
xs, ys = np.meshgrid(np.arange(0.05, L, 0.1), np.arange(0.05, W, 0.1))
grid = np.c_[xs.ravel(), ys.ravel()]
cell = 0.1 * 0.1
press = plane_mask(lid, "Z", T + 0.02, grid)
held = plane_mask(base, "Z", -0.02, grid)
check(not plane_mask(lid, "Z", T - 0.02, grid).any() and not plane_mask(base, "Z", 0.02, grid).any(),
      "nothing of the lid or base inside the board")
for ref, (hx, hy), pad, drill in b["holes"]:
    r = np.hypot(grid[:, 0] - hx, grid[:, 1] - hy)
    top_a, bot_a = press[r < 4].sum() * cell, held[r < 4].sum() * cell
    check(top_a > 15 and bot_a > 15, f"{ref}: the lid's post presses {top_a:.0f} mm² of the top "
                                     f"and the base's boss holds {bot_a:.0f} mm² of the underside round it")
far = np.min([np.hypot(grid[:, 0] - h[1][0], grid[:, 1] - h[1][1]) for h in b["holes"]], 0) >= 4
check(not press[far].any() and not held[far].any(), "the case touches the board only round its four holes")
z = T / 2
edge = np.array([[x, 0, z] for x in np.arange(0, L, 0.2)] + [[x, W, z] for x in np.arange(0, L, 0.2)]
                + [[0, y, z] for y in np.arange(0, W, 0.2)] + [[L, y, z] for y in np.arange(0, W, 0.2)])
gaps = {n: nearest(case[n], edge).min() for n in ("base", "lid", "front panel", "rear panel")}
check(not any(case[n].contains(edge).any() for n in gaps) and min(gaps.values()) > 0.2,
      "the board's edges are clear: " + ", ".join(f"{n} {v:.2f}" for n, v in gaps.items()))

print("\nThe parts together")
names = list(case)
worst = max(((overlap(case[a], case[b_]), a, b_) for i, a in enumerate(names) for b_ in names[i + 1:]),
            key=lambda t: t[0])
check(worst[0] < 0.01, f"no two parts overlap when closed (most: {worst[1]} and {worst[2]}, {worst[0]:.4f} mm³)")


# Going together (README): the front panel goes onto the XLRs from the front and is screwed
# on, the rear panel onto the rear connectors, the pipes into the front panel; that lot goes
# into the base straight down, and the lid straight down onto it. Height maps of the base's
# highest and the lid's lowest material per 0.1 mm column.
ORG = np.array([F["x_lo"] - 9.0, F["y_lo"] - 2.0])
NX, NY = int((F["x_hi"] - F["x_lo"] + 18) / 0.1), int((F["y_hi"] - F["y_lo"] + 4) / 0.1)


def heightmap(m, lowest):
    hm = np.full((NX, NY), np.inf if lowest else -np.inf)
    for t in m.triangles:
        lo = np.floor((t[:, :2].min(0) - ORG) / 0.1).astype(int)
        hi = np.ceil((t[:, :2].max(0) - ORG) / 0.1).astype(int)
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1), indexing="ij")
        p = ORG + (np.c_[gx.ravel(), gy.ravel()] + 0.5) * 0.1
        a, b_, c_ = t
        den = (b_[1] - c_[1]) * (a[0] - c_[0]) + (c_[0] - b_[0]) * (a[1] - c_[1])
        if abs(den) < 1e-12:
            continue
        w1 = ((b_[1] - c_[1]) * (p[:, 0] - c_[0]) + (c_[0] - b_[0]) * (p[:, 1] - c_[1])) / den
        w2 = ((c_[1] - a[1]) * (p[:, 0] - c_[0]) + (a[0] - c_[0]) * (p[:, 1] - c_[1])) / den
        w3 = 1 - w1 - w2
        ok = (w1 >= -1e-9) & (w2 >= -1e-9) & (w3 >= -1e-9)
        zz = w1 * a[2] + w2 * b_[2] + w3 * c_[2]
        gxo, gyo, zz = gx.ravel()[ok], gy.ravel()[ok], zz[ok]
        keep = (gxo >= 0) & (gxo < NX) & (gyo >= 0) & (gyo < NY)
        (np.minimum if lowest else np.maximum).at(hm, (gxo[keep], gyo[keep]), zz[keep])
    return hm


def column(hm, p):
    i = np.clip(((p[:, :2] - ORG) / 0.1).astype(int), 0, np.array(hm.shape) - 1)
    return hm[i[:, 0], i[:, 1]]


def surface_pts(m, n):
    s, _ = trimesh.sample.sample_surface(m, n, seed=2)
    return np.vstack([s, m.vertices])


unit = [comp] + list(proxies.values()) + [front, rear] + list(pipes.values())
unit_pts = np.vstack([pts, np.c_[grid, np.zeros(len(grid))]]
                     + [surface_pts(m, 200000) for m in (front, rear)]
                     + [surface_pts(m, 5000) for m in pipes.values()])
hb, hl = heightmap(base, lowest=False), heightmap(lid, lowest=True)
over = column(hb, unit_pts) > unit_pts[:, 2] + 0.02
check(not over.any(), "the board, with both panels and the pipes on, goes into the base straight down"
      + (f" ({over.sum()} points under the base, e.g. {np.round(unit_pts[over][0], 2)})" if over.any() else ""))
base_pts = surface_pts(base, 600000)
in_way = column(hl, unit_pts) < unit_pts[:, 2] - 0.02
in_way_b = column(hl, base_pts) < base_pts[:, 2] - 0.02
check(not in_way.any() and not in_way_b.any(), "the lid goes on straight down: no lid below the board, "
      "its parts, the panels, the pipes or the base"
      + (f" ({in_way.sum()} + {in_way_b.sum()} points, e.g. "
         f"{np.round(np.vstack([unit_pts[in_way], base_pts[in_way_b]])[0], 2)})" if in_way.any() or in_way_b.any() else ""))


def sweep(m, direction, dist, others, step=0.25):
    """Slide m in from `dist` mm along `direction` to where it sits: anything of the board's
    parts or of `others` in its way at any step?"""
    hit = set()
    mm = to_manifold(m)
    box_lo, box_hi = m.bounds[0] - dist - 1, m.bounds[1] + dist + 1
    sel = np.all((pts > box_lo) & (pts < box_hi), axis=1)
    p, r = pts[sel], refs[sel]
    for s in np.arange(dist, -1e-9, -step):
        off = np.array(direction, float) * s
        moved = m.copy()
        moved.apply_translation(off)
        tree = surface_tree(moved, 100000)
        hit |= set(r[inside(moved, p, tree, touch=0.01)])
        mt = mm.translate(off.tolist())
        for name, o in others.items():
            if (mt ^ to_manifold(o)).volume() > 0.001:
                hit.add(name)
    return sorted(hit)


hit = sweep(front, [0, -1, 0], 6.0, {})
check(not hit, "the front panel goes onto the XLR noses and SW3's plunger from 6 mm out"
      + (f" (in the way: {', '.join(hit)})" if hit else ""))
hit = sweep(rear, [0, 1, 0], 6.0, {})
check(not hit, "the rear panel goes onto the RJ45, USB-C and DC jack from 6 mm out"
      + (f" (in the way: {', '.join(hit)})" if hit else ""))
kinds = {}
for l in b["leds"]:
    col = [m for m in b["leds"] if abs(m[1][0] - l[1][0]) < 0.5 and m[0] != l[0]]
    kinds[l[0]] = "single" if not col else ("low" if col[0][1][1] > l[1][1] else "high")
for l in b["leds"]:
    ref = l[0]
    length = pipes[ref].bounds[1][1] - Y_FP
    # a pair's high (L-shaped) pipe goes in first, then the low one under it
    others = {"front panel": front}
    if kinds[ref] == "low":
        others.update({f"{m[0]} pipe": pipes[m[0]] for m in b["leds"]
                       if abs(m[1][0] - l[1][0]) < 0.5 and m[0] != ref})
    hit = sweep(pipes[ref], [0, -1, 0], length + 1.0, others)
    check(not hit, f"{ref}'s {kinds[ref]} pipe slides in from the front"
          + (" after the high one" if kinds[ref] == "low" else "")
          + (f" (in the way: {', '.join(hit)})" if hit else ""))

print("\nThe front: XLRs, SW3")
ft_tree = trees["front panel"]
for ref, kind, edge, X, proud in b["ports"]:
    if kind != "xlr":
        continue
    zc = T + b["xlr_axis_h"]
    nose = cyl_y(X, zc, b["xlr_nose"][0], -b["xlr_nose"][1], -0.01)
    ns = surface_pts(nose, 20000)
    gap = nearest(front, ns, ft_tree).min()
    check(overlap(front, nose) < 0.001 and gap > 0.15,
          f"{ref}: the Ø{b['xlr_nose'][0]} nose goes through with {gap:.2f} mm round it and stands "
          f"{b['xlr_nose'][1] + Y_FP:.2f} mm proud of the panel")
    for ex, ez in b["xlr_ears"]:
        screw = cyl_y(X + ex, zc + ez, XLR_SCREW[0], Y_FP - 0.5, 0.0, 48)
        g = nearest(front, surface_pts(screw, 4000), ft_tree).min()
        head = cyl_y(X + ex, zc + ez, XLR_HEAD, Y_FP - 2.2, Y_FP - 0.001, 48)
        hit = [n for n, m in case.items() if n != "front panel" and overlap(m, head) > 0.001]
        check(overlap(front, screw) < 0.001 and g > 0.1 and not hit,
              f"{ref}: its {'top-left' if ex < 0 else 'bottom-right'} ear lines up with a screw hole "
              f"({g:.2f} mm round a {XLR_SCREW[0]} mm screw), head clear"
              + (f" (head hits {', '.join(hit)})" if hit else ""))
    fl = b["xlr_flange"]
    fx, fz = np.meshgrid(np.arange(X - fl[0] + 0.05, X + fl[1], 0.1), np.arange(T + 0.05, T + fl[0] + fl[1], 0.1))
    bear = plane_mask(front, "Y", -0.02, np.c_[fx.ravel(), fz.ravel()]).sum() * cell
    check(bear > 150, f"{ref}: its flange bears on {bear:.0f} mm² of the panel's inside face")
    # a thumb on the latch, and the cable plug: nothing of the case in front of the flange
    reach = boxmesh(X - fl[0], F["y_lo"] - 60, T, X + fl[1], Y_FP - 0.01, Z_TOP + 20)
    plug = cyl_y(X, zc, 22.0, -b["xlr_nose"][1] - 45, -b["xlr_nose"][1])
    hit = sorted({n for n, m in case.items() for o in (reach, plug) if overlap(m, o) > 0.001})
    check(not hit, f"{ref}: nothing in front of the flange, up to and over the top (thumb on "
                   f"the latch), and a Ø22 plug body clears" + (f" (hits {', '.join(hit)})" if hit else ""))
print("        both genders: NC3FAH2/NC3FAAH2 and NC3MAH share the A-series front (Neutrik's "
      "drawings), so one cut-out serves both; the male's housing is shorter")
s3 = b["sw3"]
pl = cyl_y((s3[1][0] + s3[1][1]) / 2, T + (s3[2][0] + s3[2][1]) / 2, max(s3[1][1] - s3[1][0], s3[2][1] - s3[2][0]),
           -s3[3], 0.0)
g = nearest(front, surface_pts(pl, 5000), ft_tree).min()
boss = boxmesh(s3[4][0], -s3[6], T + s3[5][0], s3[4][1], 0.0, T + s3[5][1])
gb = nearest(front, surface_pts(boss, 5000), ft_tree).min()
check(overlap(front, pl) < 0.001 and overlap(front, boss) < 0.001 and g > 0.2 and gb > 0.2,
      f"SW3: the plunger goes through with {g:.2f} mm round it and stands {s3[3] - c['front_t']:.2f} mm "
      f"proud; its boss sits in a pocket, {gb:.2f} mm clear")

print("\nThe rear: plugs")
moulds = []
for ref, kind, edge, X, proud in b["ports"]:
    if edge != "rear":
        continue
    face = W + proud
    if kind == "dc":
        zc = T + b["dc_socket"][1]
        mould = cyl_y(X, zc, 10.0, face, face + 40)
        what = "a Ø10 DC plug moulding [?]"
    elif kind == "rj45":
        w, h = b["rj45_face"]
        mould = boxmesh(X - w / 2, face, T, X + w / 2, face + 40, T + h)
        what = f"an RJ45 plug as big as the jack's face, {w} × {h}"
    else:
        mw, mh = c["usbc_mould"]
        zc = T + b["usbc_face"][1] / 2
        mould = boxmesh(X - mw / 2, face, zc - mh / 2, X + mw / 2, face + 40, zc + mh / 2)
        what = f"a {mw} × {mh} USB-C overmould"
    moulds.append((ref, mould))
    hit = sum(overlap(m, mould) for m in case.values())
    side = surface_pts(mould, 20000)
    g = nearest(rear, side[side[:, 1] > face + 0.05], trees["rear panel"]).min()
    check(hit < 0.001, f"{ref}: {what} reaches the connector's face, {g:.2f} mm clear of the panel round it "
                       f"(face {Y_RP - face:.2f} mm in from the panel's)" + (f" (hits the case, {hit:.2f} mm³)" if hit >= 0.001 else ""))
clash = [(a[0], b_[0]) for i, a in enumerate(moulds) for b_ in moulds[i + 1:] if overlap(a[1], b_[1]) > 0]
check(not clash, "the plugs clear each other" + (f" ({clash})" if clash else ""))

print("\nButtons and light")
for ref, (bx, by), h in b["buttons"]:
    near = lid.vertices[np.hypot(lid.vertices[:, 0] - bx, lid.vertices[:, 1] - by) < 1.3]
    post_z = near[:, 2].min()
    check(abs(post_z - (T + h + c["btn_gap"])) < 0.01,
          f"{ref}: the post stops {post_z - T - h:.2f} mm above the actuator")
lever = c["btn_len"] - c["btn_tip"]
press_d = c["btn_gap"] + TACT_TRAVEL
slide = press_d / lever * (Z_TOP - (T + b["buttons"][0][2]))
print(f"        pressing the tongue {press_d:.2f} mm (gap + {TACT_TRAVEL} travel [?]) tips it "
      f"{np.degrees(press_d / lever):.1f}°; the post's foot slides {slide:.2f} mm along the tongue")
for l in b["leds"]:
    ref, (lx, ly), _, h = l
    pm = pipes[ref]
    foot = pm.vertices[np.hypot(pm.vertices[:, 0] - lx, pm.vertices[:, 1] - ly) < 1.6][:, 2].min()
    g = nearest(front, surface_pts(pm, 20000), trees["front panel"]).min()
    check(abs(foot - (T + h + c["pipe_gap"])) < 0.01 and abs(pm.bounds[0][1] - Y_FP) < 0.01,
          f"{ref}: its pipe stands {foot - T - h:.2f} mm over the LED, its face flush with the panel's "
          f"({g:.2f} mm in its hole)")

print("\nNFC coil and antenna")
nfc, ant = b["nfc"], b["antenna"]


def rect_dist(x, y, r):
    return np.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3]))


for ref, (hx, hy), pad, drill in b["holes"]:
    plastic = ref in c["plastic_only"]
    dc_, da = rect_dist(hx, hy, nfc), rect_dist(hx, hy, ant)
    ok = plastic or (dc_ >= 15 and da >= 15)
    check(ok, f"{ref}: {'nylon screw into a tapped hole' if plastic else 'steel screw into a brass insert'}, "
              f"{dc_:.1f} mm from the coil's keep-out, {da:.1f} mm from the antenna's")
above = [n for n, m in case.items() if n != "lid" and overlap(m, boxmesh(nfc[0], nfc[1], T, nfc[2], nfc[3], Z_TOP + 5)) > 0.001]
check(not above, "over the coil only the lid: no fixing, insert or other part" + (f" ({above})" if above else ""))
print(f"        the lid's top is "
      f"{Z_TOP - T:.1f} mm above the coil, the base's underside {T - Z_BOT:.1f} mm below it [range ?]")
s, _ = trimesh.sample.sample_surface(boxmesh(ant[0], ant[1], T, ant[2], ant[3], T + 3.1), 20000, seed=1)
print(f"        the antenna area to the nearest plastic: lid {nearest(lid, s).min():.2f} mm, "
      f"base {nearest(base, s).min():.2f} mm; nothing metal within 15 mm")

print("\nFixings")
for ref, (hx, hy), pad, drill in b["holes"]:
    plastic = ref in c["plastic_only"]
    tip = Z_BOT + c["head_depth"] + SCREW_LEN
    hole = c["tap_depth"] if plastic else c["insert_depth"]
    grip = (tip - T) if plastic else min(tip, T + INSERT_LEN) - T
    check(tip < T + hole - 0.3 and grip >= 4,
          f"{ref}: an M3 × {SCREW_LEN} from underneath reaches {tip - T:.1f} mm into the "
          f"{'tapped hole' if plastic else 'insert'} ({grip:.1f} mm of thread, hole {hole} deep)")

print("\nExported STLs")
first = {k: [r for r in kinds if kinds[r] == k][0] for k in ("single", "low", "high")}
exports = [(p, case[p.replace("_", " ")]) for p in NAMES] + [(f"pipe_{k}", pipes[first[k]]) for k in first]
for p, m in exports:
    f = HERE / f"morepork_case_{VER}-{p}.stl"
    if not f.exists():
        check(False, f"{f.name} missing")
        continue
    e = load(f)
    flat = e.area_faces[(e.face_normals[:, 2] < -0.999) & (np.abs(e.triangles_center[:, 2]) < 1e-4)].sum()
    check(abs(e.volume - m.volume) < 0.01 * m.volume and abs(e.bounds[0][2]) < 1e-4 and flat > 0,
          f"{f.name}: same solid, flat on the bed with {flat:.0f} mm² down, "
          f"{e.extents[0]:.1f} × {e.extents[1]:.1f} × {e.extents[2]:.1f} mm")
    r = subprocess.run([OPENSCAD, "-o", str(BUILD / "reimport.stl"), "-"], input=f'import("{f}");',
                       capture_output=True, text=True)
    check(r.returncode == 0 and "not closed" not in r.stderr, f"{f.name}: re-imports into OpenSCAD")

f = HERE / f"morepork_case_{VER}.3mf"
if f.exists():
    import xml.etree.ElementTree as ET
    import zipfile
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    root = ET.fromstring(zipfile.ZipFile(f).read("3D/3dmodel.model"))
    vols = []
    for o in root.iterfind(".//m:object", ns):
        vs = np.array([[float(v.get(k)) for k in "xyz"] for v in o.iterfind(".//m:vertex", ns)])
        ts = np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in o.iterfind(".//m:triangle", ns)])
        vols.append(trimesh.Trimesh(vs, ts).volume)
    want = [m.volume for p, m in exports[:4]] + [pipes[r].volume for r in sorted(kinds, key=lambda r: ("single", "low", "high").index(kinds[r]))]
    check(len(vols) == len(want) and all(abs(a - b_) < 0.01 * b_ for a, b_ in zip(vols, want)),
          f"{f.name}: {len(vols)} objects (base, lid, two panels, seven pipes), same volumes")
else:
    check(False, f"{f.name} missing")


# ------------------------------------------------------------------ sections
def sections():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    cuts = [("X", 22.0, "through J5's axis: the front panel and the XLR, roof, floor, rear panel (X = 22)"),
            ("X", 37.85, "through D5 and D6's light pipes (X = 37.85)"),
            ("X", b["buttons"][0][1][0], "through SW1's tongue and post (X = %.2f)" % b["buttons"][0][1][0]),
            ("X", 86.0, "through J7 at the front and USB-C at the rear (X = 86)"),
            ("Y", 4.0, "across the front: H3 and H4's screws, posts and bosses (Y = 4)"),
            ("Y", W / 2, "across the middle: the side walls' joint and the strap loops (Y = %.0f)" % (W / 2))]
    fig, axes = plt.subplots(7, 1, figsize=(11, 30))
    colours = {"base": "#4a7fb0", "lid": "#b9bdc2", "front panel": "#5d6168", "rear panel": "#5d6168"}
    allparts = [comp] + list(proxies.values())
    for ax, (axis, at, title) in zip(axes, cuts):
        n = [0, 1, 0] if axis == "Y" else [1, 0, 0]
        o = [0, at, 0] if axis == "Y" else [at, 0, 0]
        u = 0 if axis == "Y" else 1
        for name, m in case.items():
            sec = m.section(plane_origin=o, plane_normal=n)
            if sec is None:
                continue
            for e in sec.discrete:
                ax.fill(e[:, u], e[:, 2], color=colours.get(name, "#e0b020"), lw=0)
        for m in allparts:
            sec = m.section(plane_origin=o, plane_normal=n)
            if sec is None:
                continue
            ax.add_collection(LineCollection([e[:, [u, 2]] for e in sec.discrete], colors="k", lw=0.5))
        if 0 <= at <= (W if axis == "Y" else L):
            bx = (0, L) if axis == "Y" else (0, W)
            ax.fill([bx[0], bx[1], bx[1], bx[0]], [0, 0, T, T], color="#2e7d32", lw=0)
        ax.set_title(title, fontsize=10)
        ax.set_aspect("equal")
        if axis == "Y":
            ax.set_xlim(F["x_lo"] - 9, F["x_hi"] + 9)
        else:
            ax.set_xlim(F["y_lo"] - 3, F["y_hi"] + 3)
        ax.set_ylim(Z_BOT - 1, Z_TOP + 1)
        ax.set_xlabel(("X" if axis == "Y" else "Y") + " (mm)")
    ax = axes[6]
    ax.imshow(np.ma.masked_where(~held.reshape(xs.shape), np.ones(xs.shape)), origin="lower",
              extent=[0, L, 0, W], cmap="Blues", vmin=0, vmax=1.6, interpolation="nearest")
    ax.imshow(np.ma.masked_where(~press.reshape(xs.shape), np.ones(xs.shape)), origin="lower",
              extent=[0, L, 0, W], cmap="Reds", vmin=0, vmax=1.2, interpolation="nearest")
    for ref, side, (x0, y0, x1, y1), h in b["parts"]:
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=0.4,
                                   ec="#2e7d32" if side == "F" else "#8e24aa"))
        if h >= 2.0:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, ref, fontsize=5, ha="center", va="center")
    for r, ls in ((ant, "--"), (nfc, ":")):
        ax.add_patch(plt.Rectangle(r[:2], r[2] - r[0], r[3] - r[1], fill=False, ls=ls, lw=0.8, ec="k"))
    ax.set_xlim(-1, L + 1)
    ax.set_ylim(-4, W + 3)
    ax.set_aspect("equal")
    ax.set_title("from above: the lid's posts press the red, the base's bosses hold the blue; "
                 "courtyards green; antenna dashed, NFC coil dotted (front edge at the bottom)", fontsize=10)
    fig.suptitle(f"Morepork case {VER}: base blue, lid light grey, panels dark grey, pipes yellow, "
                 "board green, parts in outline", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.99))
    fig.savefig(HERE / "check_sections.png", dpi=100)


sections()
print("\n" + ("All checks pass." if not FAILS else f"{len(FAILS)} FAILED"))
sys.exit(1 if FAILS else 0)
