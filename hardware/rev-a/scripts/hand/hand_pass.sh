#!/bin/sh
# The Rev A hand pass, in the order it was done: the Ethernet pairs, the USB
# pair, the connections Freerouting left open, a Freerouting run for the rest
# with all of that locked (then pours and DRC), what that run couldn't
# finish, and the copper under the ESP32 module moved out. Then the prototype
# pass: the buck, the power track widths, ground stitching, the ESP32
# antenna's keep-out on every layer, the NFC coil in place of its placeholder;
# then the USB-C PD input (the new parts from the schematic, placed and routed,
# stitching round them), the silkscreen, the schematic's fields (LCSC numbers)
# onto the board, and a zone fill saved with it.
# It starts from the board as build_board.sh left it at 891af62, so it is the
# record of how the committed board was made, not something to run on the
# committed board:
#
#   git show 891af62:hardware/rev-a/countdown-driver.kicad_pcb > ../../countdown-driver.kicad_pcb
#   git show 891af62:hardware/rev-a/countdown-driver.kicad_pro > ../../countdown-driver.kicad_pro
#   ./hand_pass.sh
#
# The first six use Freerouting, which differs run to run (README, "Hand pass"),
# so a rerun stops at esp32_underside.py. The prototype pass doesn't: from the
# 69c0825 board, run the stages from power.py on.
set -e
set -o pipefail
cd "$(dirname "$0")"
PY=${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3}
run() { echo "== $1"; "$PY" "$@" 2>&1 | grep -v "create wxApp before calling this"; }
run eth.py
run usb.py
run opens.py
run complete.py
run leftovers.py
run esp32_underside.py
run power.py
run thicken.py
run stitch.py
run antenna.py
run coil.py
run ../pcb_sync.py ../../countdown-driver.kicad_pcb
run pd.py
run stitch.py
run silk.py
run ../pcb_sync.py ../../countdown-driver.kicad_pcb
run fill.py
