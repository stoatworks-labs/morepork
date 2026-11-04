# Bench plan: settling the driver tech

Before the Rev A layout, a session with a real Interspace or Hive controller (CDTap or
CDTouch) and at least one of each display we can borrow. It answers the open questions
in `PROTOCOL.md` §7. Write every result into that page, with the date and the kit's model
and firmware, and say which ones were seen and which ones were inferred.

**Kit:** the controller, displays, two 1 m and one long (50–100 m) mic cable, an XLR
breakout (pins 1/2/3 to 4 mm or screw terminals), a scope, a bench supply with a current
readout, a USB-RS-232 adapter with a real RS-232 receiver (not TTL), a laptop on the same
LAN as the controller.

**Never fuzz a display.** Only send frames from `PROTOCOL.md` §3–4. One unknown value has
already left a display dimmed for someone else.

## 1. Line levels (PROTOCOL §7.1)

Controller running a countdown into one display on a 1 m cable, breakout between them.
Scope pin 2 to pin 1: idle level, mark/space levels, rise and fall times, and the gap
between frames. Then on the long cable at the display end. Repeat with no display
connected, to get the unloaded swing.

## 2. Display current (§7.2)

Bench supply at 12.0 V into pin 3 of each display, data from the laptop
(`tools/frame.py send --serial …`) through the RS-232 adapter on pin 2:

- `88 88 01`, `88 88 02`, `88 88 03` (all segments, each colour), steady state;
- `00 00 04` (off);
- inrush at switch-on (scope across a 0.1 Ω shunt).

Then at 15.0 V. This sets the eFuse ILIM and dVdT and the PSU rating.

## 3. Connector genders (§7.3)

Photograph the controller's outputs, every display's input, the Mini's fixed lead and a
Maxi PIM if one is around.

## 4. Flash and Off (§7.4)

Listen on UDP 36700 while the CDTap's built-in CDEther broadcasts
(`python3 -I tools/frame.py listen` decodes it):
press Flash, Off, Pause, the colour overrides, count past zero, time of day. Record every
distinct frame and its cadence. Cross-check one sequence on the XLR with the RS-232 adapter.

## 5. Loss of data (§7.5)

Send `21 43 01` once a second, stop, and time how long until the display changes, if it
does. Then the same at 10 Hz.

## 6. Load and distance (§7.8)

Once a board (or a breadboard MAX3232 at 3.3 V) exists: four displays on one output
through a splitter, at 80 m. Scope the swing at the far end. Every display must follow a
1 Hz countdown for ten minutes with no wrong digit.

## 7. The undecided bytes (§7.6, §7.7)

Only after 1–6. Send `00 00 00` (does it blank?), then `1A 32 02` (does it show −1:23 in
red?). Stop if a display does anything else. The brightness reset (`F8 FF 41` or `40`) is
the recovery.
