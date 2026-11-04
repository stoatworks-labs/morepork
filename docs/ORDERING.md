# Ordering a Rev A prototype batch

Checked 2026-10-26. Stock moves, so run the stock check (below) on the day you order.
Nothing has been ordered.

Nothing here has been built. The design passes every check that can be run without
hardware: DRC with schematic parity (0 errors, 0 unconnected, 0 parity), ERC (0),
`check_schematic.py` (the drawing is the plan), and `fab.py`'s own consistency checks.
That is all it has passed. The first boards are the test.

## Before you pay

1. **Settle the XLR genders**, or decide to live with them. `docs/BENCH-PLAN.md` §3 is
   where they get settled. The board is drawn with the outputs (J5, J6) female and the
   input (J7) male.
   - **A wrong gender is a re-route, not a swap at assembly:** the two genders' pads
     aren't in the same place (`hardware/rev-a/README.md`, "XLR genders").
2. **Have someone review the layout.** Nobody has. Most of it is still autorouted.
3. **Make the files fresh and re-check stock:**

   ```bash
   python3 -I hardware/rev-a/scripts/fab.py
   python3 -I hardware/rev-a/scripts/check_lcsc_stock.py hardware/rev-a/fab/morepork-rev-a-jlc-bom.csv 5
   ```

   It asks JLCPCB's own parts library, the stock an assembled order is built from. On
   2026-10-26 every line resolved, with its MPN. The tightest lines:

   | Ref | Part | LCSC | JLC stock 10-26 | Note |
   |---|---|---|---|---|
   | SW1, SW2 | E-Switch TL3342F160QG | C2886898 | 553 | F260QG (C2886894) and F450QG (C2886897) fit the same footprint |
   | U7 | ST25DV04K-IER6C3 | C2908287 | 538 | the -IER8C3 the symbol names has none; this grade is rated to 85 °C, not 105 |
   | J5, J6 | Neutrik NC3FAAH2 | C368522 | 670 | the NC3FAH2 has none; Neutrik calls the layout 100 % compatible |
   | J7 | Neutrik NC3MAH | C5154126 | 1,538 | |
   | U8 | TI TRS3232ECDR | C2867695 | 3,345 | 0–70 °C grade, the only one JLC lists |

## PCB (JLCPCB)

Upload `hardware/rev-a/fab/morepork-rev-a-gerbers.zip`.

| Option | Set it to | Why |
|---|---|---|
| Layers | 4 | F.Cu signal, In1 GND, In2 3V3, B.Cu signal |
| Size | 140 × 90 mm (read from the Gerbers) | |
| Thickness | 1.6 mm | |
| Stack-up | JLC04161H-7628 | the stack the Ethernet and USB pairs were sized for |
| Impedance control | Yes | `impedance-requirements.jpg` in the zip: 100 Ω Ethernet, 90 Ω USB, both on L1 over L2 |
| Surface finish | ENIG | 0.5 mm-pitch LQFP (W5500) and the ST25DV's DFN; flatter than HASL |
| Min via hole / diameter | 0.2 mm / 0.45 mm | the Fine and USB vias. The ESP32 module's footprint also has 36 0.2 mm holes, in its ground pad. Not the free 0.3 mm option |
| Min track / space | 0.1 / 0.1 mm | the Fine class, at 0.5 mm-pitch pins |
| Via covering | Epoxy filled & capped, if offered; tented otherwise | the holes in the ESP32's ground pad. Unfilled, solder wicks down them |
| Copper | 1 oz outer, 0.5 oz inner (the stack-up's own) | |
| Order number | specify a location, or pay to remove | |

Put this in the order remarks, because fabs raise engineering queries about it:

> *Copper keep-outs under the ESP32 antenna and under the NFC coil are intentional. The NFC
> coil (AE1) is copper drawn in its footprint on L1 and L4, joined through one plated hole;
> on L4 the whole spiral is one pad, under solder mask. Impedance control as in
> impedance-requirements.jpg.*

## Assembly (JLCPCB PCBA)

**Standard** PCBA, top side, because five of the parts are through-hole: J2, J3 and
J5–J7. JLC solders those by hand from its own stock. Upload these from
`hardware/rev-a/fab/`:

- **BOM:** `morepork-rev-a-jlc-bom.csv`, 141 parts on 58 lines.
- **CPL:** `morepork-rev-a-jlc-cpl.csv`.

**Missing from the BOM on purpose:**

- **AE1, TP1, TP2:** bare copper (the coil, two test pads).
- **J1, SW3:** JLC has none in stock. Fit them yourself (below).
- **C36, R31, D15, D16, R45, R46:** DNP by design.
  - **C36** tunes the coil. Fit it after the coil's resonance has been measured
    (`hardware/rev-a/README.md`, "NFC coil").
  - **R31** is the crystal's feedback resistor. Fit it only if the oscillator won't
    start.
  - **D15 and D16** are TVS diodes on the outputs' data pins. Fit them only if the
    TRS3232E's own ESD rating proves not enough in the field (`SCHEMATIC-PLAN.md` §5).
    They break down close to the driver's ±13.2 V absolute maximum.
  - **R45 and R46** are the USB-C CC pull-downs from before the PD input. U9 has its own.
    Fit them only with U9 taken off, which turns USB-C back into plain 5 V.

**In the placement preview, check every part `fab.py` lists as "JLC rotation unchecked".**
On 2026-10-26 that was every diode, LED, IC, connector and both inductors: 23 lines,
36 parts. The resistors
and capacitors carry 0, and four parts carry the rotation Cuckoo's preview needed. Look
for:

- **Polarity:** D1–D14, D17–D19 and the LEDs. D1 and D15/D16 are bidirectional; the rest
  aren't.
- **Pin 1:** U1–U10 (U4 is the ESP32 module) and Y1.
- **Orientation:** the connectors, whose bodies hang over the edge.

Write what each one needed into `parts.csv`'s JLC Rotation column afterwards.

**Rough cost**, from the sourcing pass's figures (`componentPrices`, assumed USD), for 5
assembled boards. It leaves out the PCB, assembly set-up, stencil, attrition and
shipping:

| Item | Per order | Per board |
|---|---|---|
| Parts JLC fits | about $136 | about $27 |
| Extended-part fees (about 31 parts at $3) | about $93 | about $19 |
| Through-hole hand soldering | about $6 | about $1 |
| **Subtotal** | | **about $47** |

The USB-C PD input added about $8 of parts per order (U9 $0.59, U10 $0.84, L2 $0.06 at
JLC's 1-off prices, and pennies of passives) and three extended-part fees.

## Hand-fit parts

From `hardware/rev-a/fab/hand-fit.csv`. Both are through-hole: solder them once the boards
arrive.

| Ref | Part | Where | Note |
|---|---|---|---|
| J1 | Kycon KLDX-0202-AC (2.0 mm DC jack) | DigiKey 2092-KLDX-0202-AC-ND, Farnell 2839856 | DigiKey showed a 20-week lead time on 10-26: check Farnell. **It doesn't lock** (`SCHEMATIC-PLAN.md` §2). CUI PJ-202AH (C7435395, stocked at JLC) is close but its pins are 6.0/3.0 mm, not 6.2/3.2: a footprint change |
| SW3 | C&K PTS645VL58-2 LFS (right-angle tact switch) | DigiKey CKN9116-ND | the identify button on the front edge |

## When they arrive

- **The NFC coil:** measure where it resonates (a loop probe and a VNA, or reading range
  with a phone). It's computed at 14.2 MHz. If it's high, about 3 pF C0G at C36 brings it
  to 13.56 MHz.
- **The LEDs:** D9–D11 run at about 0.5 mA, and D11 at about 0.3 mA. If they're too dim,
  try 470 Ω at R27 and R28 (D9, D10) and 1 kΩ at R29 (D11).
- **USB-C power**, before trusting it with displays:
  - **Chargers:** try a 30 W or bigger PD charger offering 20 V, and one offering 15 V but
    not 20 V. Each should give about 11.9 V on +VDC; the web page's "Supply" reading
    shows it.
  - **Load:** then both outputs at load. Feel U10 and D18.
  - **The edges:** a laptop port should run the logic and leave the outputs off. A charger
    that tops out at 12 V should either work or stay cleanly off.
- **Then the bench session:** `docs/BENCH-PLAN.md`.
