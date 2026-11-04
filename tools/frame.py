#!/usr/bin/env python3
"""
Send and listen to Interspace / Hive display frames from a laptop, for the bench
(docs/BENCH-PLAN.md). Stdlib only; --serial needs pyserial.

    frame.py encode 12:34 green               print the bytes
    frame.py send --udp 12:34 amber            one broadcast to :36700 (CDEther)
    frame.py send --serial /dev/cu.usbserial-1 88:88 red --count 10
    frame.py send --udp off | reset-25mm | reset-75mm
    frame.py countdown --udp 10:00             a live 1 Hz countdown, Irisdown thresholds
    frame.py listen                            decode whatever arrives on :36700
    frame.py selftest                          the worked frames from PROTOCOL.md

Like the firmware's i2frame, this can only build the frames docs/PROTOCOL.md lists.
There is no raw-bytes option on purpose: one undocumented state byte has left a
display dimmed (AGENTS.md).
"""
import argparse
import socket
import sys
import time

PORT = 36700
COLOURS = {"green": 0x01, "red": 0x02, "amber": 0x03}
OFF = bytes([0x00, 0x00, 0x04])
RESETS = {"reset-25mm": bytes([0xF8, 0xFF, 0x40]), "reset-75mm": bytes([0xF8, 0xFF, 0x41])}
MINUS = 0xA


def pair(left, right):
    """Nibble-swapped BCD: the LOW nibble is the left digit."""
    return (right << 4) | left


def encode_seconds(s, colour):
    s = max(-599, min(5999, s))
    neg, mag = s < 0, abs(s)
    mm, ss = divmod(mag, 60)
    b0 = pair(MINUS, mm) if neg else pair(mm // 10, mm % 10)
    return bytes([b0, pair(ss // 10, ss % 10), COLOURS[colour]])


def encode_pairs(left, right, colour):
    left, right = min(left, 99), min(right, 99)
    return bytes([pair(left // 10, left % 10), pair(right // 10, right % 10), COLOURS[colour]])


def parse(what, colour):
    """'12:34' / '-1:23' as mm:ss, 'off', or a reset."""
    if what == "off":
        return OFF
    if what in RESETS:
        return RESETS[what]
    neg = what.startswith("-")
    left, _, right = what.lstrip("-").partition(":")
    if not (left.isdigit() and right.isdigit() and len(right) == 2):
        sys.exit(f"not a time: {what!r} (want mm:ss, -m:ss, off, reset-25mm, reset-75mm)")
    if neg:
        return encode_seconds(-(int(left) * 60 + int(right)), colour)
    # Not via seconds: "88:88" is a legitimate all-segments test, and 12:34 in
    # clock mode is hh:mm. Both are just two digit pairs.
    return encode_pairs(int(left), int(right), colour)


def decode(b):
    if len(b) != 3:
        return f"not a frame ({len(b)} bytes)"
    for name, r in RESETS.items():
        if b == r:
            return name
    if b[2] in (0x00, 0x04):
        return "off" + (" (Irisdown BLACK)" if b[2] == 0 else "")
    names = {v: k for k, v in COLOURS.items()}
    if b[2] not in names:
        return f"REFUSED: state byte {b[2]:02x}"
    d = [b[0] & 0xF, b[0] >> 4, b[1] & 0xF, b[1] >> 4]
    sign = ""
    if d[0] == MINUS:
        sign, d[0] = "-", 0
    if any(x > 9 for x in d):
        return "REFUSED: digit nibble > 9"
    left = f"-{d[1]}" if sign else f"{d[0]}{d[1]}"
    return f"{left}:{d[2]}{d[3]} {names[b[2]]}"


def hexs(b):
    return " ".join(f"{x:02x}" for x in b)


class Out:
    def __init__(self, args):
        self.serial = None
        if args.serial:
            try:
                import serial  # pyserial
            except ImportError:
                sys.exit("--serial needs pyserial: python3 -m pip install pyserial")
            self.serial = serial.Serial(args.serial, 9600, 8, "N", 1)
        else:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.dest = (args.dest, PORT)

    def send(self, b):
        if self.serial:
            self.serial.write(b)  # one write: no gap inside the frame
            self.serial.flush()
        else:
            self.sock.sendto(b, self.dest)
        print(f"{time.strftime('%H:%M:%S')}  [{hexs(b)}]  {decode(b)}", flush=True)


def colour_for(left_s, amber_s, red_s):
    return "green" if left_s > amber_s else "amber" if left_s > red_s else "red"


def cmd_countdown(args):
    out = Out(args)
    mm, _, ss = args.duration.partition(":")
    total = int(mm) * 60 + int(ss or 0)
    start = time.monotonic()
    while True:
        remaining = total - (time.monotonic() - start)
        shown = -int(-remaining // 1) if remaining > 0 else -int((-remaining) // 1)
        colour = "red" if remaining <= 0 else colour_for(shown, args.amber, args.red)
        out.send(encode_seconds(shown, colour))
        if shown <= -599:
            break
        # Wake just after the next whole second of the countdown.
        time.sleep(((remaining % 1) or 1) + 0.005)


def cmd_listen(_args):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    s.bind(("", PORT))
    print(f"listening on udp/{PORT}", flush=True)
    while True:
        b, (ip, port) = s.recvfrom(64)
        print(f"{time.strftime('%H:%M:%S')}  {ip}:{port}  [{hexs(b)}]  {decode(b)}", flush=True)


def cmd_selftest(_args):
    vectors = [
        (parse("12:34", "green"), "21 43 01"),
        (encode_seconds(10 * 60 + 32, "amber"), "01 23 03"),
        (encode_seconds(5999, "green"), "99 95 01"),
        (encode_seconds(89 * 60 + 59, "green"), "98 95 01"),
        (encode_seconds(59, "red"), "00 95 02"),
        (encode_seconds(-5, "red"), "0a 50 02"),
        (parse("-1:23", "red"), "1a 32 02"),
        (encode_seconds(-599, "red"), "9a 95 02"),
        (encode_seconds(-600, "red"), "9a 95 02"),
        (parse("off", "green"), "00 00 04"),
        (parse("reset-75mm", "green"), "f8 ff 41"),
        (parse("88:88", "red"), "88 88 02"),
    ]
    bad = [(hexs(got), want) for got, want in vectors if hexs(got) != want]
    for got, want in bad:
        print(f"FAIL: got {got}, want {want}")
    refused = decode(bytes([0x21, 0x43, 0x05]))
    if not refused.startswith("REFUSED"):
        bad.append(("decode 05", refused))
        print(f"FAIL: state 05 decoded as {refused!r}")
    print(f"{len(vectors) + 1} checks, {len(bad)} failed")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def outputs(p):
        p.add_argument("--udp", action="store_true", help="broadcast on udp/36700 (default)")
        p.add_argument("--dest", default="255.255.255.255", help="UDP destination")
        p.add_argument("--serial", help="RS-232 adapter, e.g. /dev/cu.usbserial-1")

    p = sub.add_parser("encode"); p.add_argument("time"); p.add_argument("colour", nargs="?", default="green", choices=COLOURS)
    p = sub.add_parser("send"); outputs(p); p.add_argument("time"); p.add_argument("colour", nargs="?", default="green", choices=COLOURS)
    p.add_argument("--count", type=int, default=1); p.add_argument("--interval", type=float, default=1.0)
    p = sub.add_parser("countdown"); outputs(p); p.add_argument("duration", help="mm:ss")
    p.add_argument("--amber", type=int, default=180, help="seconds left for amber (Irisdown: 180)")
    p.add_argument("--red", type=int, default=60, help="seconds left for red (Irisdown: 60)")
    sub.add_parser("listen")
    sub.add_parser("selftest")
    args = ap.parse_args()

    if args.cmd == "encode":
        b = parse(args.time, args.colour)
        print(f"[{hexs(b)}]  {decode(b)}")
    elif args.cmd == "send":
        out, b = Out(args), parse(args.time, args.colour)
        for i in range(args.count):
            if i:
                time.sleep(max(0.1, args.interval))  # never more than ten a second
            out.send(b)
    elif args.cmd == "countdown":
        cmd_countdown(args)
    elif args.cmd == "listen":
        cmd_listen(args)
    elif args.cmd == "selftest":
        return cmd_selftest(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
