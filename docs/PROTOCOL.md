# The Interspace / Hive display protocol

What goes down the XLR between an Interspace Industries (or Hive Industries, the same
range under its sister company's name) timing controller and its numeric displays, and
what the same thing looks like on Ethernet. Everything this board sends or decodes is
in here. Nothing on this page has been checked on our own bench yet: see
[§7](#7-what-is-not-known-yet) for what still has to be measured before the board is
laid out.

## 1. Where this comes from, and how far to trust it

| Source | What it gives | Trust |
|---|---|---|
| Interspace, *Numeric Displays User Manual* (dated 2026-10), pp. 7–8 | XLR pinout, serial settings, the 3-byte frame, colour codes, minus sign, brightness reset | The manufacturer, published for "external control systems such as Crestron". Highest. |
| Interspace, *CDEther* manual (June 2025) | UDP broadcast on 36700, DHCP, the module's web UI | Manufacturer. |
| Interspace, *CDTap* manual (2026-05) and *CDV* manual (2024-10) | Controller output budget, colon behaviour, the video box | Manufacturer. |
| Irisdown Countdown Timer 2.0.17's network output (studied 2026-09-13), and Irisdown's own *Remote Control Protocol* document (v2.0.10.0) for TCP 61002 | The same 3 bytes as Irisdown sends them on 36700, overtime encoding, clamp range, the `IDCT:` packet on 61003 | A widely used sender. It shows what Irisdown sends, not what a display accepts. |
| [nohatman/presentation-timer](https://github.com/nohatman/presentation-timer/tree/main/tools/cdether-bridge) `tools/cdether-bridge` | Frames driven through a real CDEther into a real Hive display | Someone else's rig, physically checked, written up carefully. Good for what it covers. |

Where the sources overlap they agree byte for byte.

## 2. The XLR link

| XLR pin | Carries |
|---|---|
| 1 | Ground: the return for both data and power |
| 2 | RS-232 data, controller → display only. Nothing comes back. |
| 3 | DC power for the display, nominally 12 V (the manual allows 12–15 V) |

- **9600 baud, 8 data bits, no parity, 1 stop bit, no handshaking.**
- The manual says "standard RS-232", the level a Crestron serial port drives, so a real
  RS-232 driver (±5 V or more) is what a display expects. Whether Interspace's own
  controllers drive bipolar levels or 0/+12 V is not stated: see §7.
- **The Maxi display (CDD5i) is different**: it runs on 24 V, put onto pin 3 by an inline
  Power Input Module next to the display. **24 V on any other display destroys it.** This
  board never puts more than its 12 V input on pin 3, and refuses to power its outputs at
  all if the input is over 16 V (see the schematic plan).
- **Cable**: standard 3-pin mic cable, up to 100 m from controller to display (Interspace
  suggest planning for 80 m). That is long for single-ended RS-232. It works at 9600 baud
  because the bit time (104 µs) is long against the cable's RC.
- **Fan-out**: a controller has two outputs. One output can run two Standard and two Mini
  displays through Interspace's splitter; a Big display needs an output to itself. The
  CDTap's spec is "RS232 and nominal 12V power (max 400mA)" for the unit.
- The CDEther receiver's supply is specified as "12V DC (300mA min)" for one display,
  which is the best figure published for what a single display draws. Measure it (§7).

## 3. The frame

Three bytes, sent back to back:

| Byte | Meaning |
|---|---|
| 0 | the left pair of digits: minutes, or hours in clock mode |
| 1 | the right pair: seconds, or minutes in clock mode |
| 2 | colour / state |

**Digits are BCD with the nibbles swapped.** The *low* nibble is the left digit and the
*high* nibble the right digit, the reverse of textbook packed BCD. So 12 is `0x21`, 59 is
`0x95`, and 12:34 is `21 43`.

**Byte 2:**

| Value | Meaning | Evidence |
|---|---|---|
| `0x01` | green | manual, Irisdown, rig |
| `0x02` | red | manual, Irisdown, rig |
| `0x03` | amber | manual, Irisdown, rig |
| `0x04` | display off (blank) | rig |
| `0x00` | off / black | Irisdown sends it in BLACK mode; not seen on a display by anyone who wrote it down |

**Anything else is forbidden.** The nohatman rig sent one undocumented byte-2 value and
the display stayed dimmed afterwards: retained configuration, not a one-frame glitch. The
brightness reset in §4 brought it back. The firmware's encoder can only produce the five
values above, and the decoder treats anything else as a bad frame (`i2frame.h`).

**Minus sign.** Nibble `0xA` in the leftmost digit position is a minus sign, for overtime
from −0:01 to −9:59. −1:23 red is `1A 32 02`; −0:05 is `0A 50 02`. Interspace's manual
says this, and Irisdown builds it the same way (it ORs `0xA` into the tens-of-minutes
nibble). Nobody has written down seeing it on a display yet.

**Range.** Four digits: 00:00 to 99:59, and −9:59 at the bottom. Irisdown clamps to
[−599 s, 5999 s] before encoding, and so do we. Longer timers have to change units
(show hh:mm) rather than wrap.

**Worked frames:**

| Display | Bytes |
|---|---|
| 12:34 green | `21 43 01` |
| 10:32 amber | `01 23 03` |
| 99:59 green | `99 95 01` |
| 89:59 green | `98 95 01` |
| 0:59 red | `00 95 02` |
| −0:05 red | `0A 50 02` |
| −9:59 red | `9A 95 02` |
| off | `00 00 04` |

**What the display does by itself:**

- It blanks a leading zero in the first position: 09:05 shows as 9:05 (rig).
- It colours its own colon: red while the digits are green or amber, green when the
  digits go red (CDTap manual).
- It does not check what it is sent. The manual's own test frame `84 36 01` shows "48:63".
  Validation is the sender's job.
- It keeps no time. The manual says to send the time every second.

## 4. Service frames

Interspace document two, for older displays whose yellow drifts because their brightness
setting was lost:

| Bytes | Resets |
|---|---|
| `F8 FF 41` | 75 mm (Big, CDD3i) display |
| `F8 FF 40` | 25 mm (Standard, CDD1i) display |

The CDTap and CDTouch have these on their Tools screen. `F8` can never be a valid time
byte (its right digit would be `F`), which is presumably how a display tells them apart.
The web UI offers them behind a confirmation, never automatically.

## 5. Timing and framing on the wire

- There is no sync byte and no checksum. A display must find the frame boundary from the
  gap between frames. So **send all three bytes in one UART write** (3.1 ms at 9600 8N1)
  and leave plenty of idle time after them.
- Interspace say once a second. Irisdown sends every 100 ms. Both work, because Irisdown
  feeds real displays through CDEther receivers every day.
- This board sends **on every change, plus a refresh at least once a second, and never
  more than 10 frames a second** (`I2FRAME_MIN_GAP_MS`). Sending on the change, rather than
  on a free-running 1 Hz tick, keeps the display within a few ms of the true second.
- The receive side (the XLR input, for mirroring a CDTap) treats ≥ 5 ms of idle line as a
  frame boundary and drops partial frames.

## 6. The same thing on Ethernet

**UDP 36700, the native format.** The CDEther sender is an off-the-shelf serial-to-Ethernet
module. It broadcasts the controller's serial bytes, unchanged, to `255.255.255.255:36700`;
the receiver replays them onto its XLR. One frame per datagram, 3 bytes of payload.
The CDTap has the sender built in, and the CDV (Interspace's HDMI box) has a receiver.
Irisdown and StageTimer2 both broadcast it.

- Irisdown sends it every 100 ms from source port 61003, and only ever to the limited
  broadcast address.
- The CDEther's web UI (pre-2025 units: user `i2adm`, password `i2adm`; later units have
  it on a sticker) can be switched from DHCP to a fixed IP. Interspace warn that changing
  its login can brick it.
- This board sends the same datagram alongside each XLR frame, so a CDEther receiver or a
  CDV on the LAN follows it. It can also *listen* on 36700 and mirror whatever a CDTap,
  Irisdown or StageTimer2 is sending.

**UDP 61003, `IDCT:`.** A 20-byte ASCII packet Irisdown also broadcasts: sign, six-digit
seconds, display id, colour and blink fields that Irisdown never fills. Which, if any,
Interspace hardware listens to it is unknown. This board does not send it in the first cut.

## 7. What is not known yet

These have to be settled on a bench with a real controller and displays before the
board's output stage is committed. Each has a test in `docs/BENCH-PLAN.md`.

1. **Line levels from a CDTap.** Bipolar RS-232, or 0/+12 V? Scope pin 2 against pin 1,
   idle and during a frame. It decides nothing about compatibility (a proper RS-232 driver
   works with either kind of receiver, and the manual says Crestron works), but it tells us
   how hard the displays are driven at 100 m.
2. **What a display draws**, per model, at each colour, with all segments lit (88:88), and
   at switch-on. This sets the eFuse limits.
3. **Connector genders** on the controller's outputs and on each display's input, and what
   the Maxi's "reversed XLR" means in practice.
4. **How a controller sends Flash and Off.** Capture both from a CDTap (on the XLR with a
   USB-RS-232 adapter on pin 2, or on UDP 36700 from its built-in CDEther).
5. **What a display does when data stops**: hold the last frame, blank, or show something,
   and after how long.
6. **`0x00` vs `0x04`** for off: does `0x00` blank a display? Irisdown relies on it.
7. **The minus nibble on a display**: send `1A 32 02` and look.
8. **Load**: how far a 3.3 V RS-232 driver's ±5.4 V swing sags with four displays on one
   output at 80 m, and whether every display still reads it.
