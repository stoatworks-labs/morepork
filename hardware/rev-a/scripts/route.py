#!/usr/bin/env python3
"""
Autoroute Rev A with Freerouting: export Specctra DSN, route headless, import
the session. Removes any existing tracks and vias first, so it is a re-route,
not an increment. A first pass: the Ethernet and USB pairs are not routed as
impedance-controlled pairs (SCHEMATIC-PLAN.md, layout notes).

    <KiCad python> route.py [--passes N]

Freerouting is the jar at FREEROUTING (2.5.0, approved for Cuckoo; the native
CLI build crashes, see the Cuckoo notes). It needs Java on PATH.
"""
import os
import subprocess
import sys
import time

import pcbnew

import layout_lib as L
from fanout import fanout
from place import HINTS

FREEROUTING = os.environ.get(
    "FREEROUTING", os.path.expanduser("~/.local/share/freerouting/2.5.0/freerouting-2.5.0.jar"))
WORK = os.path.join(L.REV, "route")          # git-ignored
PASSES = int(sys.argv[sys.argv.index("--passes") + 1]) if "--passes" in sys.argv else 100
AGAIN = 2        # extra passes that keep the routing so far and try only what's left


def strip_in_own_process():
    """Remove the old routing in a separate Python: after any Remove(), pcbnew
    loses its type registry for the rest of the process (the SWIG trap in
    pcb_sync.py), and the session import below would get a typeless board."""
    code = ("import layout_lib as L, sys\n"
            "b = L.load()\n"
            "ts = list(b.GetTracks())\n"
            "[b.Remove(t) for t in ts]\n"
            "L.save(b)\n"
            "print(len(ts))\n"
            "sys.stdout.flush()\n"
            "import os; os._exit(0)\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=os.path.dirname(os.path.abspath(__file__)),
                       capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.strip().isdigit()]
    if r.returncode or not lines:
        sys.exit(f"strip failed:\n{r.stdout}\n{r.stderr}")
    return int(lines[-1])


def main():
    os.makedirs(WORK, exist_ok=True)
    dsn = os.path.join(WORK, "countdown-driver.dsn")
    ses = os.path.join(WORK, "countdown-driver.ses")
    for p in (dsn, ses):
        if os.path.exists(p):
            os.remove(p)

    removed = strip_in_own_process()
    b = L.load()
    done, missed = fanout(b, HINTS)
    print(f"removed {removed} old tracks/vias; fanned out {done} plane pads"
          + (f" (no room beside {len(missed)}: {', '.join(missed[:12])}{' ...' if len(missed) > 12 else ''})" if missed else ""))
    if not pcbnew.ExportSpecctraDSN(b, dsn):
        sys.exit("DSN export failed")

    for attempt in range(1 + AGAIN):
        if attempt:
            # Export again WITH the routing so far: Freerouting keeps it and
            # works only on the connections still open.
            for p in (dsn, ses):
                if os.path.exists(p):
                    os.remove(p)
            if not pcbnew.ExportSpecctraDSN(b, dsn):
                sys.exit("DSN export failed")
        t0 = time.time()
        cmd = ["java", "-jar", FREEROUTING, "-de", dsn, "-do", ses, "-mp", str(PASSES),
               "--gui.enabled=false", "--router.neck_width_um=150",
               "--router.automatic_neckdown=false"]
        log = open(os.path.join(WORK, f"freerouting-{attempt + 1}.log"), "w")
        r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        print(f"freerouting run {attempt + 1}: exit {r.returncode} after {time.time() - t0:.0f} s")
        if not os.path.exists(ses):
            sys.exit(f"no session file: see freerouting-{attempt + 1}.log")
        if not pcbnew.ImportSpecctraSES(b, ses):
            sys.exit("SES import failed")
    L.save(b)
    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    print(f"imported {len(tracks)} track segments, {len(vias)} vias")


if __name__ == "__main__":
    main()
    # Leave without Python's teardown: pcbnew segfaults destroying objects it
    # took ownership of (zone outlines). Everything is saved by now.
    sys.stdout.flush()
    os._exit(0)
