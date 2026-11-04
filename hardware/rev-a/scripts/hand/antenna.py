#!/usr/bin/env python3
"""
Hand pass: the ESP32 module's antenna keep-out on every copper layer.

The library footprint's keep-out (no copper, tracks, vias or pads under the
PCB antenna and 15 mm past it) is on all copper layers, but the board's copy
had only F.Cu and B.Cu, so the In1 GND and In2 3V3 planes poured solid under
the antenna, which detunes it. Espressif's layout guide wants nothing under it
on any layer. This puts the keep-out on all four, which is also what DRC's
"footprint doesn't match library" warning for U4 was about.

    <KiCad python> hardware/rev-a/scripts/hand/antenna.py
"""
import hand_lib as H
from hand_lib import L, pcbnew


def main():
    b = L.load()
    u4 = H.footprints(b)["U4"]
    copper = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        copper.AddLayer(layer)
    zones = [z for z in u4.Zones() if z.GetIsRuleArea()]
    if len(zones) != 1:
        raise SystemExit(f"U4 has {len(zones)} rule areas, expected its one antenna keep-out")
    zones[0].SetLayerSet(copper)
    L.save(b)
    print("U4 antenna keep-out on " + ", ".join(b.GetLayerName(x) for x in zones[0].GetLayerSet().Seq()))


if __name__ == "__main__":
    main()
    H.done()
