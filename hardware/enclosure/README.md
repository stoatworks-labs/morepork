# Morepork enclosure

A printed box for the Rev A board: a base and a lid that clamp the board at its four holes,
a front panel screwed to the three XLRs, a rear panel, and seven light pipes. The XLRs, the
identify button and the LEDs come out of the front; DC, Ethernet and USB-C out of the back.
RESET and BOOT are flexures in the lid, and the NFC tap spot is marked on it.

| | |
|---|---|
| Fits | Morepork Rev A (`hardware/rev-a/countdown-driver.kicad_pcb` at 46a8e7e), 140 × 90 × 1.6 mm |
| Size | 145.6 × 98.5 × 35.9 mm; 158.2 mm wide over the strap loops; feet add their own height |
| Parts | base, lid, front panel, rear panel; seven light pipes (three straight, two pairs) |
| Fixings | 4 × M3 × 10 screws from underneath (three steel into heat-set inserts, one nylon into a tapped hole beside the NFC coil); 6 × Neutrik A-SCREW-1-8 for the XLRs; 4 stick-on feet |
| Mass | base 43.1 g, lid 60.4 g, front panel 8.9 g, rear panel 8.8 g, solid, at 1.14 g/cm³ (Bambu's PA6-GF profile); the seven pipes 0.2 cm³ together |
| Material | PA6-GF for the base, lid and panels; clear PETG or PC for the pipes. Nothing carbon-filled |

![The case](preview_case.png)
![From the rear](preview_case_rear.png)
![The board in the base, lid off](preview_open.png)
![Exploded](preview_exploded.png)

Status: **v0.1, modelled and checked in software against the board's own geometry and
stand-ins drawn from the connectors' drawings. Nothing has been printed, sliced or
test-fitted, and no Rev A board exists yet to fit it to.** Every number marked **[?]** is one
I couldn't verify.

---

## The faces

Seen from the front, the board's front edge (the XLRs) is the front panel's inside face and
its rear edge the rear panel's. That is how `place.py` laid the board out: every panel part's
front sits on the board edge, the USB-C 0.8 mm past it.

| Face | What comes through it |
|---|---|
| Front panel | J5 OUT A, J6 OUT B, J7 IN (XLR), left to right; SW3, the identify button (ID); a light pipe pair beside each output, FLT (D5/D7, red) and ON (D6/D8, green); ST, NET and PWR (D9–D11) right of SW3 |
| Rear panel | seen from behind, right to left: J1 DC IN, J3 LAN (RJ45), J4 USB-C |
| Lid | RESET (RST) and BOOT tongues over SW1 and SW2; the NFC tap ring over the coil; the name |
| Underside | four screw heads, four foot recesses, a second NFC mark, the version |
| Sides | a loop each side, 26 × 3.5 mm, for a 25 mm hook-and-loop strap or cable ties |

## How it goes together

1. **Inserts.** Press an M3 heat-set insert into the lid's posts at H1, H3 and H4 (the three
   away from the NFC coil), flush with the post's end. Tap H2's post M3 by hand: it takes a
   nylon screw, so there is no metal beside the coil.
2. **Front panel.** Put it over the XLRs' noses and SW3's plunger, and screw it to each XLR
   with two A-screws (2.9 × 8 mm self-tappers into the flange's ears). Snug, not tight: they
   cut their own thread in the Neutrik housing.
3. **Light pipes.** Push them in from the front until their heads sit in the counterbores.
   In each pair the L-shaped one goes first, bar at the top, its leg reaching over the far
   LED; then the straight one under it, which holds it up. They are a press fit **[?]**: a
   drop of glue if they come out.
4. **Rear panel.** Hold it against the rear connectors (USB-C goes 0.8 mm into its opening).
   It can't go on after the board is in: USB-C stands into it.
5. **Into the base.** Lower the board with both panels on it straight down into the base:
   the panels' feet go between the floor's lips and their ends into the side walls' slots,
   and the board sits on four bosses.
6. **Lid.** Lower it straight down. Its side walls take the panels' ends, its skirt goes
   over the base's walls, the front panel's top goes up into a rebate in the roof and the
   rear panel's between two lips.
7. **Screws.** Turn it over. Steel M3 × 10 socket caps at the three holes with inserts, the
   nylon one at H2, the hole next to the underside's NFC mark. Stick the feet in their
   recesses.

`check.py` tests every move in that list: each panel and pipe sliding on, the board with its
panels going into the base, and the lid going on, with nothing in the way.

## How it holds the board, and the plugs

The case splits at the board's underside. The base's four bosses (Ø7) carry the underside
round the holes, and the lid's four posts (Ø6.8) come down on the top round them, with the
screws pulling them together through the board. Nothing else touches the board: the side
walls stand 0.3 mm off its sides, the panels 0.5 mm off its front and rear edges, and the
lid and base 0.15 mm apart at the joint, so the posts and bosses clamp the board and not the
walls on each other.

A plug pushed into an XLR pushes the connector back. Its flange is screwed to the front panel,
so the screws carry the push into the panel, and the panel sits in slots in both side walls
and between lips on the floor, with its top in the roof's rebate. A cable pulled the other
way pulls the flange against the panel's inside face. The rear connectors are held by their
own pins and the board's clamp. J1's square face sits against the rear panel's inside face
round its round opening, so a DC plug pushed in is backed by the panel too.

![Sections](check_sections.png)

## XLRs: both genders

KiCad's footprints take either a Neutrik NC3FAH2/NC3FAAH2 (female, fitted on J5 and J6) or
an NC3MAH (male, J7), and the genders aren't settled. Neutrik's drawings give both the same
A-series front, so one panel serves either:

| | |
|---|---|
| Nose | Ø21.9 (+0/−0.5), 2.7 mm past the flange's face |
| Flange | 12.8 mm left of and above the axis, 12.5 right of and below; on the board's front edge |
| Axis | 12.5 mm above the PCB's top face, the housing standing on the PCB **[?]** |
| Ears | two, top-left and bottom-right seen from the front, on a 19.8 mm square round the axis, Ø2.35 for Neutrik's 2.9 mm self-tapper |
| Panel cut-out (Neutrik) | Ø22 minimum, screw holes Ø3.2 on the 19.8 square |
| This panel | Ø22.4 and Ø3.4 (PA6-GF holes print small), 2.5 mm thick, so the nose stands 0.2 mm proud |

A-SCREW-1-8 is 2.9 × 8 mm with a pan head: 5.5 mm of it goes into the ear past the 2.5 mm
panel **[?: the ear's depth]**. The roof stops at the panel's face, and nothing of the case
stands in front of the panel across any flange, from the board up past the roof: a thumb gets
to a female's latch from the front or above, and a plug body up to Ø22 clears.

## The rear

| | Face | Opening |
|---|---|---|
| J1 DC (Kycon KLDX-0202-AC) | on the board edge | Ø10.5, centred 6.4 mm above the PCB, for a plug moulding up to Ø10 **[?]** |
| J3 RJ45 (HanRun HR911105A) | on the board edge | the 15.88 × 13.5 face + 0.25 mm all round |
| J4 USB-C (HRO TYPE-C-31-M-12) | 0.8 mm past the edge | the 8.94 × 3.26 shell + 0.25, then a 12.85 × 7.0 relief from the receptacle's face out, so an overmould up to 12.35 × 6.5 **[?]** seats right in |

The rear panel is 2.0 mm thick: USB-C is 0.8 mm proud, which leaves its face 1.2 mm inside the
panel's, and the relief lets a plug's moulding in to it.

## RESET and BOOT

SW1 and SW2 (E-Switch TL3342F160QG, 1.54 mm to the actuator, 1.6 N) sit 26.8 mm below the lid's
top, side by side, 6.2 mm apart. Each has a 5 × 20 mm tongue cut out of the roof, joined at its
rear end, where only the roof's outer 0.8 mm is left for 5 mm: the hinge. A Ø3 post hangs
from each tongue to 0.15 mm above its actuator. The two tongues share the slot between them.
A dimple marks each, with RST and BOOT in front.

Because the post is long, its foot moves along the tongue as the tongue tips: about
0.6 mm at full travel (0.15 gap + 0.25 travel **[?]**), across a round actuator. The tongue is
long to keep that small. Pressing takes the switch's 1.6 N plus a little for the hinge.

## The identify button

SW3 (C&K PTS645VL58-2, right-angle) puts a round Ø3.14 plunger 3.12 mm past the board edge.
It goes through a Ø3.74 hole in the front panel and stands 0.62 mm proud, between the bumpers.
Its square boss, 0.25 mm past the edge, sits in a pocket in the panel's inside face.

## The LEDs

All seven are 0603s on top, 2.5–7 mm behind the front panel's inside face. Each has a 2 mm
square pipe from flush with the panel's face to 0.3 mm above it, where a 45° face turns the
light out through the panel. D5 and D6 (and D7 and D8) are one behind the other, so their
pipes share a slot: the straight one over the near LED, the L-shaped one above it reaching
back and down over the far one. Heads 4 mm wide sit in counterbores in the panel's face.

Print the pipes in clear PETG or PC. An FDM pipe glows rather than shows a point, which suits
an indicator. Leave them out and the LEDs still show, dimly, through the holes.

## NFC and the antenna

The ST25DV's coil (30 × 20 mm, under the lid's rear right) has only plastic above and below
it: no screw, insert or post over its keep-out. The one fixing beside it, H2, is a nylon screw
in a tapped hole. The ring on the lid, with NFC in it, is centred over the coil.

**The tap spot may be too far away [?].** The lid's top is 28.3 mm above the coil, because the
XLRs make the box that tall. That may be past a phone's range. The underside is 7.6 mm
below it, and carries a second mark: try that first. If the top doesn't read, the next version
can step the roof down behind the XLRs (the RJ45 is the next tallest part, 13.5 mm).

The ESP32-S3's antenna is at the board's right edge. The right wall stands 1.3 mm off the
board there instead of 0.3, for a millimetre past each end of its keep-out. No metal is within
20 mm of the keep-out: the nearest is H4's insert and screw, and H2's screw, 14 mm away, is
nylon. PA6-GF is glass-filled, which is fine; don't use a carbon-filled filament for
any part.

## Walls and clearances (PA6-GF)

| | mm |
|---|---|
| Side walls, roof, floor | 2.5 (six 0.42 mm lines) |
| Front panel | 2.5: the XLRs' noses stand 2.7 past their flanges |
| Rear panel | 2.0 |
| Bumpers: side walls, floor and rear roof past the panels | 2.0 |
| Board to side walls / to panels | 0.3 / 0.5 |
| Panels between the floor's (and roof's) lips / in the side walls' slots | 0.15 each side / 0.25 each side, 0.15 at the ends |
| Lid to base at the joint; skirt over the base | 0.15; 0.1 |
| XLR cut-out / screw holes over Neutrik's minimum | 0.2 / 0.1 each side |
| Rear openings round the connectors' faces | 0.25 |
| SW3's plunger | 0.3 |
| Light pipes in their holes | 0.05, a press fit **[?]** |
| Tallest part (an XLR, 25.3 above the PCB **[?]**) to the roof | 0.5 |
| Pins under the board to the floor | 1.0 |
| Insert holes | Ø4.0 × 6.5 deep, for M3 × 5.7 inserts **[?: the insert's own figure]** |
| Screw holes / head recesses in the base | Ø3.4 / Ø6.0 × 3.0 |
| Foot recesses | Ø13.5 × 1.0, for 12.7 mm round feet **[?]** |

Every one is a named parameter at the top of `morepork_case.scad`.

## Printing

Nothing here has been sliced.

- **Base: on its floor, as exported.** No supports. The screw-head and foot recesses and the
  underside's labels are on the bed.
- **Lid: on its top, as exported.** No supports. The posts, the button posts (Ø3, 24 mm tall)
  and the skirt stand up from the roof. The labels, the NFC ring, the dimples and the hinges
  (the roof's first 0.8 mm) are on the bed. The strap loops' bars print as 26 mm bridges between
  their end blocks, whose undersides are 45°.
- **Front and rear panels: on their outside faces, as exported.** The labels, the pipe
  counterbores and the USB-C relief are on the bed; the layers over them bridge 1–2 mm.
- **Light pipes: as exported.** The straight ones on their bottoms, the L-shaped ones on their
  tops; every 45° face is up or a 45° overhang. They are small: a brim, or print them with
  something else.
- **PA6-GF, dried.** PLA would do for a fit test.
- One plate: `morepork_case_v0.1.3mf` has all eleven parts as separate objects, the base and
  lid side by side (311.8 mm across both: move them if your nozzle can't reach that far
  **[?]**), the panels in front, the pipes in front of those. Give the pipes their clear filament, or move them to a plate of their own.

## What has been checked

In software only, by `check.py`, against kicad-cli's STL of the populated Rev A board, with
stand-ins from the drawings for the 16 parts KiCad has no model for (the three XLRs, J1, J3,
J4, L1, U7, U9; the coil, holes and test pads have no height):

- Each part is one closed solid, and no two vertices are closer than 0.01 mm.
- No part of the board is inside any part of the case. Closest: SW1 and SW2 to their posts
  0.15 mm; the XLRs to the roof 0.5 mm; SW3 to the front panel 0.18 mm, its plunger 0.3 mm
  round; each LED to its pipe 0.3 mm; U4 to the lid 1.3 mm. The only things touching are the
  XLR flanges and J1's face, on their panels' inside faces, as they should.
- The case touches the board only round its four holes: each post presses 24 mm² of the top
  (32 at H2, whose tapped hole is smaller than an insert's) and each boss holds 29 mm² of the
  underside. Nothing is inside the board. The board's edges are 0.3 mm from the walls and
  0.5 mm from the panels.
- Closed, no two parts overlap.
- Every step of the assembly above: the front panel slides onto the XLRs' noses and SW3's
  plunger, the rear panel onto its three connectors, each pipe into the front panel (each
  pair's straight one after its L-shaped one); the board with both panels and the pipes goes
  into the base straight down; the lid goes on straight down. Nothing is in the way of any.
- Each XLR's nose goes through with 0.25 mm round it and stands 0.2 mm proud; both of its ears
  line up with screw holes (0.25 mm round a 2.9 mm screw), and the screw heads clear
  everything; its flange bears on 220 mm² of the panel. Nothing of the case is in front of the
  panel across a flange, from the board to past the roof, and a Ø22 plug body clears.
- A Ø10 DC moulding, an RJ45 plug the size of the jack's face, and a 12.35 × 6.5 USB-C
  overmould each reach their connector's face, 0.25 mm clear of the panel (the overmould
  0.04 mm at its square corners, against the relief's 0.8 mm radius). They clear each other.
- SW1 and SW2's posts stop 0.15 mm above their actuators; every pipe stands 0.3 mm over its
  LED, flush with the panel's face.
- No metal over or under the coil; every steel screw and insert at least 15 mm from both
  keep-outs; an M3 × 10 gets 5.4 mm of thread in each insert and tapped hole without
  bottoming.
- The STLs are the same solids as the model, lying flat, and re-import into OpenSCAD. The 3MF
  holds the same eleven.

`check_sections.png` shows sections through J5, through D5 and D6's pipes, through SW1's tongue,
through J7 and USB-C, across the front through H3 and H4, and across the middle through the
joint and the strap loops; and, from above, where the case touches the board.

**Not done:** printing, slicing, fitting, any board. In particular:

- the XLRs' axis height and the housing standing on the PCB, and where the flange's face
  really is against the board edge;
- whether A-SCREW-1-8s hold in the ears through a 2.5 mm panel, and how the female latch feels
  with the nose only 0.2 mm proud;
- the heights KiCad has no model for (the RJ45, the DC jack, USB-C, L1, U7, U9), and how far
  the RJ45's and USB-C's pins poke through (2.5 mm assumed);
- whether real DC, RJ45 and USB-C plugs seat through the rear panel;
- the buttons' feel, and whether the RST/BOOT posts' slide matters;
- whether the light pipes stay in and are bright enough;
- the NFC range through the lid and through the floor;
- the ESP32's Wi-Fi range in the box;
- PA6-GF's holes and slots as printed: every fit above is a first guess.

## Rev B

Everything about the board comes from `board_rev_a.scad`, which `board_to_scad.py` writes
from the KiCad board: the outline, every courtyard and its part's height, the pins that poke
through, the panel connectors (from the layout's own datums), SW3's plunger, the LEDs, SW1 and
SW2, the holes, and the coil's and antenna's keep-outs. For a new board:

```bash
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 board_to_scad.py ../rev-b/countdown-driver.kicad_pcb board_rev_b.scad
```

Point the `include` in `morepork_case.scad` (and `preview.scad`) at it, then run `export.sh`,
`check.py` and `previews.sh`. The script stops if the outline isn't a plain rectangle, if a
panel connector faces a side edge or sits inside the board edge, if SW3 has no plunger past
the edge, or if a part has no 3D model and no height in its `FALLBACK` table.

## Files and rebuilding

| File | |
|---|---|
| `morepork_case_v0.1-base.stl`, `-lid.stl`, `-front_panel.stl`, `-rear_panel.stl` | print these, each in its print pose |
| `morepork_case_v0.1-pipe_single.stl`, `-pipe_low.stl`, `-pipe_high.stl` | the light pipes: three, two and two of them |
| `morepork_case_v0.1.3mf` | all eleven on one plate |
| `morepork_case.scad` | the model; every number above is a named parameter at the top |
| `board_rev_a.scad` | the board, generated by `board_to_scad.py`; do not edit |
| `check.py`, `check_sections.png` | the checks and their sections |
| `export.sh`, `plate_3mf.py` | the STLs and the 3MF |
| `preview.scad`, `previews.sh` | the pictures |

```bash
./export.sh
```

```bash
python -I check.py
```

```bash
./previews.sh
```

`check.py` needs OpenSCAD 2021, KiCad 10's `kicad-cli`, and numpy, scipy, trimesh,
manifold3d, rtree, networkx, shapely and matplotlib. `export.sh` needs trimesh (set `PYTHON` to a
Python that has it). Both write into `build/`, which git ignores.

## Sources

- **The board:** `hardware/rev-a/countdown-driver.kicad_pcb`, kicad-cli 10.0.4's STL of it
  with KiCad's own 3D models, and `hardware/rev-a/scripts/layout_lib.py`'s datums.
- **XLRs:** Neutrik's drawings ST-NC3FAH2 index C
  ([PDF](https://www.neutrik.com/media/8292/download/st-nc3fah2.PDF?v=2), from the
  [NC3FAH2 page](https://www.neutrik.com/en/product/nc3fah2)) and NC3MAH
  ([PDF](https://www.neutrik.com/media/8308/download/nc3mah-2.pdf?v=1), from the
  [NC3MAH page](https://www.neutrik.com/en/product/nc3mah)), and the A-SCREW-1-8 listed with
  them (2.9 × 8 mm pan-head self-tapper). Read 2026-11-04.
- **J1:** Kycon KLDX-0202-xC drawing rev D5
  ([PDF](https://www.kycon.com/Pub_Eng_Draw/KLDX-0202-AC%20&%20BC.pdf)): body 9.0 wide,
  10.8 tall, socket Ø6.4 centred 6.4 up. Read 2026-11-04.
- **J3:** HanRun HR911105A, from Handson Technology's copy of the drawing
  ([PDF](https://handsontec.com/dataspecs/connector/RJ-45%20Ethernet-2.pdf)): face 15.88 × 13.5.
  Read 2026-11-04.
- **J4:** HRO TYPE-C-31-M-12 (LCSC C165948): shell 8.94 × 3.26, on the PCB **[?]**.
- **SW1, SW2:** TL3342F160QG per `hardware/rev-a/parts.csv` (1.54 mm, 1.6 N); travel 0.25 mm
  **[?]**.
- **SW3:** KiCad's PTS645 model.
- **L1, U7, U9:** package heights 3.0, 0.6 and 0.8 mm, not read from their drawings **[?]**.

Designed with Claude.
