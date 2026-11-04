#!/bin/sh
# Rebuild the Rev A board from the schematic, end to end:
#   sync footprints and nets from the schematic (pcb_sync.py, ANTeater's F8 stand-in)
#   -> layers, rules, net classes, outline, holes, planes (board_setup.py)
#   -> placement (place.py)
#   -> the XLR gender-swap check (xlr_swap_check.py)
#   -> Freerouting (route.py)
#   -> outer ground pours, zone refill, DRC with schematic parity (finish.py)
# It generated the board up to 891af62; a run overwrites everything on it.
set -e
set -o pipefail   # a failing script must stop the build, not hide behind grep
cd "$(dirname "$0")"

# FROZEN 2026-10-25 at 891af62: the board has been hand-finished since (the
# Ethernet and USB pairs, the last open connections; scripts/hand/). Running
# this would throw that work away. It stays as the record of how the first pass
# was made, and for a Rev B started from scratch.
if [ "${REGENERATE_FROM_SCRATCH:-}" != "yes, discard the hand pass" ]; then
    echo "build_board.sh: the Rev A board is frozen and hand-finished (hardware/rev-a/README.md)." >&2
    echo "To regenerate it anyway, losing the hand pass:" >&2
    echo "  REGENERATE_FROM_SCRATCH='yes, discard the hand pass' $0" >&2
    exit 1
fi
PY=${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3}
run() { echo "== $1"; "$PY" "$@" 2>&1 | grep -v "create wxApp before calling this"; }
run pcb_sync.py ../countdown-driver.kicad_pcb
run board_setup.py
run place.py
run xlr_swap_check.py
run route.py "$@"
run finish.py
