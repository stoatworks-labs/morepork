# AGENTS.md — Morepork

Invariants for anyone (human or agent) changing this repo. Read `README.md` for what it is
and `docs/PROTOCOL.md` before touching anything that sends a byte.

- **The name is Morepork** (chosen 2026-11-04; Stoatworks' clock and timer projects are
  named after owls). It was "countdown driver" until then. Some identifiers keep the old
  name on purpose: the KiCad project files (`countdown-driver.kicad_*`), the footprint
  library `countdown`, and the firmware's `countdown` component, which is what it says.
  The hostname is `morepork-XXXX`, and the fab files are `morepork-rev-a-*`.

- **Only documented frames reach a display.** `i2frame` can build nothing outside
  `PROTOCOL.md` §3–4, every frame from upstream is decoded before it is forwarded, and
  `view_encode()` re-checks. Someone else's rig sent one undocumented colour byte and the
  display stayed dimmed. Never add a raw-bytes path, a "debug" frame or a sweep, in the
  firmware or in `tools/`. New frames go into PROTOCOL.md with their evidence first, then
  into `i2frame` with a host test.
- **Never more than 12–16 V on pin 3.** 24 V destroys every display except the Maxi. The
  eFuses cut off at 16 V in hardware and `show` refuses outside `BOARD_VIN_MIN_MV` ..
  `BOARD_VIN_MAX_MV` in firmware. Keep both. Don't add a 24 V output.
- **VBUS goes to 20 V.** U9 negotiates USB-C PD, so everything on VBUS has to take 20 V,
  and D19's clamp (about 30 V on a hot-plug transient). That covers U10, D3 into VLOGIC,
  C35 and C44, but not the USBLC6's VBUS pin, which is why it sits on +3V3. VBUS reaches
  the displays only through U10, the 12 V buck, and D18. Never join VBUS to +VDC.
- **Outputs are off until the firmware says so** (pulled-down enables), and a software
  reset doesn't drop them (`gpio_hold`). A crash must not blank the room, and a cold boot
  must not power displays before the firmware is up.
- **Say what was verified.** "Builds" and "host tests pass" are the only things true
  today. When something runs on a board or a display, say so in the README status with the
  date and the kit, and move the item out of PROTOCOL §7. Never because it compiles.
- **Pin map:** `firmware/components/board/include/board.h`,
  `hardware/rev-a/SCHEMATIC-PLAN.md` §7 and `hardware/rev-a/scripts/plan.py` are the same
  map. Change all three together.
- **The schematic is drawn from a plan.** `hardware/rev-a/scripts/plan.py` is the netlist
  (it writes `plan.json`); the KiCad sheets are drawn from it and
  `scripts/check_schematic.py` must say they match before a commit. Change the plan first,
  then the drawing. KiCad files change only through Konnect or KiCad itself, never by
  editing them as text.
- **The board is frozen and hand-finished.** `hardware/rev-a/scripts/build_board.sh`
  generated `countdown-driver.kicad_pcb` up to 891af62; since then the scripts in
  `scripts/hand/` have finished it (the impedance-controlled pairs, the open
  connections), and `build_board.sh` refuses to run unless told to throw that away. Edit
  the board itself now, in KiCad or with another hand script, never by regenerating it.
  Keep the pairs' geometry (net classes Eth100 and USB90) as `hardware/rev-a/README.md`
  ("Hand pass") describes it, or redo the impedance sums.
- **Nothing on F.Cu under the ESP32 module.** The rule area "ESP32 underside" keeps
  tracks and vias out from between its pad rows; B.Cu under it is fine. Don't shrink or
  delete it to make a route fit: move something else, as `esp32_underside.py` moved SW1.
- **No copper under either antenna, on any layer.** The ESP32 module's antenna keep-out
  (in its footprint) and the board's "NFC coil keep-out" both cover F.Cu, In1, In2 and
  B.Cu. A footprint added while the board had two layers kept only F.Cu and B.Cu, and
  the inner planes poured under the ESP32's antenna (`scripts/hand/antenna.py`). After
  any footprint swap or library refresh, check the keep-outs' layers, and check the
  planes are empty there after a zone fill.
- **The NFC coil is generated.** `countdown:NFC_Coil_ST25DV_30x20mm` comes from
  `scripts/nfc_coil_footprint.py`, which draws what `scripts/nfc_coil.py` works out:
  change the geometry there, re-run both, then `scripts/hand/coil.py`. Keep its build:
  - **Net tie on pads 1 and 2:** the F.Cu spiral is drawn copper from pad 1 to the
    middle hole.
  - **The hole is a second pad 2.**
  - **The B.Cu spiral is pad 2's own custom shape,** under mask.
  - **Why:** every other way of telling KiCad a coil joins its ends failed DRC
    (`hardware/rev-a/README.md`, "NFC coil").
- **LCSC numbers live in `hardware/rev-a/parts.csv`.** `plan.py` reads them into each
  part's `LCSC` field, the schematic must match (`check_schematic.py`), and
  `pcb_sync.py` copies them to the board, where DRC parity checks them. A part change
  goes through all of that.
  - **No LCSC number:** JLC doesn't fit the part.
  - **`Fit` = `DNP`:** nobody does.
  - **JLC Rotation:** only what someone has seen JLC's placement preview need, or 0
    for a two-terminal passive. Never a guess.
- **`fab.py` is the gate,** and ordering is a person's call, never an agent's. The fab files are made fresh by
  `scripts/fab.py`, which refuses a board that fails DRC or parity. `fab/` is
  git-ignored: never edit or commit it. Nothing is ordered, uploaded to a fab or paid for
  by an agent (`docs/ORDERING.md` is for the person who does).
- **XLR genders stay swappable.** Panel parts are placed by datum
  (`layout_lib.DATUMS`), the placer reserves both genders' courtyards, and
  `xlr_swap_check.py` must pass. Don't place anything by an XLR's origin.
- **pcbnew scripting traps** (KiCad 10, bundled Python 3.9):
  - After any `Remove()` in a process, pcbnew loses its type registry. Read every
    footprint first, or remove in a separate process (`route.py`, `finish.py` do).
  - `ZONE.SetOutline` keeps the polygon pointer: set `thisown = 0` on it first.
  - Exit pcbnew scripts with `os._exit(0)`, or Python's teardown segfaults.
  - Scripted vias need `SetIsFree(True)` to keep their net.
  - The Specctra export writes locked tracks and vias as `(type fix)`, and Freerouting
    leaves those alone: lock what must not move before a Freerouting run
    (`scripts/hand/complete.py`).
  - **`countdown-driver.kicad_dru` needs units on every length** (`0.5mm`, not `0.5`),
    and kicad-cli drops a rules file it can't parse without a word, every rule in it
    included. A clean kicad-cli DRC proves nothing about the rules: check one by its
    effect (`scripts/hand/leftovers.py` measures the pours against the pairs).
    `pcbnew.WriteDRCReport` prints the parse error for a bad file, but segfaults on a
    good one in a script, so it can't be the check.
  - **SWIG hands back a new wrapper object on every call,** so `is` never matches two
    of them (`f.GetParentFootprint() is f` is False). Compare references or UUIDs.
  - **`PAD.AddPrimitive` is broken in the bindings:** it calls `AddPrimitivePoly` with
    the wrong arguments. Use `AddPrimitiveShape(layer, shape)`, with the shape's
    `thisown = 0`.
  - **`os._exit` doesn't flush stdout:** a script piped through `grep` prints nothing
    unless it flushes first. `hand_lib.done()` does.
  - **`LIB_ID.Format()` takes no arguments in the bindings;** use
    `FOOTPRINT.GetFPIDAsString()`.
- **Konnect traps:** `batch_edit_schematic_components` only changes fields a symbol
  already has, and says "Field not found" for a new one. `edit_schematic_component`
  adds them, one symbol per call. Never run two Konnect edits on the same sheet at once.
- **RTN is not GND.** The TPS26600's RTN pins (RTN_A, RTN_B) must never be tied to GND:
  that disables its reverse-polarity protection and the part dies on a reversed input.
  The eFuse enable is SHDN; never move it to UVLO (held low, UVLO selects the internal
  14.9 V threshold and the output turns on at 15 V regardless).
- **API:** `firmware/components/webui/webui.c`, `www/index.html` and `docs/API.md` change
  together.
- **usbnet is CANary's.** `firmware/components/usbnet/usbnet.c` is a copy of CANary's
  ([stoatworks-labs/canary](https://github.com/stoatworks-labs/canary)) with only comments changed. Keep it that way so fixes carry
  across both ways.
- **Host tests before every commit:** `./run_tests.sh`. They cover the code that decides
  what a presenter reads off a display.
- **Toolchain traps:** ESP-IDF v5.5.5 at `~/esp/esp-idf`, with Homebrew's python@3.12 first
  on `PATH` (the system Python 3.14 is unsupported). `cc` in this shell is another tool; the
  test scripts use `/usr/bin/clang`. `sdkconfig.defaults` is only read when `sdkconfig` is
  created: delete `firmware/sdkconfig` after changing it.
- **Private repo: no GitHub Actions.**
- **No fuzzing displays on the bench either.** `docs/BENCH-PLAN.md` §7 is the only place
  undecided bytes get sent, after everything else, with the brightness reset ready.
