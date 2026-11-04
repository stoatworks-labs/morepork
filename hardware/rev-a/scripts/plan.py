#!/usr/bin/env python3
"""
The Rev A capture plan: every part, its value, footprint and fields, and every
pin's net. hardware/rev-a/SCHEMATIC-PLAN.md is the reasoning; this is the
netlist it comes to. Run it to write plan.json, which the schematic was drawn
from (through Konnect) and which check_schematic.py compares the drawn
schematic against.

    python3 -I hardware/rev-a/scripts/plan.py      # writes hardware/rev-a/plan.json

Every pin number is checked against KiCad's stock symbol (kicad_symbols.py),
and every pin of every part must be on a net or flagged no-connect, so a
forgotten pin fails here rather than in ERC.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kicad_symbols import pins as symbol_pins  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "plan.json")
PARTS = os.path.join(HERE, "..", "parts.csv")

# Rails drawn with stock power symbols (global by nature). Everything else is a
# label: global if it crosses sheets, local if it doesn't.
POWER_NETS = {"GND", "+3V3", "+VDC", "VBUS", "Earth"}

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
SMA = "Diode_SMD:D_SMA"
BUTTON = "Button_Switch_SMD:SW_SPST_TL3342"
XLR_F = "Connector_Audio:Jack_XLR_Neutrik_NC3FAH2_Horizontal"
XLR_M = "Connector_Audio:Jack_XLR_Neutrik_NC3MAH_Horizontal"
XLR_SWAP = {
    "Footprint_Female": XLR_F,
    "Footprint_Male": XLR_M,
    "Gender": "TBD: check a CDTap and a display (docs/BENCH-PLAN.md 3). Both footprints "
              "have pads 1, 2, 3, G and take the same D-size panel cut-out: swap the "
              "Footprint field, nothing else.",
}

SHEETS = [
    ("power", "Power in", "DC in, protection, OR-ing into VLOGIC, the 3V3 buck, VIN sense"),
    ("efuse", "Output power", "Two TPS26600 eFuses: 12 V onto each XLR output's pin 3"),
    ("mcu", "MCU", "ESP32-S3-WROOM-1-N16R8, reset/boot, identify button, UART header, LEDs"),
    ("ethernet", "Ethernet", "W5500 and HR911105A MagJack"),
    ("usb_nfc", "USB and NFC", "USB-C (CDC-NCM setup port) and the ST25DV NFC tag"),
    ("xlr", "XLR ports", "TRS3232E RS-232 driver, two display outputs, the controller input"),
]


class Plan:
    def __init__(self):
        self.parts = {}
        self.nets = {}
        self.nc = []
        self.flags = []
        self.notes = []

    def part(self, sheet, ref, lib_id, value, footprint, x, y, rot=0, **fields):
        assert ref not in self.parts, ref
        assert sheet in [s for s, _, _ in SHEETS], sheet
        self.parts[ref] = dict(ref=ref, sheet=sheet, lib_id=lib_id, value=value,
                               footprint=footprint, x=x, y=y, rotation=rot,
                               fields={k: v for k, v in fields.items()})

    def net(self, name, *members):
        for m in members:
            ref, pin = m.split(".", 1)
            self.nets.setdefault(name, []).append((ref, pin))

    def nc_pins(self, ref, *pin_numbers):
        for p in pin_numbers:
            self.nc.append((ref, str(p)))

    def flag(self, sheet, net):
        self.flags.append(dict(sheet=sheet, net=net))

    def note(self, sheet, text, x, y):
        self.notes.append(dict(sheet=sheet, text=text, x=x, y=y))

    # ------------------------------------------------------------ checks
    def check(self):
        errors = []
        seen = {}
        for name, members in self.nets.items():
            for ref, pin in members:
                if ref not in self.parts:
                    errors.append(f"{name}: unknown part {ref}")
                    continue
                sym = symbol_pins(self.parts[ref]["lib_id"])
                if pin not in sym:
                    errors.append(f"{name}: {ref} has no pin {pin} ({self.parts[ref]['lib_id']})")
                if (ref, pin) in seen:
                    errors.append(f"{ref}.{pin} is on both {seen[(ref, pin)]} and {name}")
                seen[(ref, pin)] = name
        for ref, pin in self.nc:
            if (ref, pin) in seen:
                errors.append(f"{ref}.{pin} is no-connect and on {seen[(ref, pin)]}")
            seen[(ref, pin)] = "<NC>"
        for ref, p in self.parts.items():
            for pin in symbol_pins(p["lib_id"]):
                if (ref, pin) not in seen:
                    errors.append(f"{ref}.{pin} ({symbol_pins(p['lib_id'])[pin][0]}) is on no net")
        for name, members in self.nets.items():
            if len(members) < 2 and name not in POWER_NETS:
                errors.append(f"net {name} has one member: {members}")
        if errors:
            sys.exit("plan errors:\n  " + "\n  ".join(errors))

    def dump(self):
        nets = []
        for name, members in sorted(self.nets.items()):
            sheets = sorted({self.parts[r]["sheet"] for r, _ in members})
            kind = "power" if name in POWER_NETS else ("global" if len(sheets) > 1 else "local")
            nets.append(dict(name=name, kind=kind, sheets=sheets,
                             pins=[dict(ref=r, pin=p,
                                        pin_name=symbol_pins(self.parts[r]["lib_id"])[p][0])
                                   for r, p in members]))
        return dict(
            sheets=[dict(file=f"{s}.kicad_sch", name=n, purpose=d) for s, n, d in SHEETS],
            parts=sorted(self.parts.values(), key=lambda p: (p["sheet"], p["ref"])),
            nets=nets,
            no_connect=[dict(ref=r, pin=p) for r, p in self.nc],
            pwr_flags=self.flags,
            notes=self.notes,
        )


P = Plan()

# =================================================================== power
S = "power"
P.part(S, "J1", "Connector:Barrel_Jack_Switch", "12-15V DC IN",
       "Connector_BarrelJack:BarrelJack_Kycon_KLDX-0202-xC_Horizontal", 30, 80,
       MPN="Kycon KLDX-0202-AC (2.0 mm)",
       Note="Pad 1 is the centre pin (Kycon drawing rev D5). Not a locking jack; not stocked at JLC")
P.part(S, "D1", "Diode:SMAJ24CA", "SMAJ24CA", SMA, 55, 90, 90,
       Note="Bidirectional: a reversed adapter doesn't forward-bias it into a short")
P.part(S, "C1", "Device:C", "10u 50V", C1210, 70, 90)
P.part(S, "D2", "Diode:SS34", "SS34", SMA, 135, 60)
P.part(S, "D3", "Diode:SS34", "SS34", SMA, 135, 80)
P.part(S, "D4", "Diode:SS34", "SS34", SMA, 135, 100)
P.part(S, "C2", "Device:C", "10u 50V", C1210, 160, 95)
P.part(S, "C3", "Device:C", "100n 50V", C0603, 170, 95)
P.part(S, "U1", "Regulator_Switching:AP63203WU", "AP63203WU", "Package_TO_SOT_SMD:TSOT-23-6",
       195, 80, MPN="AP63203WU-7")
P.part(S, "C4", "Device:C", "100n", C0603, 215, 70)
P.part(S, "L1", "Device:L", "3u9", "Inductor_SMD:L_Taiyo-Yuden_NR-40xx", 230, 78,
       Note="3.9 uH (AP6320x datasheet Table 2), Isat >= 3 A, 4x4 mm")
P.part(S, "C5", "Device:C", "22u 10V", C0805, 248, 90)
P.part(S, "C6", "Device:C", "22u 10V", C0805, 258, 90)
P.part(S, "D17", "Diode:SS34", "SS34", SMA, 82.55, 69.85, 180,
       Note="DC in onto the outputs' rail, diode-OR with D18 (USB-C). Also blocks a reversed adapter")
P.part(S, "R1", "Device:R", "100k", R0603, 95, 125)
P.part(S, "R2", "Device:R", "12k", R0603, 95, 145)
P.part(S, "C7", "Device:C", "100n", C0603, 108, 145)
P.part(S, "R3", "Device:R", "1M", R0603, 45, 145)
P.part(S, "C8", "Device:C", "4n7 250V", "Capacitor_SMD:C_1206_3216Metric", 58, 145)

P.net("DC_IN", "J1.1", "D1.1", "C1.1", "D17.2")
P.net("+VDC", "D17.1", "D2.2", "R1.1")
P.net("GND", "J1.2", "D1.2", "C1.2", "C2.2", "C3.2", "U1.4", "C5.2", "C6.2", "R2.2",
      "C7.2", "R3.2", "C8.2")
P.nc_pins("J1", 3)
P.net("VLOGIC", "D2.1", "D3.1", "D4.1", "C2.1", "C3.1", "U1.3", "U1.2")
P.net("VBUS", "D3.2")
P.net("XLR_IN_PWR", "D4.2")
P.net("SW_3V3", "U1.5", "C4.2", "L1.1")
P.net("BST_3V3", "U1.6", "C4.1")
P.net("+3V3", "L1.2", "C5.1", "C6.1", "U1.1")
P.net("VIN_SENSE", "R1.2", "R2.1", "C7.1")
P.net("Earth", "R3.1", "C8.1")
# USB-C PD into the outputs' rail: U9 (USB and NFC sheet) asks the charger for up to 20 V,
# this buck makes 12 V of it, D18 ORs that with the DC jack's D17. The enable divider keeps it
# off below 10.3-12.7 V (the EN threshold's spread), so 5 and 9 V contracts never run it and
# 15 and 20 V always do. 100k/5.1k sets 12.36 V, about 11.9 V on +VDC after D18.
P.part(S, "U10", "Regulator_Switching:LMR51430", "LMR51430Y", "Package_TO_SOT_SMD:SOT-23-6",
       190.5, 140.97, MPN="LMR51430YDDCR",
       Note="1.1 MHz PFM, 4.5-36 V in, 98% max duty: 15 V still makes 12 V")
P.part(S, "C44", "Device:C", "10u 50V", C1210, 165.1, 144.78)
P.part(S, "C45", "Device:C", "100n 50V", C0603, 175.26, 144.78)
P.part(S, "R61", "Device:R", "100k", R0603, 152.4, 135.89)
P.part(S, "R62", "Device:R", "12k", R0603, 152.4, 151.13)
P.part(S, "C46", "Device:C", "100n", C0603, 210.82, 132.08)
P.part(S, "L2", "Device:L", "6u8", "Inductor_SMD:L_Changjiang_FNR5040S", 226.06, 138.43, 90,
       Note="6.8 uH (LMR51430 datasheet Table 9-2, 12 V at 1.1 MHz), Isat 3.4 A")
P.part(S, "C47", "Device:C", "22u 25V", C0805, 241.3, 144.78)
P.part(S, "C48", "Device:C", "22u 25V", C0805, 251.46, 144.78)
P.part(S, "R59", "Device:R", "100k", R0603, 226.06, 162.56)
P.part(S, "R60", "Device:R", "5.1k", R0603, 226.06, 177.8)
P.part(S, "D18", "Diode:SS34", "SS34", SMA, 245.11, 170.18, 180,
       Note="USB-C 12 V onto the outputs' rail, diode-OR with D17 (DC in)")
P.net("VBUS", "U10.3", "C44.1", "C45.1", "R61.1")
P.net("GND", "U10.1", "C44.2", "C45.2", "C47.2", "C48.2", "R60.2", "R62.2")
P.net("EN_12V", "U10.5", "R61.2", "R62.1")
P.net("SW_12V", "U10.2", "C46.2", "L2.1")
P.net("BST_12V", "U10.6", "C46.1")
P.net("USB_12V", "L2.2", "C47.1", "C48.1", "R59.1", "D18.2")
P.net("FB_12V", "U10.4", "R59.2", "R60.1")
P.net("+VDC", "D18.1")

for n in ("+VDC", "GND", "VLOGIC", "+3V3", "Earth"):
    P.flag(S, n)
P.note(S, "VLOGIC = DC in, USB VBUS or a controller's XLR pin 3, whichever is there.\n"
          "USB alone runs the logic for setup at a desk; the outputs need DC in.", 120, 40)
P.note(S, "...or a USB-C charger that offers 15 or 20 V: U9 (USB and NFC sheet) asks for it, "
          "U10 bucks it to 12 V, D17/D18 OR it with DC in.", 120, 47)
P.note(S, "Chassis (Earth) to GND at one point, here by the DC jack.", 30, 160)

# =================================================================== efuse
S = "efuse"
for side, base_x, refs in (("A", 0, dict(U="U2", R=range(4, 14), C=(9, 10, 11, 12), DR="D5", DG="D6")),
                           ("B", 140, dict(U="U3", R=range(14, 24), C=(13, 14, 15, 16), DR="D7", DG="D8"))):
    u = refs["U"]
    r = [f"R{n}" for n in refs["R"]]
    c = [f"C{n}" for n in refs["C"]]
    x = base_x
    P.part(S, u, "Power_Management:TPS26600PWP", "TPS26600PWP",
           "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.66x2.46mm_ThermalVias",
           x + 70, 80, MPN="TPS26600PWPR")
    P.part(S, r[0], "Device:R", "560k 1%", R0603, x + 25, 60)   # UVLO/OVP top
    P.part(S, r[1], "Device:R", "24.9k 1%", R0603, x + 25, 80)  # UVLO/OVP middle
    P.part(S, r[2], "Device:R", "47k 1%", R0603, x + 25, 100)   # UVLO/OVP bottom
    P.part(S, r[3], "Device:R", "21.5k 1%", R0603, x + 60, 120)  # ILIM 0.56 A
    P.part(S, r[4], "Device:R", "47k 1%", R0603, x + 75, 120)    # IMON
    P.part(S, r[5], "Device:R", "100k", R0603, x + 100, 125, 90)  # IMON to ADC (TI: 100k)
    P.part(S, r[6], "Device:R", "47k", R0603, x + 45, 120)       # SHDN pull-down
    P.part(S, r[7], "Device:R", "10k", R0603, x + 110, 55)       # FLT pull-up
    P.part(S, r[8], "Device:R", "680", R0603, x + 120, 55)       # FLT LED
    P.part(S, r[9], "Device:R", "4.7k", R0603, x + 120, 100)     # output LED
    P.part(S, c[0], "Device:C", "47n", C0603, x + 90, 120)       # dVdT ~5 ms ramp
    P.part(S, c[1], "Device:C", "10n", C0603, x + 115, 135)      # ADC side of IMON
    P.part(S, c[2], "Device:C", "1u 50V", C0805, x + 45, 60)     # IN bypass
    P.part(S, c[3], "Device:C", "100n 50V", C0603, x + 110, 100)  # OUT
    P.part(S, refs["DR"], "Device:LED", "RED", LED0603, x + 120, 40, 90,
           Note=f"Output {side} fault")
    P.part(S, refs["DG"], "Device:LED", "GREEN", LED0603, x + 120, 115, 90,
           Note=f"Output {side} powered")
    o = f"OUT{side}"
    P.net("+VDC", f"{u}.1", f"{u}.2", f"{r[0]}.1", f"{c[2]}.1")
    P.net(f"UV_{side}", f"{u}.3", f"{r[0]}.2", f"{r[1]}.1")
    P.net(f"OV_{side}", f"{u}.5", f"{r[1]}.2", f"{r[2]}.1")
    P.net(f"RTN_{side}", f"{u}.8", f"{u}.17", f"{r[2]}.2", f"{r[3]}.2", f"{r[4]}.2",
          f"{r[6]}.2", f"{c[0]}.2")
    P.net("GND", f"{u}.9", f"{c[2]}.2", f"{c[1]}.2", f"{c[3]}.2", f"{refs['DG']}.1")
    P.net(f"{o}_EN", f"{u}.7", f"{r[6]}.1")
    P.net(f"IMON_{side}_RAW", f"{u}.10", f"{r[4]}.1", f"{r[5]}.1")
    P.net(f"IMON_{side}", f"{r[5]}.2", f"{c[1]}.1")
    P.net(f"ILIM_{side}", f"{u}.11", f"{r[3]}.1")
    P.net(f"DVDT_{side}", f"{u}.12", f"{c[0]}.1")
    P.net(f"{o}_FLT_N", f"{u}.14", f"{r[7]}.1", f"{r[8]}.2")
    P.net("+3V3", f"{r[7]}.2", f"{refs['DR']}.2")
    P.net(f"FLTLED_{side}", f"{refs['DR']}.1", f"{r[8]}.1")
    P.net(f"{o}_12V", f"{u}.15", f"{u}.16", f"{c[3]}.1", f"{r[9]}.1")
    P.net(f"PWRLED_{side}", f"{r[9]}.2", f"{refs['DG']}.2")
    P.nc_pins(u, 4, 13, 6)  # 4, 13 N.C.; 6 MODE open = circuit breaker, auto-retry
P.note(S, "RTN_A / RTN_B are the eFuses' own references. NEVER tie RTN to GND: it disables\n"
          "the reverse-polarity protection (TPS2660 datasheet 9.3.5.5). Support parts go to RTN.\n"
          "UVLO 10.5 V on, OVP cut-off 16.0 V (24 V destroys every display but the Maxi).\n"
          "ILIM 0.56 A. IMON 3.69 V/A. SHDN low = off; 47k beats the internal pull-up at reset.\n"
          "MODE open = circuit breaker with auto-retry.", 25, 160)

# ===================================================================== mcu
S = "mcu"
P.part(S, "U4", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1",
       150, 95, MPN="ESP32-S3-WROOM-1-N16R8")
P.part(S, "C17", "Device:C", "10u", C0805, 100, 40)
P.part(S, "C18", "Device:C", "100n", C0603, 112, 40)
P.part(S, "R24", "Device:R", "10k", R0603, 60, 55)
P.part(S, "C19", "Device:C", "1u", C0603, 60, 80)
P.part(S, "SW1", "Switch:SW_Push", "RESET", BUTTON, 40, 80, 90)
P.part(S, "R25", "Device:R", "10k", R0603, 75, 105)
P.part(S, "SW2", "Switch:SW_Push", "BOOT", BUTTON, 40, 115, 90)
P.part(S, "R26", "Device:R", "10k", R0603, 230, 120)
P.part(S, "C20", "Device:C", "100n", C0603, 245, 140)
P.part(S, "SW3", "Switch:SW_Push", "IDENTIFY", "Button_Switch_THT:SW_Tactile_SPST_Angled_PTS645Vx58-2LFS",
       258, 140, 90, MPN="C&K PTS645VL58-2 LFS",
       Note="Front panel, right-angle: hold and the displays spell out the IP address")
P.part(S, "J2", "Connector_Generic:Conn_01x06", "UART0",
       "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 35, 150,
       Note="Fitted: the console once usbnet takes the USB PHY. 1 3V3, 2 GND, 3 TXD0, 4 RXD0, 5 BOOT, 6 EN")
P.part(S, "R27", "Device:R", "1k", R0603, 235, 50, 90)
P.part(S, "D9", "Device:LED", "GREEN", LED0603, 255, 50, 180, Note="Status")
P.part(S, "R28", "Device:R", "1k", R0603, 235, 65, 90)
P.part(S, "D10", "Device:LED", "BLUE", LED0603, 255, 65, 180, Note="Network")
P.part(S, "R29", "Device:R", "2.2k", R0603, 235, 35, 90)
P.part(S, "D11", "Device:LED", "GREEN", LED0603, 255, 35, 180, Note="Power (3V3)")
P.part(S, "TP1", "Connector:TestPoint", "IO41", "TestPoint:TestPoint_Pad_D1.0mm", 225, 150)
P.part(S, "TP2", "Connector:TestPoint", "IO42", "TestPoint:TestPoint_Pad_D1.0mm", 235, 150)

P.net("GND", "U4.1", "U4.40", "U4.41", "C17.2", "C18.2", "C19.2", "SW1.2", "SW2.2", "C20.2",
      "SW3.2", "J2.2", "D9.1", "D10.1", "D11.1")
P.net("+3V3", "U4.2", "C17.1", "C18.1", "R24.1", "R25.1", "R26.1", "J2.1", "R29.1")
P.net("EN", "U4.3", "R24.2", "C19.1", "SW1.1", "J2.6")
P.net("BOOT", "U4.27", "R25.2", "SW2.1", "J2.5")
P.net("TXD0", "U4.37", "J2.3")
P.net("RXD0", "U4.36", "J2.4")
P.net("VIN_SENSE", "U4.39")        # IO1
P.net("IMON_A", "U4.38")           # IO2
P.net("IMON_B", "U4.4")            # IO4
P.net("OUTA_EN", "U4.5")           # IO5
P.net("OUTB_EN", "U4.6")           # IO6
P.net("OUTA_FLT_N", "U4.7")        # IO7
P.net("OUTB_FLT_N", "U4.12")       # IO8
P.net("ETH_INT_N", "U4.17")        # IO9
P.net("ETH_CS_N", "U4.18")         # IO10
P.net("ETH_MOSI", "U4.19")         # IO11
P.net("ETH_SCLK", "U4.20")         # IO12
P.net("ETH_MISO", "U4.21")         # IO13
P.net("ETH_RST_N", "U4.22")        # IO14
P.net("LED_STATUS", "U4.8", "R27.1")   # IO15
P.net("OUTB_TX", "U4.9")           # IO16
P.net("OUTA_TX", "U4.10")          # IO17
P.net("IN_RX", "U4.11")            # IO18
P.net("USB_DN", "U4.13")
P.net("USB_DP", "U4.14")
P.net("BTN_IDENTIFY", "U4.23", "R26.2", "C20.1", "SW3.1")  # IO21
P.net("LED_NET", "U4.31", "R28.1")     # IO38
P.net("NFC_GPO", "U4.32")          # IO39
P.net("OUTA_READBACK", "U4.33")    # IO40
P.net("SPARE_IO41", "U4.34", "TP1.1")
P.net("SPARE_IO42", "U4.35", "TP2.1")
P.net("I2C_SDA", "U4.24")          # IO47
P.net("I2C_SCL", "U4.25")          # IO48
P.net("STATUS_LED_A", "R27.2", "D9.2")
P.net("NET_LED_A", "R28.2", "D10.2")
P.net("PWR_LED_A", "R29.2", "D11.2")
P.nc_pins("U4", 15, 16, 26, 28, 29, 30)  # IO3, IO46, IO45 straps; IO35-37 octal PSRAM
P.note(S, "Pin map = firmware/components/board/include/board.h = SCHEMATIC-PLAN.md 7.\n"
          "IO3/IO45/IO46 are straps, left at their defaults. IO35-37 belong to the N16R8's octal PSRAM.", 25, 175)

# ================================================================ ethernet
S = "ethernet"
P.part(S, "U5", "Interface_Ethernet:W5500", "W5500", "Package_QFP:LQFP-48_7x7mm_P0.5mm", 90, 95,
       MPN="W5500")
P.part(S, "FB1", "Device:FerriteBead_Small", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric",
       40, 35, 90)
P.part(S, "C21", "Device:C", "10u", C0805, 30, 55)
P.part(S, "C22", "Device:C", "100n", C0603, 40, 55)
P.part(S, "C23", "Device:C", "100n", C0603, 50, 55)
P.part(S, "C24", "Device:C", "100n", C0603, 60, 55)
P.part(S, "C25", "Device:C", "100n", C0603, 70, 55)
P.part(S, "C26", "Device:C", "100n", C0603, 135, 35)
P.part(S, "R30", "Device:R", "12.4k 1%", R0603, 40, 120)
P.part(S, "C27", "Device:C", "4u7", C0603, 75, 150)
P.part(S, "C28", "Device:C", "10n", C0603, 90, 150)
P.part(S, "Y1", "Device:Crystal_GND24", "25MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", 150, 140,
       Note="25 MHz, CL 18 pF, +-30 ppm (W5500 datasheet 5.5.3)")
P.part(S, "C29", "Device:C", "27p", C0603, 140, 155)
P.part(S, "C30", "Device:C", "27p", C0603, 160, 155)
P.part(S, "R31", "Device:R", "1M DNP", R0603, 150, 125, 90, Fit="DNP",
       Note="Crystal feedback, fit only if the oscillator won't start")
P.part(S, "R32", "Device:R", "33", R0603, 175, 60, 90)
P.part(S, "R33", "Device:R", "33", R0603, 175, 70, 90)
P.part(S, "R34", "Device:R", "49.9 1%", R0603, 190, 40)
P.part(S, "R35", "Device:R", "49.9 1%", R0603, 200, 40)
P.part(S, "R36", "Device:R", "10", R0603, 212, 40)
P.part(S, "C31", "Device:C", "22n", C0603, 222, 50)
P.part(S, "R37", "Device:R", "33", R0603, 175, 95, 90)
P.part(S, "R38", "Device:R", "33", R0603, 175, 105, 90)
P.part(S, "R39", "Device:R", "49.9 1%", R0603, 195, 125)
P.part(S, "R40", "Device:R", "49.9 1%", R0603, 205, 125)
P.part(S, "C32", "Device:C", "10n", C0603, 205, 145)
P.part(S, "C33", "Device:C", "6n8", C0603, 215, 95, 90)
P.part(S, "C34", "Device:C", "6n8", C0603, 215, 105, 90)
P.part(S, "J3", "Connector:RJ45_LED_Shielded", "HR911105A",
       "Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal", 255, 85, 180, MPN="HR911105A",
       Note="HanRun: 1 TD+, 2 TD-, 4 TX centre tap, 3 RD+, 6 RD-, 5 RX centre tap, 8 chassis "
            "GND (1000 pF inside), green LED 9>10, yellow LED 12>11")
P.part(S, "R41", "Device:R", "330", R0603, 235, 140, 90)
P.part(S, "R42", "Device:R", "330", R0603, 235, 150, 90)
P.part(S, "R43", "Device:R", "10k", R0603, 130, 125)
P.part(S, "R44", "Device:R", "10k", R0603, 120, 125)

P.net("+3V3", "FB1.1", "C26.1", "U5.28", "U5.43", "U5.44", "U5.45", "J3.9", "J3.12",
      "R43.2", "R44.2")
P.net("3V3A", "FB1.2", "C21.1", "C22.1", "C23.1", "C24.1", "C25.1", "U5.4", "U5.8",
      "U5.11", "U5.15", "U5.17", "U5.21", "R34.2", "R35.2", "R36.1")
P.net("GND", "C21.2", "C22.2", "C23.2", "C24.2", "C25.2", "C26.2", "U5.3", "U5.9", "U5.14",
      "U5.16", "U5.19", "U5.48", "U5.29", "U5.23", "U5.38", "U5.39", "U5.40", "U5.41", "U5.42",
      "R30.2", "C27.2", "C28.2", "Y1.2", "Y1.4", "C29.2", "C30.2", "C31.2", "C32.2", "J3.8")
P.net("EXRES1", "U5.10", "R30.1")
P.net("TOCAP", "U5.20", "C27.1")
P.net("1V2O", "U5.22", "C28.1")
P.net("XI", "U5.30", "Y1.1", "C29.1", "R31.1")
P.net("XO", "U5.31", "Y1.3", "C30.1", "R31.2")
P.net("TXN_W", "U5.1", "R32.1")
P.net("TXP_W", "U5.2", "R33.1")
P.net("TXN_J", "R32.2", "R34.1", "J3.2")
P.net("TXP_J", "R33.2", "R35.1", "J3.1")
P.net("TX_CT", "R36.2", "C31.1", "J3.4")
P.net("RXN_PHY", "U5.5", "R37.1")
P.net("RXP_PHY", "U5.6", "R38.1")
P.net("RXN_W", "R37.2", "R39.1", "C33.1")
P.net("RXP_W", "R38.2", "R40.1", "C34.1")
P.net("RX_CT", "R39.2", "R40.2", "C32.1", "J3.5")
P.net("RXN_J", "C33.2", "J3.6")
P.net("RXP_J", "C34.2", "J3.3")
P.net("LINK_K", "J3.10", "R41.1")
P.net("ACT_K", "J3.11", "R42.1")
P.net("ETH_LINKLED", "U5.25", "R41.2")
P.net("ETH_ACTLED", "U5.27", "R42.2")
P.net("Earth", "J3.SH")
P.net("ETH_CS_N", "U5.32")
P.net("ETH_SCLK", "U5.33")
P.net("ETH_MISO", "U5.34")
P.net("ETH_MOSI", "U5.35")
P.net("ETH_INT_N", "U5.36", "R43.1")
P.net("ETH_RST_N", "U5.37", "R44.1")
P.nc_pins("U5", 7, 12, 13, 18, 24, 26, 46, 47)  # DNC, NC x4, VBG (must float), SPD/DUP LEDs
P.nc_pins("J3", 7)
P.flag(S, "3V3A")
P.note(S, "PHY network after WIZnet's W5500 reference (as on Soldered's W5500 board): 33R damping,\n"
          "49.9R to 3V3A on TX, 49.9R to the RX centre tap, 6.8n RX coupling. EXRES1 12.4k 1%.\n"
          "PMODE[2:0] high = all capable, auto-negotiation. RSVD pins to GND. VBG floats.", 25, 175)

# ================================================================= usb_nfc
S = "usb_nfc"
P.part(S, "J4", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C",
       "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", 40, 85, MPN="HRO TYPE-C-31-M-12",
       Note="Device only: CDC-NCM setup port (192.168.7.1) and flashing")
P.part(S, "R45", "Device:R", "5.1k DNP", R0603, 80, 120, Fit="DNP",
       Note="U9 has 5.1k Rd on CC inside. Fit R45/R46 only with U9 taken off: plain 5 V USB")
P.part(S, "R46", "Device:R", "5.1k DNP", R0603, 90, 120, Fit="DNP",
       Note="U9 has 5.1k Rd on CC inside. Fit R45/R46 only with U9 taken off: plain 5 V USB")
P.part(S, "C35", "Device:C", "1u", C0603, 95, 50)
P.part(S, "U6", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
       115, 85, MPN="USBLC6-2SC6",
       Note="Its VBUS pin on 3V3, not VBUS: VBUS goes to 20 V with PD, and the pin is a 6 V clamp")
P.part(S, "U7", "RF_NFC:ST25DV04K-IER8C3", "ST25DV04K", "Package_DFN_QFN:DFN-8-1EP_3x2mm_P0.5mm_EP1.36x1.46mm",
       215, 85, MPN="ST25DV04K-IER6C3",
       Note="IER6C3, the grade JLC stocks: same package and pinout as the symbol's IER8C3, rated -40 to 85 C, not 105")
P.part(S, "AE1", "Device:Antenna_Loop", "NFC coil", "countdown:NFC_Coil_ST25DV_30x20mm", 180, 85,
       Note="PCB coil, 6 + 6 turns on F.Cu and B.Cu, 4.06 uH computed (scripts/nfc_coil.py): "
            "14.2 MHz with the tag's 28.5 pF, C36 tunes down. Not measured")
P.part(S, "C36", "Device:C", "DNP", C0603, 195, 105, Fit="DNP",
       Note="Antenna tuning: about 3 pF C0G takes the coil's computed 14.2 MHz to 13.56. Measure first")
P.part(S, "C37", "Device:C", "100n", C0603, 245, 55)
P.part(S, "R47", "Device:R", "4.7k", R0603, 245, 100)
P.part(S, "R48", "Device:R", "4.7k", R0603, 255, 100)
P.part(S, "R49", "Device:R", "10k", R0603, 265, 100)

P.net("VBUS", "J4.A4", "J4.A9", "J4.B4", "J4.B9", "C35.1", "R54.1", "D19.1")
P.net("GND", "J4.A1", "J4.A12", "J4.B1", "J4.B12", "R45.2", "R46.2", "C35.2", "U6.2",
      "U7.4", "C37.2")
P.net("CC1", "J4.A5", "R45.1", "U9.4")
P.net("CC2", "J4.B5", "R46.1", "U9.5")
P.net("USB_DP", "J4.A6", "J4.B6", "U6.1", "U6.6")
P.net("USB_DN", "J4.A7", "J4.B7", "U6.3", "U6.4")
P.net("Earth", "J4.SH")
P.nc_pins("J4", "A8", "B8")
P.flag(S, "VBUS")  # J4's VBUS pins are passive: nothing else drives the net for ERC
P.net("ANT0", "AE1.1", "U7.2", "C36.1")
P.net("ANT1", "AE1.2", "U7.3", "C36.2")
P.net("+3V3", "U7.8", "C37.1", "R47.2", "R48.2", "R49.2", "U6.5")
P.net("I2C_SDA", "U7.5", "R47.1")
P.net("I2C_SCL", "U7.6", "R48.1")
P.net("NFC_GPO", "U7.7", "R49.1")

# USB-C PD sink, standalone (the datasheet's cable application): VSET open asks for the
# highest fixed PDO up to 20 V, ISET to GND asks for 1.25 A, and the _002DD option tries the
# next PDO down when one doesn't fit rather than dropping to 5 V (datasheet ordering guide).
# I2C isn't wired: an unpowered HUSB238 (DC in, no USB) might load the NFC bus. Its 5.1k Rd
# on CC1/CC2 are inside, so R45/R46 are DNP. The 12 V buck is U10 on the Power in sheet.
P.part(S, "U9", "Interface_USB:HUSB238_xxxDD", "HUSB238_002DD",
       "Package_DFN_QFN:WDFN-10-1EP_3x3mm_P0.5mm_EP1.8x2.5mm", 165.1, 162.56, MPN="HUSB238_002DD",
       Note="Standalone PD sink: up to 20 V (VSET open) at 1.25 A (ISET to GND), next-PDO fallback")
P.part(S, "R54", "Device:R", "10", R0603, 134.62, 149.86)
P.part(S, "C43", "Device:C", "1u", C0603, 142.24, 165.1)
P.part(S, "D19", "Diode:SMAJ24A", "SMAJ24A", SMA, 114.3, 162.56, 270,
       Note="Clamps VBUS hot-plug ringing at 20 V (the buck takes 38 V, U9 30 V)")
P.net("PD_VIN", "R54.2", "C43.1", "U9.1")
P.net("GND", "C43.2", "U9.11", "U9.9", "D19.2")
# D+/D- (legacy charger detection, kept off the ESP32's USB), SDA, SCL, VSET (open: 20 V), GATE
P.nc_pins("U9", 2, 3, 6, 7, 8, 10)
P.flag(S, "PD_VIN")
P.nc_pins("U7", 1, 9)  # V_EH unused; 9 = exposed pad, NC
P.note(S, "USBLC6-2SC6 is flow-through: pins 1/6 are one line (D+), 3/4 the other (D-).\n"
          "The NFC coil needs a non-metal patch in the lid.", 25, 175)

# ===================================================================== xlr
S = "xlr"
P.part(S, "U8", "Interface_UART:MAX3232", "TRS3232E", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", 90, 90,
       MPN="TRS3232ECDR", Note="TI TRS3232E: MAX3232 pinout, +-15 kV IEC 61000-4-2 on the line pins")
P.part(S, "C38", "Device:C", "100n", C0603, 55, 60)
P.part(S, "C39", "Device:C", "100n", C0603, 55, 80)
P.part(S, "C40", "Device:C", "100n", C0603, 125, 55)
P.part(S, "C41", "Device:C", "100n", C0603, 135, 55)
P.part(S, "C42", "Device:C", "100n", C0603, 90, 45)
P.part(S, "R50", "Device:R", "100", "Resistor_SMD:R_1206_3216Metric", 150, 70, 90,
       Note="Pulse-rated: limits a pin 2 to pin 3 short in a cable")
P.part(S, "R51", "Device:R", "100", "Resistor_SMD:R_1206_3216Metric", 150, 100, 90,
       Note="Pulse-rated: limits a pin 2 to pin 3 short in a cable")
P.part(S, "R52", "Device:R", "1k", R0603, 150, 135, 90)
P.part(S, "R53", "Device:R", "1k", R0603, 125, 125, 90,
       Note="OUT A readback on R2 (SCHEMATIC-PLAN 5), fitted on the first boards")
P.part(S, "J5", "Connector_Audio:XLR3_Ground", "XLR3 OUT A", XLR_F, 240, 60,
       Note="DISPLAY OUT - NOT AUDIO", **XLR_SWAP)
P.part(S, "J6", "Connector_Audio:XLR3_Ground", "XLR3 OUT B", XLR_F, 240, 100,
       Note="DISPLAY OUT - NOT AUDIO", **XLR_SWAP)
P.part(S, "J7", "Connector_Audio:XLR3_Ground", "XLR3 IN", XLR_M, 240, 140,
       Note="From a CDTap / CDTouch output", **XLR_SWAP)
P.part(S, "D12", "Diode:SMAJ16A", "SMAJ16A", SMA, 205, 75, 270,
       Note="Pin 1 = cathode (KiCad diode convention): to the 12 V side")
P.part(S, "D13", "Diode:SMAJ16A", "SMAJ16A", SMA, 205, 115, 270,
       Note="Pin 1 = cathode (KiCad diode convention): to the 12 V side")
P.part(S, "D14", "Diode:SMAJ24A", "SMAJ24A", SMA, 205, 155, 270,
       Note="Pin 1 = cathode: phantom on the input clamps here, through 6.8k")
P.part(S, "D15", "Diode:SMAJ12CA", "SMAJ12CA DNP", SMA, 180, 75, 270, Fit="DNP",
       Note="Only if the TRS3232E's own ESD rating proves not enough")
P.part(S, "D16", "Diode:SMAJ12CA", "SMAJ12CA DNP", SMA, 180, 115, 270, Fit="DNP",
       Note="Only if the TRS3232E's own ESD rating proves not enough")

P.net("C1P", "U8.1", "C38.1")
P.net("C1N", "U8.3", "C38.2")
P.net("C2P", "U8.4", "C39.1")
P.net("C2N", "U8.5", "C39.2")
P.net("VSP", "U8.2", "C40.1")
P.net("VSN", "U8.6", "C41.1")
P.net("+3V3", "U8.16", "C42.1")
P.net("GND", "U8.15", "C40.2", "C41.2", "C42.2", "J5.1", "J6.1", "J7.1", "D12.2", "D13.2",
      "D14.2", "D15.2", "D16.2")
P.net("OUTA_TX", "U8.11")
P.net("OUTB_TX", "U8.10")
P.net("OUTA_DRV", "U8.14", "R50.1")
P.net("OUTB_DRV", "U8.7", "R51.1")
P.net("OUTA_DATA", "R50.2", "J5.2", "D15.1", "R53.2")
P.net("OUTB_DATA", "R51.2", "J6.2", "D16.1")
P.net("IN_DATA", "J7.2", "R52.2")
P.net("IN_R1", "U8.13", "R52.1")
P.net("IN_RX", "U8.12")
P.net("READBACK_A", "U8.8", "R53.1")
P.net("OUTA_READBACK", "U8.9")
P.net("OUTA_12V", "J5.3", "D12.1")
P.net("OUTB_12V", "J6.3", "D13.1")
P.net("XLR_IN_PWR", "J7.3", "D14.1")
P.net("Earth", "J5.G", "J6.G", "J7.G")
P.note(S, "XLR: 1 GND, 2 RS-232 data (9600 8N1), 3 +12 V. NEVER more than 16 V on pin 3.\n"
          "Genders TBD (bench plan 3): J5-J7 carry both Neutrik A-series footprints in their\n"
          "fields; NC3FAH2 and NC3MAH share pads 1/2/3/G and the panel cut-out.", 25, 175)

# ------------------------------------------------------------ JLC parts
# Each part JLC fits carries its LCSC number in an LCSC field, from parts.csv,
# which has the MPN, the stock check and why each was picked. No number: JLC
# doesn't fit it (J1 and SW3 aren't stocked there, the test pads and the coil
# are bare copper, C36's value waits for the bench).
with open(PARTS, newline="", encoding="utf-8") as f:
    for row in csv.DictReader(line for line in f if not line.startswith("#")):
        for ref in row["Refs"].split():
            assert ref in P.parts, f"parts.csv: {ref} is not in the plan"
            if row["LCSC"]:
                P.parts[ref]["fields"]["LCSC"] = row["LCSC"]

P.check()

if __name__ == "__main__":
    data = P.dump()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    n_pins = sum(len(n["pins"]) for n in data["nets"])
    kinds = {k: sum(1 for n in data["nets"] if n["kind"] == k) for k in ("power", "global", "local")}
    print(f"{len(data['parts'])} parts, {len(data['nets'])} nets ({kinds}), {n_pins} connected pins, "
          f"{len(data['no_connect'])} no-connects -> {os.path.relpath(OUT)}")
