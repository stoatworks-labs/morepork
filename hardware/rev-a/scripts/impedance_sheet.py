"""Draw the impedance requirement JLC asks for with impedance control, as a JPG (Pillow).

impedance_sheet(path, pairs_json) writes a table of the two pair classes (layer, reference
plane, type, width, gap, target, nets) and a top view of the board with every pair track
on it, read from the board by pair_tracks.py. fab.py puts it in the Gerber zip: JLC's
engineers adjust the width from it. After Cuckoo's (hardware/rev-a/scripts/impedance_sheet.py
there), which drew its corridor by hand; this one draws the tracks themselves.
"""
import json

from PIL import Image, ImageDraw, ImageFont

FAB, STACKUP = "JLCPCB", "JLC04161H-7628"
# class: (width, gap, target, colour, what it is); widths as the hand pass set them
# (scripts/hand/hand_lib.py PAIR_CLASSES), checked against the board's own tracks below
CLASSES = {
    "Eth100": (0.211, 0.185, "100 ohm +-10%", "#d07000",
               "Ethernet TX+/- and RX+/-: W5500 (U5) to the RJ45 (J3), through the PHY passives"),
    "USB90": (0.240, 0.150, "90 ohm +-10%", "#0060c0",
              "USB D+/D-: USB-C (J4) through the ESD array (U6) to the ESP32 module (U4)"),
}


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:                      # Pillow before 10.1
        return ImageFont.load_default()


def impedance_sheet(path, pairs_json):
    data = json.load(open(pairs_json))
    for c, (w, _, _, _, _) in CLASSES.items():
        if data["widths"].get(c) != [w]:
            raise SystemExit(f"{c} tracks are {data['widths'].get(c)} mm on the board, the sheet says {w}: update it")
    x0, y0, x1, y1 = data["board"]
    s = 1600 / (x1 - x0)
    im = Image.new("RGB", (1800, int(720 + (y1 - y0) * s)), "white")
    d = ImageDraw.Draw(im)
    big, mid, small = font(44), font(30), font(24)
    d.text((60, 40), f"Morepork Rev A: impedance control ({FAB})", fill="black", font=big)
    d.text((60, 110), f"Stack-up: {STACKUP}. 4 layers, 1.6 mm, 1 oz outer copper. Both pair classes on L1 only.",
           fill="black", font=mid)
    cols = [60, 250, 410, 900, 1060, 1200, 1400]
    head = ("Signal layer", "Reference", "Type", "Trace width", "Spacing", "Target", "Nets")
    y = 190
    for x, cell in zip(cols, head):
        d.text((x, y), cell, fill="black", font=font(26))
    y += 50
    d.line((60, y - 12, 1740, y - 12), fill="#bbbbbb", width=2)
    for c, (w, gap, target, colour, nets) in CLASSES.items():
        row = ("L1 (top)", "L2 (GND)", "Edge-coupled differential microstrip,|under solder mask",
               f"{w:.3f} mm", f"{gap:.3f} mm", target, c)
        for x, cell in zip(cols, row):
            for k, part in enumerate(cell.split("|")):
                d.text((x, y + 30 * k), part, fill=colour if x == cols[-1] else "black", font=small)
        d.text((cols[2], y + 62), nets, fill="#444444", font=small)
        y += 110
        d.line((60, y - 12, 1740, y - 12), fill="#bbbbbb", width=2)
    d.text((60, y + 10), "Please adjust the trace width to meet each target. The pairs run on L1 over the unbroken L2 "
           "ground plane;", fill="black", font=small)
    d.text((60, y + 45), "the only other copper they touch is a 1 mm USB D- jumper on L4 at the connector, which is "
           "not controlled. Board origin as in the Gerbers.", fill="black", font=small)
    # top view: the board, the parts the pairs join and every pair track, to scale
    ox, oy = 100, y + 120
    P = lambda x, yy: (ox + (x - x0) * s, oy + (yy - y0) * s)
    d.rectangle((*P(x0, y0), *P(x1, y1)), outline="black", width=4)
    for ref, (l, t, r, bt) in sorted(data["parts"].items()):
        l, t, r, bt = max(l, x0), max(t, y0), min(r, x1), min(bt, y1)
        d.rectangle((*P(l, t), *P(r, bt)), outline="#888888", width=2)
        d.text((P(l, t)[0] + 6, P(l, t)[1] + 4), ref, fill="#555555", font=small)
    for c, (w, _, _, colour, _) in CLASSES.items():
        for sx, sy, ex, ey, layer in data["pairs"][c]:
            if layer == "F.Cu":
                d.line((*P(sx, sy), *P(ex, ey)), fill=colour, width=max(3, int(w * s * 1.5)))
    d.text((P(x0, y1)[0], P(x0, y1)[1] + 20), f"{x1 - x0:.0f} x {y1 - y0:.0f} mm, top view. "
           "Orange: Eth100 (100 ohm). Blue: USB90 (90 ohm).", fill="#333333", font=small)
    im.save(path, quality=92)
