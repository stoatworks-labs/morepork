# Morepork

> **AI-assisted project.** This codebase was created with [Claude](https://claude.com/claude-code)
> (Anthropic), directed and reviewed by a human author.

Morepork is an ESP32-S3 box that drives Interspace Industries (and Hive Industries) presenter
countdown displays over XLR, with a web UI instead of a touch screen. It stands where a
CDTap would: two XLR outputs carrying the displays' serial protocol and their 12 V, plus
the same frames on UDP 36700 for CDEther receivers. Later it follows stagetimer.io and
Ontime, and runs an Irisdown-style timer of its own ([roadmap](docs/ROADMAP.md)).

> **Status: a prototype-ready board design and a firmware skeleton. Nothing has been built
> or run, and nothing has been ordered.**
>
> - **Protocol:** written up from Interspace's own manuals, Irisdown's network output
>   and someone else's rig ([docs/PROTOCOL.md](docs/PROTOCOL.md)). Nothing here has touched a
>   real display. The open questions are in PROTOCOL §7, and the bench session that answers
>   them is [docs/BENCH-PLAN.md](docs/BENCH-PLAN.md).
> - **Schematic:** Rev A, captured in KiCad 10 ([hardware/rev-a](hardware/rev-a/README.md),
>   [PDF](hardware/rev-a/countdown-driver.pdf)): 135 parts on six sheets. It matches its
>   netlist plan exactly (`check_schematic.py`) and passes ERC with no errors or warnings.
> - **Layout:** generated, then hand-finished. The Ethernet and USB pairs are
>   impedance-controlled, the buck is laid out to its datasheet, and the ground is
>   stitched. Nothing is under either antenna on any layer.
>   - **USB-C power:** besides the DC jack, a PD charger offering 15 or 20 V can run the
>     outputs. A PD sink asks for it, a 12 V buck steps it down, and diodes OR it with
>     the jack.
>   - **The NFC coil:** designed, at 4.06 µH computed; its resonance hasn't been measured.
>   - **DRC with schematic parity:** no errors and nothing unconnected.
> - **Fab files:** `fab.py` makes JLC's Gerbers, BOM and CPL. Every part JLC fits was in its
>   stock on 2026-10-26; the two it doesn't stock (the DC jack and the identify button) come
>   from DigiKey. [docs/ORDERING.md](docs/ORDERING.md) has the order, option by option.
> - **Still open:**
>   - Nobody has reviewed the layout.
>   - The XLR genders aren't settled: both footprints are carried on each connector, and
>     settling them is worth doing before ordering.
>   - 36 parts' JLC rotations are unchecked.
>   - The USB-C PD input has never negotiated with a charger.
> - **Enclosure:** v0.1, a printed PA6-GF base, lid and panels with light pipes
>   ([hardware/enclosure](hardware/enclosure/README.md)). Checked in software against the
>   board's geometry and never printed.
> - **Firmware:** it builds for the ESP32-S3, and its pure logic (frame codec, timer
>   engine, views) passes its host tests. None of it has run on a chip.

## What it does (once it exists)

- **Two XLR display outputs.** RS-232 at 9600 baud on pin 2, switched and current-limited
  12 V on pin 3, each with its own source, fault flag and current reading. An input over
  16 V keeps them dark, because 24 V kills every display but the Maxi.
- **An XLR input** from a CDTap or CDTouch, to mirror it or put it on the network.
- **UDP 36700** out and in, the CDEther format, so CDEther receivers and Interspace's CDV
  follow the box, and the box can follow a CDTap, Irisdown or StageTimer2.
- **A local timer**: count down or up, pause, jog, amber/red thresholds, count past zero,
  time of day, flash.
- **Setup with no screen**: Ethernet with mDNS (`morepork-XXXX.local`), USB-C as a
  network adapter (192.168.7.1, CANary's `usbnet`), and later BLE and an NFC tag. Hold the
  identify button and the displays spell out the box's IP address.

## Layout

```
docs/PROTOCOL.md               the display protocol on XLR and UDP, sources, open questions
docs/BENCH-PLAN.md             the bench session that settles the open questions
docs/ROADMAP.md                stagetimer.io, Ontime, the hosted timer, setup routes
docs/API.md                    the web UI's commands
docs/ORDERING.md               ordering a Rev A prototype batch from JLCPCB, option by option
hardware/rev-a/                Rev A: KiCad project, its PDF, SCHEMATIC-PLAN.md (the reasoning)
  scripts/plan.py                the netlist the schematic is drawn from -> plan.json
  scripts/check_schematic.py     proves the drawn schematic is the plan (kicad-cli netlist)
  scripts/build_board.sh         generated the first pass (sync, setup, place, swap check, route, DRC); frozen
  scripts/hand/                  the hand pass on top of it: pairs, last connections, buck, stitching, coil, silk
  scripts/nfc_coil.py            the NFC coil's geometry and inductance; nfc_coil_footprint.py draws it
  parts.csv                      every part's LCSC number and MPN, and who fits it
  scripts/fab.py                 Gerbers, JLC BOM and CPL, review PDFs -> fab/ (git-ignored)
  scripts/check_lcsc_stock.py    the BOM against JLCPCB's live stock
hardware/lib/countdown.pretty  project footprints (the NFC coil)
hardware/enclosure/            the printed case: OpenSCAD generated from the board, STLs, 3MF, check.py
firmware/                      ESP-IDF 5.5 project, target esp32s3
  components/i2frame/            the 3-byte frame: encode, decode, receive framing  [host-tested]
  components/countdown/          the timer engine                                   [host-tested]
  components/source/             views, identify, flash, send cadence               [host-tested]
  components/xlr/                UARTs, eFuse enables, IMON/VIN readings
  components/cdether/            UDP 36700
  components/net/                W5500 Ethernet, Wi-Fi station, mDNS, SNTP
  components/usbnet/             USB CDC-NCM, copied from CANary
  components/show/               the output loop: source -> view -> frame -> wire
  components/webui/              HTTP, JSON API, WebSocket, the page
tools/frame.py                 send and listen to frames from a laptop, for the bench
```

## Build and test

```bash
./run_tests.sh                                  # host tests, no ESP-IDF needed
```

```bash
cd firmware
export PATH=/opt/homebrew/opt/python@3.12/bin:$PATH   # ESP-IDF won't run on Python 3.14
. ~/esp/esp-idf/export.sh                              # ESP-IDF v5.5.5
idf.py build
```

The first build fetches `espressif/mdns` and `espressif/esp_tinyusb` from the component
registry. `dependencies.lock` is committed, so later builds get the same versions.

There's no CI. The host tests are the only automated check, and they're run by hand.

## Licence

The board is CERN-OHL-S-2.0, the enclosure and the docs are CC-BY-SA-4.0, and the firmware,
tools and scripts are MIT. [LICENSE](LICENSE) says which files are which. The Stoatworks Labs
name and mark aren't covered by any of it.

Interspace, Hive, CDTap, CDEther, Irisdown, StageTimer2, stagetimer.io and Ontime belong to
their owners. They're named here only to say what Morepork talks to. It isn't affiliated
with any of them, and none of them has seen it.
