#!/usr/bin/env python3
"""
Hand pass, last step: Freerouting finishes what eth.py, usb.py and opens.py
left (the rest of 3V3A, the centre taps, the Ethernet LEDs, VBUS, and the
few nets cleared off the pairs' corridors), with every track and via already
on the board locked so it can't move them. What it adds on nets that were
already complete (it can't see the outer pours) is dropped. Then the lock
states go back (what was hand-drawn or fanned out stays locked, what
Freerouting drew, now or at 891af62, is left free to push around in KiCad),
and the hand pass's design rule, the generator's finish (pours, DRC with
schematic parity) follow.

    <KiCad python> hardware/rev-a/scripts/hand/complete.py

Run after opens.py. route/ (git-ignored) keeps the DSN, session and logs.
"""
import json
import os
import re
import subprocess
import sys
import time

import hand_lib as H
from hand_lib import L, pcbnew

sys.path.insert(0, os.path.dirname(H.HERE))
import board_setup  # noqa: E402
import finish  # noqa: E402
from route import FREEROUTING, WORK  # noqa: E402

PASSES = 20         # it stops improving after about five
HAND_DRU = """
# Written by scripts/hand/complete.py (the hand pass): edit it there.

# The impedance-controlled pairs are edge-coupled microstrip, worked out with
# no copper beside them. Keep the ground pours back, so they don't turn into
# coplanar waveguide and pull the impedance down.
(rule "Pairs: pours keep back"
  (condition "(A.hasNetclass('Eth100') || A.hasNetclass('USB90')) && B.Type == 'Zone'")
  (constraint clearance (min 0.5mm)))
"""


def key(t):
    """A track or via's identity across a session import, which makes new objects."""
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        return ("via", t.GetNetname(), p.x, p.y)
    a, b = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
    return ("track", t.GetNetname(), t.GetLayer(), a, b)


def open_nets():
    """The nets KiCad's DRC (zones refilled) still finds unconnected."""
    out = os.path.join(WORK, "hand-before.json")
    subprocess.run([L.KICAD_CLI, "pcb", "drc", "--refill-zones", "--format", "json", "-o", out,
                    L.BOARD], capture_output=True, text=True)
    rep = json.load(open(out, encoding="utf-8"))
    return {m.group(1) for u in rep.get("unconnected_items", []) for i in u["items"]
            for m in [re.search(r"\[([^\]]+)\]", i["description"])] if m}


_DROP = r"""
import json, sys, os
import layout_lib as L
keep = set(json.loads(sys.argv[1]))
b = L.load()
gone = [t for t in b.GetTracks() if not t.IsLocked() and t.GetNetname() not in keep]
for t in gone:
    b.Remove(t)
L.save(b)
print(len(gone)); sys.stdout.flush(); os._exit(0)
"""


def drop_extras(nets):
    """Remove, in a separate Python, what Freerouting added on nets that were
    already complete. It can't see the outer pours, so it 'finishes' nets
    that only they connect, and it re-routes a few short power stubs."""
    r = subprocess.run([sys.executable, "-c", _DROP, json.dumps(sorted(nets))],
                       cwd=os.path.dirname(H.HERE), capture_output=True, text=True)
    n = [l for l in r.stdout.splitlines() if l.strip().isdigit()]
    if r.returncode or not n:
        sys.exit(f"drop failed:\n{r.stdout}\n{r.stderr}")
    return int(n[-1])


def write_rules():
    """board_setup's rules and the hand pass's. KiCad 10 wants units on every
    length (0.5mm, not 0.5), and kicad-cli quietly drops a rules file it can't
    parse, rules and all, so a clean DRC proves nothing about them:
    leftovers.py checks the pour rule took, by measuring the pours."""
    with open(L.BOARD.replace(".kicad_pcb", ".kicad_dru"), "w", encoding="utf-8") as f:
        f.write(board_setup.DRU + HAND_DRU)


def freeroute(tag="hand-complete", log="freerouting-hand.log"):
    """Lock everything, let Freerouting route what's still open, keep only
    what it drew on nets that were open, and put the old lock states back."""
    os.makedirs(WORK, exist_ok=True)
    dsn = os.path.join(WORK, tag + ".dsn")
    ses = os.path.join(WORK, tag + ".ses")
    for p in (dsn, ses):
        if os.path.exists(p):
            os.remove(p)
    nets = open_nets()
    print(f"{len(nets)} nets still open: {', '.join(sorted(nets))}")

    b = L.load()
    free = {key(t) for t in b.GetTracks() if not t.IsLocked()}
    before = len(list(b.GetTracks()))
    for t in b.GetTracks():
        t.SetLocked(True)
    if not pcbnew.ExportSpecctraDSN(b, dsn):
        sys.exit("DSN export failed")
    t0 = time.time()
    with open(os.path.join(WORK, log), "w") as f:
        r = subprocess.run(["java", "-jar", FREEROUTING, "-de", dsn, "-do", ses, "-mp", str(PASSES),
                            "--gui.enabled=false", "--router.neck_width_um=150",
                            "--router.automatic_neckdown=false"], stdout=f, stderr=subprocess.STDOUT)
    print(f"freerouting: exit {r.returncode} after {time.time() - t0:.0f} s")
    if not os.path.exists(ses):
        sys.exit(f"no session file: see route/{log}")
    if not pcbnew.ImportSpecctraSES(b, ses):
        sys.exit("SES import failed")
    locked = sum(1 for t in b.GetTracks() if t.IsLocked())
    if locked < before:
        # The import didn't keep what was there as it was: don't drop anything.
        sys.exit(f"only {locked} of {before} tracks/vias still locked after the import; not saved")
    print(f"{before} tracks/vias before, {len(list(b.GetTracks())) - before} added by Freerouting")
    L.save(b)
    print(f"dropped {drop_extras(nets)} of those, on nets that were already complete")

    b = L.load()
    for t in b.GetTracks():
        if key(t) in free:
            t.SetLocked(False)
    L.save(b)


def main():
    freeroute()
    write_rules()
    b = L.load()
    finish.pours(b)
    L.save(b)
    rep = finish.drc()
    gone = finish.drop_dangling(rep)
    if gone:
        print(f"removed {gone} dangling vias; DRC again:")
        finish.drc()


if __name__ == "__main__":
    main()
    H.done()
