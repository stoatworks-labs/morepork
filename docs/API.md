# Web UI API

Served by `firmware/components/webui` on port 80, on every interface. `webui.c`,
`www/index.html` and this page change together.

**No authentication yet.** Anyone who can reach the box can drive its displays, as with
a CDTap's built-in CDEther. A setup password comes before the box goes near a show.

## Endpoints

| | |
|---|---|
| `GET /` | the page |
| `GET /api/state` | the state, below |
| `POST /api/cmd` | one command as a JSON body. `{"ok":true}`, or 400 with `{"error":"…"}` |
| `GET /ws` | WebSocket. The box pushes the state every 250 ms; send commands as text frames |

## Commands

Every command is an object with `cmd`. Outputs are numbered `0` (A) and `1` (B).

| `cmd` | Fields | Does |
|---|---|---|
| `go`, `pause`, `toggle`, `reset` | | the timer |
| `jog` | `ms` | add time to the target (negative takes it away) |
| `duration` | `ms` | set the target, keeping the elapsed time |
| `config` | `direction` (`down`/`up`), `amber_ms`, `red_ms`, `past_zero` | any subset |
| `source` | `out`, `source` | `timer`, `clock`, `xlr_in`, `udp_in` or `off` |
| `power` | `out`, `on` | the output's 12 V (refused anyway outside 10.5–16 V in) |
| `identify` | `on` | the displays spell out the box's IP address |
| `flash` | `count` (1–20) | flash the outputs |
| `brightness_reset` | `out`, `size` (`25mm`/`75mm`) | Interspace's reset for older displays |
| `utc_offset` | `s` | local time offset for clock mode; the page sends the browser's |
| `wifi` | `ssid`, `password` | join a network (an empty `ssid` forgets it) |

## State

```json
{
  "timer": { "state": "running", "display_s": 583, "remaining_ms": 582140,
             "colour": "green", "over": false, "direction": "down",
             "duration_ms": 600000, "amber_ms": 180000, "red_ms": 60000, "past_zero": true },
  "outputs": [ { "source": "timer", "want_power": true, "powered": true, "fault": false,
                 "current_ma": 212, "frame": "90 34 01" } ],
  "identify": false, "vin_mv": 12040, "vin_ok": true, "utc_offset_s": 3600,
  "inputs": { "xlr_age_ms": null, "udp_age_ms": 80, "udp_src": "192.168.1.20", "bad_frames": 0 },
  "net": { "hostname": "morepork-3fa2", "eth_link": true, "eth_ip": "192.168.1.42",
           "wifi_configured": false, "wifi_ip": "", "time_set": true }
}
```

`current_ma` is from the eFuse's IMON (typical gain, `board.h`), `-1` if the ADC read fails. An `*_age_ms` of `null`
means that input has never been heard. `frame` is the last frame sent on that output, in
hex.
