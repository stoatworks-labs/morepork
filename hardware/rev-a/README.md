# Rev A hardware

KiCad 10 project: `countdown-driver.kicad_pro`. Root sheet plus six:

| Sheet | File | What's on it |
|---|---|---|
| Power in | `power.kicad_sch` | DC jack, TVS, OR-ing into VLOGIC, AP63203 3V3 buck, VIN sense, chassis R/C |
| Output power | `efuse.kicad_sch` | Two TPS26600 eFuses putting 12 V on the XLR outputs |
| MCU | `mcu.kicad_sch` | ESP32-S3-WROOM-1-N16R8, reset/boot, identify button, UART0 header, LEDs |
| Ethernet | `ethernet.kicad_sch` | W5500, crystal, PHY network, HR911105A |
| USB and NFC | `usb_nfc.kicad_sch` | USB-C with USBLC6, ST25DV04K tag and coil |
| XLR ports | `xlr.kicad_sch` | TRS3232E, OUT A, OUT B, IN, their TVS |

`SCHEMATIC-PLAN.md` is the reasoning: the datasheet values, the protection, the GPIO map
and what changed at capture.

## How the schematic is made and checked

The netlist is written down before it is drawn:

1. `scripts/plan.py` holds every part (symbol, value, footprint, fields) and every pin's
   net. It reads KiCad's stock symbol libraries (`scripts/kicad_symbols.py`), so a pin
   number that doesn't exist fails there, and it fails if any pin of any part is on no
   net and not marked no-connect. Running it writes `plan.json`.
2. The sheets were drawn from `plan.json` with Konnect (the KiCad MCP), never by editing
   the files.
3. `scripts/check_schematic.py` exports the drawn netlist with `kicad-cli` and compares
   it with `plan.json`: every net with exactly its pins and its name, every part's symbol,
   value, footprint and fields, every no-connect. `--sheet <file stem>` checks one sheet.
4. ERC: `kicad-cli sch erc countdown-driver.kicad_sch`.

```bash
python3 -I hardware/rev-a/scripts/plan.py            # after changing the plan
python3 -I hardware/rev-a/scripts/check_schematic.py
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli sch erc hardware/rev-a/countdown-driver.kicad_sch
```

A change to the circuit goes into `plan.py` first, then the drawing, then the check.
Changing only the drawing makes the check fail, which is the point.

## Conventions

- Rails are stock power symbols: `+VDC` (the outputs' rail: DC in through D17, or USB-C PD
  through U10 and D18), `+3V3`, `VBUS` (5 V, or up to 20 V once U9 has a contract), `GND`, and
  `Earth` for chassis (XLR shells, USB and RJ45 shields, to GND through 1 MΩ ∥ 4.7 nF at
  the DC jack). `VLOGIC` and the W5500's `3V3A` are local labels.
- A signal that crosses sheets is a global label; one that doesn't is a local label.
  Konnect's local and global labels don't join by name, so a net is one or the other.
- `RTN_A` / `RTN_B` are the eFuses' references and must never reach GND.
- DNP parts carry a `Fit` field of `DNP` (and say so in their value). `fab.py` leaves them
  out of JLC's BOM and CPL by that field. Konnect can't set KiCad's own DNP attribute, and
  nothing here needs it.
- Every part JLC fits has an `LCSC` field. `parts.csv` is where those numbers live:
  `plan.py` reads it, so the schematic has to match it (`check_schematic.py`), and
  `pcb_sync.py` copies the fields onto the board's footprints (DRC parity checks them).
  To change a part, edit `parts.csv`, run `plan.py`, edit the symbol with Konnect, then
  `check_schematic.py`, `pcb_sync.py` and DRC.
- `MPN` fields are only where the part is decided. `Note` fields say what to check.

## XLR genders

Undecided until a CDTap and a display have been looked at (`docs/BENCH-PLAN.md` §3). J5,
J6 (outputs) and J7 (input) use the gender-neutral `XLR3_Ground` symbol. Each carries
`Footprint_Female` (Neutrik NC3FAH2) and `Footprint_Male` (NC3MAH) fields: both are
KiCad stock footprints with pads 1, 2, 3 and G, and the same D-size panel cut-out. Drawn
for now as outputs female, input male (`SCHEMATIC-PLAN.md` §8).

To swap one: copy the other field into its Footprint field in `plan.py` and the schematic,
then `scripts/build_board.sh`. On the board the swap keeps the panel where it is:

- Each XLR is placed by its **panel datum** (`layout_lib.DATUMS`): the point where its axis
  meets the flange's front face, read off the stock footprints. The female faces +x in its
  footprint and the male +y, at different origins; the datum is what's common, and
  `place.py` turns either footprint so the datum lands on the front edge.
- The placer **reserves both genders' courtyards** at each XLR, so nothing is ever put
  where the other gender would go.
- `scripts/xlr_swap_check.py` swaps all three on a scratch copy and checks the datum
  hasn't moved, the courtyards clear everything, and the pads stay on the board. It runs
  in every build and passes.

The pads themselves move with the gender, so a swap is re-routed, not patched.

## Layout

`countdown-driver.kicad_pcb` was **generated** up to 891af62: `scripts/build_board.sh`
built it from the schematic end to end. It is now **frozen and hand-finished** ("Hand
pass", below), and `build_board.sh` refuses to run unless told to throw that away. Edit
the board itself from here, in KiCad or with another hand script.

How the first pass was made:

| Stage | Script | Does |
|---|---|---|
| sync | `pcb_sync.py` | footprints and pad nets from the schematic (ANTeater's stand-in for F8) |
| setup | `board_setup.py` | 4 layers, rules, net classes, outline, M3 holes, inner planes, `.kicad_dru` |
| place | `place.py` | panel connectors by datum, ICs where their connectors are, everything else auto-placed by its own sheet's netlist, then the NFC keep-out |
| check | `xlr_swap_check.py` | both XLR genders fit (above) |
| route | `route.py` + `fanout.py` | decoupling-cap stubs, plane-pad fanout vias, then Freerouting three times, each keeping the last |
| finish | `finish.py` | passive refs to F.Fab, outer GND pours, zone refill, DRC with schematic parity, dangling-via cleanup |

Run the pcbnew scripts with KiCad's bundled Python
(`/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3`);
`build_board.sh` does. A build takes about 15 minutes, nearly all of it Freerouting.

**The board:** 140 × 90 mm, four M3 holes 4 mm in from the corners.

- **Front edge:** XLR OUT A, OUT B and IN, the identify button (right-angle, plunger 3.3 mm
  proud) and the LEDs (outputs' pairs between the XLRs, status/net/power at the right; light
  pipes to the panel).
- **Rear edge:** DC in (Kycon 2.0 mm jack; it doesn't lock, `SCHEMATIC-PLAN.md` §2), RJ45,
  USB-C (0.8 mm proud, so a plug seats through a 2 mm panel). USB-C is also a power input:
  a PD charger that offers 15 or 20 V runs the outputs (`SCHEMATIC-PLAN.md` §3).
- **Right edge:** the ESP32's antenna, flush with the edge, its keep-out clear of copper.
- **Inside:** the RESET and BOOT buttons (SW1, SW2) side by side, left of the UART0
  header J2, for the bench with the lid off.

Every panel part is placed by datum with its front face on the board edge: **the board edge
is the panel's inner face.** The enclosure follows from that.

**Stackup and rules:** F.Cu signal, In1.Cu GND plane, In2.Cu +3V3 plane, B.Cu signal,
1.6 mm. Order it on JLC04161H-7628 as Cuckoo and nanODE do, with impedance control: the
Ethernet and USB pairs are sized for that stack (Hand pass, below). Minimums are 0.1 mm track and
space, 0.2 mm drill, and 0.2 mm hole to copper (JLC 4-layer). Net classes:

| Class | Track / clearance | Via (pad / drill) | Nets |
|---|---|---|---|
| Default | 0.2 / 0.15 | 0.6 / 0.3 | everything else |
| Power | 0.6 / 0.2 | 0.8 / 0.4 | +VDC, both 12 V outputs, VLOGIC, a controller's pin 3, the buck's SW |
| USB power | 0.4 / 0.15 | 0.6 / 0.3 | VBUS (0.5 A at most, out of a USB-C pin) |
| Rail | 0.2 / 0.12 | 0.6 / 0.3 | +3V3, 3V3A (mostly the In2 plane; these are its stubs) |
| Chassis | 0.4 / 0.2 | 0.8 / 0.4 | Earth |
| Fine | 0.15 / 0.1 | 0.45 / 0.2 | everything on a 0.5–0.65 mm-pitch pin: USB CC, the eFuses' ILIM/dVdT/IMON, the ST25DV's antenna, GPO and I²C |
| Eth100 | 0.211 / 0.15 | 0.6 / 0.3 | the W5500's TX and RX pairs, PHY to RJ45: 100 Ω, 0.185 mm gap (hand pass) |
| USB90 | 0.24 / 0.1 | 0.45 / 0.2 | USB D+/D−: 90 Ω, 0.15 mm gap (hand pass) |

**NFC coil (AE1):** a PCB coil in the rear-right corner, 30 × 20 mm, in the area the
first pass reserved for it. Footprint `countdown:NFC_Coil_ST25DV_30x20mm`, written by
`scripts/nfc_coil_footprint.py` from the sums in `scripts/nfc_coil.py`. The board's rule
area over it bans other copper on all four layers, with a notch where ANT0 and ANT1 come
in from below to pads 1 and 2. The lid needs a non-metal patch above it.

- **What it is:** 6 turns on F.Cu spiralling in from pad 1, a hole, then 6 on B.Cu
  spiralling back out to pad 2, the same spiral mirrored left to right. Both layers turn
  the same way, so they add. 0.4 mm track, 0.35 mm gap, 0.5 mm in from the keep-out's edge.
  The turns step up round the notch.
  - **One layer wasn't enough:** in this area it tops out about 2 µH, and the tag
    needs about 4.4 µH.
- **Inductance:** 4.06 µH, computed by the Greenhouse method (`nfc_coil.py`). That method
  is exact for the centre lines of a coil that has only straight, right-angled segments,
  as this one does.
  - **Cross-check:** for one layer it gives 1.28 µH, and AN2972's rectangle formula
    1.49 µH. The formula reads high because it ignores the notch.
- **Tuning:** the ST25DV04K's internal capacitor is 28.5 pF, plus about 2.5 pF of the
  coil's own, estimated. That puts resonance at 14.2 MHz.
  - **Why a little high:** C36 (DNP, 0603 across the coil) can only pull it down. About
    3 pF C0G would bring it to 13.56 MHz.
  - **Measure first:** with a loop probe and a VNA, or by reading range with a phone.
    Fit C36 only if the measurement says to.
- **How KiCad sees it:** a coil shorts its two ends at DC, so the footprint is a net tie
  (pads 1 and 2). The F.Cu spiral is copper drawn in the footprint, from pad 1 to the
  hole. The hole is a second pad 2. The B.Cu spiral is part of pad 2 itself: plated
  through, a square on F.Cu where ANT1 arrives, and the spiral as a custom shape on
  B.Cu, under mask.
  - **Why it's built that way:** KiCad treats overlapping pads with the same number as
    one pad, so it asks for no track between them.
  - **What didn't work:** drawing the hole's other side as plain copper left an
    "unconnected" that only a track could clear. Counting duplicate pad numbers as
    jumpers, or numbering the hole 3, or leaving it unnumbered, all made DRC call the
    coil a short.
- **Not measured.** Nobody has seen this coil resonate.

**Renders:** `renders/top.png`, `bottom.png`, `iso.png` (`kicad-cli pcb render`, the
finished board), and close-ups: the pairs on F.Cu, `pairs-ethernet.png` and
`pairs-usb.png` (before the prototype pass); the ESP32's cleared underside,
`esp32-underside.png`; and the coil on both layers, `nfc-coil.png`. The
XLRs, RJ45, DC jack and USB-C have no 3D models in KiCad's library, so they show as pads
only; don't use the renders for an enclosure check.

### Hand pass

Done 2026-10-25 and 26 by the scripts in `scripts/hand/`, which `hand_pass.sh` runs in
order on the 891af62 board. They're the record of what changed, not something to run on
the committed board.

- **The first six stages aren't a reproducible build.** Freerouting's optimiser runs on
  several threads, so two runs on the same board differ by a segment or two. The hand
  stages that replace what a Freerouting run drew, by its exact coordinates
  (`esp32_underside.py`), fit only the run they were written against, and stop if a
  rerun doesn't match.
- **The prototype pass is.** The stages from `power.py` on use no Freerouting. They ran
  from the 69c0825 board five times while being written, with the same results and the
  same DRC each time.

| Script | Does |
|---|---|
| `eth.py` | the W5500's two pairs as 100 Ω coupled pairs, with their 13 passives (series parts, terminations, centre taps) re-placed in line with them, and C21, C22, FB1 and R42 moved out of their way |
| `usb.py` | D+/D− from the USB-C socket through U6 to the ESP32 as a 90 Ω pair; U6 turned 180°, C35 and R45 moved |
| `opens.py` | the connections Freerouting had left open: the NFC antenna (C36 turned), C12's ground, W5500 pin 28, a +VDC link |
| `complete.py` | locks all of that, lets Freerouting finish the rest (keeping only what it drew on nets that were still open), then the pours, the pairs' pour rule and DRC |
| `leftovers.py` | the three nets that run missed (OUTA_EN and OUTB_EN under the USB pair, IMON_A_RAW round C12's new via), then the offcuts DRC calls dangling |
| `esp32_underside.py` | everything off F.Cu under the ESP32 module, a keep-out so nothing goes back, SW1 moved out of the way; Freerouting re-routes the 13 nets, then the six it can't place are done by hand (below) |
| `power.py` | the 3V3 buck laid out the way the AP63203 datasheet asks (below), and the +VDC trunk moved out of it |
| `thicken.py` | power tracks Freerouting had necked to 0.15 mm widened to their class, as far as the copper round them allows |
| `stitch.py` | 358 ground vias tying the outer pours to the In1 plane: a 4 mm grid and a row 1.5 mm in from the edge, wherever one fits |
| `antenna.py` | the ESP32 module's antenna keep-out on all four layers, not just F.Cu and B.Cu (below) |
| `coil.py` | AE1 from the placeholder to the coil itself, in the same place |
| `../pcb_sync.py` | the USB-C PD input's new parts onto the board (parked at the origin), and every pad's net from the schematic |
| `pd.py` | the USB-C PD input placed and routed (below) |
| `stitch.py` | again: ground vias round the new parts |
| `silk.py` | the references that sat on a neighbour or off the edge moved beside their parts; every reference 1.0 mm text, 0.15 mm stroke |
| `../pcb_sync.py` | again: the schematic's fields (the LCSC numbers) onto the footprints |
| `fill.py` | every zone filled and saved with the board, so what KiCad shows on opening is current |

What the scripts drew is locked; what Freerouting drew, then or at 891af62, is not.

**The prototype pass** (2026-10-26):

- **The buck** (`power.py`). The first pass had L1 10 mm from U1's switch pin, joined by
  0.15 mm track: the fastest, noisiest current on the board. It also had the input cap's
  ground on the far side, and the +VDC trunk running through the middle. Now:
  - **Input loop:** C2, the input cap, sits under U1 with its pads on VIN and GND and two
    ground vias, the smallest loop the package allows.
  - **Switch node:** L1 sits 2 mm from SW, on 1.2 mm copper. The bootstrap cap C4 sits
    over pins 5 and 6.
  - **Output:** C5 and C6 are on a 3V3 bar beside L1, with vias to the plane.
  - **Moved out of the way:** the +VDC trunk now runs down the empty left edge. D2 sits
    0.2 mm further south, clear of D3's silkscreen.
- **Power tracks** (`thicken.py`): 24 widened, VBUS among them, which had run 50 mm at
  0.15 mm. Three are left thin:
  - the +VDC sense branch to R1, which carries microamps;
  - two OUTA_12V pin links at 0.45 mm, 0.65 and 2.0 mm long.
- **The antenna keep-out** (`antenna.py`). The library footprint keeps copper from under
  the module's antenna on every layer. The board's copy had only F.Cu and B.Cu, probably
  because the footprint went on while the board still had two layers.
  - **The effect:** the In1 GND and In2 3V3 planes were solid copper under the antenna,
    checked at 15 points. That detunes it.
  - **Now:** all four layers are clear there, and DRC's "footprint doesn't match the
    library" warning for U4, which was this, has gone.
- **Silkscreen** (`silk.py`). Each reference that touched other silk, a pad or the edge
  moved to the nearest spot beside its own part that touches none of them, 0.15 mm
  clear, and isn't on another part's body. The connector outlines that cross the edge
  stay: those parts overhang it by design.
- **The USB-C PD input** (`pd.py`; the circuit is `SCHEMATIC-PLAN.md` §3):
  - **D17** goes into the +VDC trunk on the left edge, under C1. The jack's side of it is
    the new net DC_IN, and J1's link to C1, a 0.2 mm fanout stub that carried the whole
    input, is now 1.0 mm.
  - **The 12 V buck** (U10) sits in the empty patch between the trunk and the eFuses' feed:
    - **Switching side:** SW goes straight into L2 on the west. C45 and C44 sit under
      VIN, and the boot cap over the top.
    - **Dividers:** EN and FB on the east, at their pins.
    - **Output:** C47/C48 under L2, then D18's cathode onto the trunk.
    - **VBUS** comes off D3's anode down a B.Cu column to two vias at C44. VBUS's run from
      the socket is now 0.8 mm where `thicken.py` found room.
  - **U9** sits right of the socket, turned so CC1 and CC2 face up. Both come across
    under the USB pair on B.Cu, at y 8.75 and 9.75. R54/C43 filter its VIN, and two vias
    ground its exposed pad. C35's ground via made way for them; its pad is on the pour.
  - **U6's VBUS pin** now has its stub and via on +3V3: the via meets the In2 plane.
  - **D19**, the VBUS clamp, sits left of the socket on VBUS's run west.

**The pairs** are edge-coupled microstrip on F.Cu over the In1 ground plane, through the
7628 prepreg of JLC04161H-7628 (εr 4.4, 0.2104 mm, 1 oz):

| Pair | Class | Track / gap | Impedance | From |
|---|---|---|---|---|
| Ethernet TX, RX | Eth100 | 0.211 / 0.185 mm | 100 Ω differential | JLC's calculator for this stack (recorded on Cuckoo) |
| USB D+/D− | USB90 | 0.24 / 0.15 mm | 90 Ω differential | `scripts/hand/impedance.py`: IPC-2141 scaled to JLC's 100 Ω point |

- **Ground pours keep 0.5 mm back** from both classes (a rule in `countdown-driver.kicad_dru`),
  so the pairs stay microstrip and don't become coplanar waveguide, which would pull their
  impedance down.
- **No vias** on the Ethernet pairs. The USB pair's only vias are at the socket, where
  its two D− contacts are joined on B.Cu.
- **Ethernet pairs uncouple in two places.** Where they land on two 0603 pads side by side
  (1.6 mm pitch), and at the RJ45. There, each pair's P line goes up the gap beside its N
  pin and along the channel between the two pin rows to the outer row.
  - **That costs length:** P is longer than N by 4.6 mm on TX and 7.8 mm on RX, about 30
    and 50 ps against 100BASE-TX's 8 ns bit.
  - **Not length-matched:** at that size it makes no difference.
- **USB uncouples** through U6, whose flow-through pins are 1.9 mm apart, and across the
  socket's contacts. It's Full Speed (12 Mbit/s) only, so none of this is critical.
- **The impedance is calculated, not field-solved.** Put both pairs into JLC's impedance
  calculator before ordering, and order with impedance control. The USB figure especially
  is an estimate.
- **KiCad's diff-pair tools don't see the Ethernet pairs.** KiCad's router and diff-pair
  DRC need net names that end in P/N or +/−. `USB_DP`/`USB_DN` do; `TXP_W` and the other
  Ethernet nets don't, so KiCad treats them as ten nets that share a class. Renaming them
  in the schematic (`TX_W_P` and so on) would let KiCad check them as pairs.

**Nothing under the ESP32 module.** Freerouting had put 43 F.Cu track segments and 11 vias
on 14 nets under the module's body, between its edge pins and its centre ground pad. They
would have sat against the module's solder-masked underside. Now:

- **A rule area, "ESP32 underside",** covers F.Cu inside the module's pad rows, up to its
  own antenna keep-out: no tracks, no vias, ground pour allowed. It has a hole round the
  centre pad, so its ground vias stay. B.Cu under the module is free, and it's used: the
  top-edge pins drop through vias just above the module and run under it on B.Cu.
- **The reset button SW1 moved** from right above the module's top-edge pins to beside
  the BOOT button SW2, west of J2. It had left those ten pins a strip 1.2 mm deep to get
  out through, which is why Freerouting went underneath in the first place. EN's RC
  (C19, R24) stays at the pin.
- **Freerouting couldn't finish it on its own.** It routed 9 of the 13 nets, so
  `esp32_underside.py` does the other four by hand: EN and OUTA_TX at the top edge, RXD0
  and NFC_GPO at the bottom. It also redoes IMON_B and LED_STATUS, whose routes had boxed
  EN in, and gives LED_NET, BOOT and SPARE_IO42 new escapes to make room at the bottom.
  NFC_GPO now goes the long way round: along the lane between the module's bottom pins
  and J2, past SW2, then back on its old route to the ST25DV, through three new vias.
  It's a slow open-drain flag, so the length doesn't matter.

## Fab files

```bash
python3 -I hardware/rev-a/scripts/fab.py                     # -> hardware/rev-a/fab/ (git-ignored)
python3 -I hardware/rev-a/scripts/check_lcsc_stock.py hardware/rev-a/fab/morepork-rev-a-jlc-bom.csv 5
```

`fab.py` follows Cuckoo's. It stops unless DRC with schematic parity is clean, the BOM and
CPL name the same parts, and `parts.csv` and the schematic agree. It writes:

- **Gerbers and drill files,** with JLC's impedance-requirements sheet in the zip
  (`impedance_sheet.py`, drawn from the board's own pair tracks).
- **JLC's BOM and CPL.** The CPL puts each part at its pad centre (`pad_centres.py`) and
  includes the through-hole parts JLC fits.
- **A BOM with MPNs** for a person or another assembler.
- **`hand-fit.csv`:** J1 and SW3, which JLC doesn't stock.
- **Review PDFs and renders.**

Ordering, option by option: [`docs/ORDERING.md`](../../docs/ORDERING.md).

**`parts.csv`** has one row per part: its LCSC number, MPN, maker, package, JLC type, who
fits it, its JLC rotation and why it was picked. The agent that sourced it read every
line from JLCPCB's parts API on 2026-10-26, and checked these against their datasheets:

- **J1 (Kycon KLDX-0202-AC):** pad 1 is the centre pin, per Kycon's drawing. It isn't a
  locking jack: Kycon's locking jacks carry an -LT suffix and have other bodies. JLC
  doesn't stock it, so it's hand-fitted.
- **L1, 3.9 µH:** no Taiyo Yuden NR40xx part comes in that value. APV ANR4030T3R9M
  (Isat 3.05 A) sits on the same land.
- **Y1:** an 18 pF crystal, which suits the 27 pF load caps. JLC's basic 25 MHz crystal is
  12 pF, so not that one.
- **U7:** ST25DV04K-IER6C3 (−40 to 85 °C), because JLC has none of the -IER8C3.
- **J5, J6:** Neutrik NC3FAAH2 in place of the NC3FAH2, which JLC doesn't stock. Neutrik
  calls its PCB layout 100 % compatible.
- **FB1:** Murata's 1.3 A bead. The basic 200 mA bead would sit too close to its rating
  on the W5500's analog rail.

JLC rotations are filled in only where they're known:

- **0** for the two-terminal passives, whose zero JLC shares.
- **Where Cuckoo's preview checked the same part:** USBLC6 at 270, the USB-C socket, and
  two capacitors.
- **The rest are blank,** and `fab.py` lists them: check each in JLC's placement preview
  before paying.

## Not done

- **Nobody has reviewed the layout.** Most of it is still autorouted, and the hand pass
  was done by script, not by eye in KiCad.
  - **Pair impedance unconfirmed:** order with impedance control, which the impedance
    sheet in the Gerber zip asks for. The USB figure is an estimate.
  - **NFC antenna beside USB D−.** On their way round U7 the two antenna lines run
    alongside the USB pair for about 8 mm, 0.4 mm from D−. Both are balanced, and 13.56 MHz
    is a long way from Full Speed USB, so it should be harmless. Have a look in review.
  - **Teardrops:** none. kicad-cli can't add them. Add them in the GUI (Edit → Edit
    Teardrops) if wanted. JLC doesn't need them.
- **The coil's resonance is computed, not measured** (above). C36 waits for the bench.
- **JLC rotations:** 36 parts on 23 lines are unchecked (Fab files, above).
- **The USB-C PD input has never run.** Nothing here has negotiated with a charger. On the
  bench:
  - **20 V and 15 V chargers:** each one's contract, VBUS and +VDC (expect ~11.9 V).
  - **Under load:** U10's and D18's temperature with both outputs at their limit.
  - **Plug-in:** the inrush and VBUS ringing (about 21 µF on VBUS at attach, over the
    10 µF guideline; D19 clamps).
  - **A 12 V-only charger:** that the outputs either work or stay cleanly off.
  - **A laptop port:** that it still runs only the logic.
- **Bench checks the sourcing raised:**
  - **D9–D11 may be dim:** about 0.5 mA, and D11 about 0.3 mA. Try 470 Ω.
  - **D1 can clamp above 35 V:** 38.9 V at its full 10.3 A pulse, against U1's 35 V
    absolute maximum (`SCHEMATIC-PLAN.md` §2, still open).
- The title blocks are blank and the `#PWR` references repeat from sheet to sheet
  (Konnect numbers them per file). Neither upsets ERC or the netlist; annotate and fill the
  title blocks in the KiCad GUI.
- Some value text sits over its symbol (Konnect can't move field text). Legible, untidy.
- Nobody but the checker has reviewed it.

## State

2026-10-25: all six sheets drawn. `check_schematic.py`: matches plan.json, 135 parts,
100 nets. `kicad-cli sch erc`: 0 errors, 0 warnings across all seven sheets (KiCad's
default ignores: single global label, four-way junction, SPICE, footprint filter).

2026-10-25, layout first pass (`build_board.sh`):

- **Placement and swap check:** all 139 footprints placed; `xlr_swap_check.py` OK for J5,
  J6 and J7.
- **Fanout:** 110 of 112 plane pads fanned out.
- **Routing:** 1194 track segments and 229 vias after three Freerouting runs.
- **DRC with schematic parity:** 0 errors, 0 parity, 6 unconnected, 32 warnings.
  - 31 are silkscreen: connector outlines over the edge they overhang, and a few
    references on copper.
  - 1 is the ESP32's footprint differing from the library copy: its built-in antenna
    keep-outs grew to the 4-layer stack.

2026-10-25, hand pass (`scripts/hand/`, above):

- **Made by `hand_pass.sh`'s first five steps** from the 891af62 board in a scratch copy of
  this folder; the board at 40a9471 is that output, unedited.
- **Routing:** 1196 track segments and 225 vias. 395 of them are locked: everything the
  hand scripts drew, and the generator's fanout.
- **DRC with schematic parity:** 0 errors, 0 unconnected, 0 parity, 31 warnings, the same
  kinds as at 891af62 (30 silkscreen, the ESP32 footprint).
- **Pours:** measured 0.500 mm from the nearest pair track, so the pairs' rule is in force.

2026-10-25, the ESP32's underside cleared (`esp32_underside.py`, run on the 40a9471 board):

- **Under the module:** no F.Cu tracks or vias inside its pad rows, apart from the centre
  pad's ground vias. Checked by listing every track and via inside the area, not only by
  DRC.
- **Routing:** 1205 track segments and 227 vias, 447 of them locked.
- **DRC with schematic parity:** 0 errors, 0 unconnected, 0 parity, 28 warnings (27
  silkscreen, the ESP32 footprint).
- **Pours:** still 0.500 mm from the nearest pair track.
- **Not rebuilt from scratch:** a full `hand_pass.sh` run from 891af62 drew one segment
  differently in `complete.py`, and `esp32_underside.py` stopped, as it should
  (Hand pass, above).

2026-10-26, the prototype pass (`power.py` to `silk.py`, then `pcb_sync.py`, run on the
69c0825 board; the BOM; the fab files):

- **DRC with schematic parity:** 0 errors, 0 unconnected, 0 parity, 12 warnings. All 12
  are connector outlines crossing the edge the parts overhang: J1, J4, J5–J7, the ESP32's
  antenna end.
  - **The earlier ESP32 warning is gone.** It was its keep-out shrunk to two layers, not
    grown to four as the first pass's note said (`antenna.py`).
- **Under the antenna:** no copper on any layer at 15 points checked after a zone fill.
  Before, both inner planes were there.
- **Schematic:** `check_schematic.py` matches plan.json, 135 parts, 100 nets, with LCSC
  fields on 129. ERC: 0.
- **`fab.py`:** 126 parts for JLC on 55 lines, J1 and SW3 by hand. Read through: the
  Gerber zip (17 files, impedance sheet included), the BOM and CPL rows, the renders.
  Not uploaded anywhere, so JLC's own checks haven't seen it.
- **`check_lcsc_stock.py`, 2026-10-26 03:10 UTC:** all 55 lines resolve with their MPNs.
  The tightest are SW1/SW2 (553), U7 (538) and J5/J6 (670), enough for 276 boards.
- **Nothing ordered.**

2026-10-26, the USB-C PD input (schematic via plan.py and Konnect; `pd.py` and the stages
after it in `hand_pass.sh`, rebuilt from the 69c0825 board):

- **Schematic:** `check_schematic.py` matches plan.json, 152 parts, 107 nets. ERC with every
  check on: 0.
- **DRC with schematic parity:** 0 errors, 0 unconnected, 0 parity, 12 warnings, the same
  connector outlines over the edge as before.
- **`fab.py`:** 141 parts for JLC on 58 lines, J1 and SW3 by hand.
- **`check_lcsc_stock.py`, 2026-10-26:** all 58 lines resolve with their MPNs. U9 (C7471904)
  11,988, U10 (C5210749) 6,007, L2 (C167965) 9,815. Still SW1/SW2 (553) the tightest, enough
  for 276 boards.
- **Board:** looked at on both layers round the buck and round U9.
- **Not run:** nothing has negotiated with a charger. The firmware's only change is the
  web page calling the reading "Supply", not "DC in"; host tests pass, and it wasn't
  rebuilt.
- **Nothing ordered.**
