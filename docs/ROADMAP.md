# Roadmap

In order. Each stage leaves the box doing something useful on its own.

0. **Driver tech** (now): the protocol pinned down on a real controller and displays
   (`BENCH-PLAN.md`), Rev A designed and built, the local timer driving both outputs.
1. **stagetimer.io**: the box follows a stagetimer.io room.
2. **Ontime**: the box follows an Ontime server.
3. **A hosted timer**: the box *is* the timer, Irisdown-style, run from a browser.

Setup (§1 below) is needed by all of them and is built alongside stage 0.

The firmware is shaped for this from the start: every stage is a **source** that hands
the frame engine "what should the displays show now" (`components/source/`). The XLR
outputs, the UDP 36700 output, the identify mode and the web UI don't care which source
is live. Each output picks its source, so OUT A can follow stagetimer.io while OUT B shows
the time of day.

## 1. Setup with no screen

The box has no display of its own, and the address it gets from a venue's DHCP has to
reach the person setting it up somehow. Four ways in, any of which is enough:

- **Ethernet.** DHCP, then mDNS as `morepork-XXXX.local` (XXXX from the MAC, also on a
  label). With no DHCP server it falls back to a link-local address, so a laptop cabled
  straight to it still finds it through mDNS.
- **USB.** USB-C as a network adapter (CDC-NCM). The box is 192.168.7.1 and hands the
  laptop 192.168.7.2: browse to `http://192.168.7.1/`. This is CANary's `usbnet`
  component, unchanged, including its 8 s start delay that keeps the port a serial port
  long enough to reflash. It also powers the logic, so setup needs no 12 V supply.
- **Bluetooth.** Espressif's provisioning over BLE (as nanODE does it) to put the box on
  a Wi-Fi network, with a proof-of-possession code on the label.
- **NFC.** The ST25DV tag always holds a URL to the box's current address. Tap a phone and
  the web UI opens. It is written whenever any address changes, so it's right after a
  DHCP renew too.

And one that needs no extra hardware: **hold the identify button** and the connected
displays spell out the IP address, one octet at a time in the right-hand three digits,
amber, two seconds each with a blank between. 192 reads as `1:92` and 1 as `0:01`: the
colon is the display's own and can't be switched off, and the display blanks the leading
zero itself. The displays are the screen the box doesn't have.

The settings the web UI owns: network (DHCP or fixed, Wi-Fi network), which source each
output follows, and each source's own settings below.

## 2. stagetimer.io

[API v1](https://stagetimer.io/docs/api-v1/): HTTPS at `https://api.stagetimer.io/v1/`
and a receive-only Socket.IO stream at `https://api.stagetimer.io` (path
`/v1/socket.io`). Authenticated with a **room ID and an API key**: a room key (from the
room's controller page) or a team key. The API needs a paid licence.

The user enters the room ID and key in the web UI. Then:

- **Connect the Socket.IO stream** (credentials in its `auth`). It sends the room,
  `playback_status`, `current_timer`, `next_timer` and the message state on connect, then
  pushes changes: `playback_status`, `flash`, `room`, `current_timer`, and
  `timers_changed`.
- **`playback_status` gives timestamps, not a countdown**: `running`, `start`, `finish`,
  `pause`, `server_time`, all in Unix ms. The box works out remaining time itself
  (`finish − now` running, `finish − pause` paused), against a clock offset learnt from
  `server_time`. Between pushes it counts on its own, so a dropped connection doesn't
  freeze the displays.
- **Colour** from the current timer's wrap-up (amber/red) settings, **blackout** from the
  room, **flash** from the `flash` event. Check the field names against the live API
  before building on them.
- **Fallback** to polling `get_status` if the socket won't connect. The limit is 100
  requests a minute per room key (shared across a team key), so poll every 2 s and count
  locally in between.
- **TLS**: the ESP-IDF certificate bundle, SNTP set before the first connect, and a clear
  error in the web UI for a wrong key (401) or no licence.
- Socket.IO has no ESP-IDF client. It is Engine.IO v4 framing over a WebSocket
  (`esp_websocket_client`): a small parser, written and host-tested here.

## 3. Ontime

[Ontime's WebSocket API](https://docs.getontime.no/api/protocols/websockets/):
`ws://<host>:<port>/ws` on the same port as Ontime itself, runtime data pushed at least
once a second, `{"tag": "poll"}` for the current state. The timer object carries
`playback` (`play`, `pause`, `armed`, `stop`, `roll`) and the times needed to count.

The user enters the host and port, or picks one found by mDNS if Ontime advertises it
(check). Older Ontime (v2) used port 4001 and a different message shape: support the
current API first, and say so in the UI when a server answers in the old one.

## 4. The hosted timer

The box runs the timer itself, Irisdown Countdown style, from a browser on any device:

- an operator page (presets, go/pause/reset, jog ±1 min, amber/red thresholds, count past
  zero, time of day, blackout, flash);
- a full-screen viewer page (`/view`) for a confidence monitor or a browser source in
  OBS, vMix or Resolume, in the same colours as the displays;
- **Irisdown's TCP remote-control protocol on port 61002** (as Irisdown's own
  *Remote Control Protocol* document describes it), so Bitfocus Companion's
  existing Irisdown module drives the box with no new module. Possibly OSC as well.

This is the local timer that stage 0 already has, grown up. The engine
(`components/countdown/`) is written for it from the start.

## Not planned

- Talking to stagetimer.io or Ontime as a *controller* (sending them commands). The box
  follows them; control stays in their own UIs.
- Any frame outside `PROTOCOL.md` §3–4, whatever a source asks for.
