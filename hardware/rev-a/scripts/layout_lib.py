"""
Shared by the layout scripts (board_setup, place, route, finish, xlr_swap_check).
Run them with KiCad's bundled Python, which has pcbnew:

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3

Board coordinates in these scripts are millimetres from the board's top-left
corner (x right, y down, as KiCad draws it); `at()` turns them into KiCad's
absolute page coordinates.
"""
import math
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.normpath(os.path.join(HERE, ".."))
BOARD = os.path.join(REV, "countdown-driver.kicad_pcb")
KICAD_CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
STOCK = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"

MM = pcbnew.FromMM
TO_MM = pcbnew.ToMM

# The board: 140 x 90 mm. Rear edge (y = 0): DC in, RJ45, USB-C. Front edge
# (y = H): the three XLRs, the identify button and the LEDs. Right edge: the
# ESP32's antenna.
OX, OY = 100.0, 100.0
W, H = 140.0, 90.0
HOLE_INSET = 4.0


def at(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def board_xy(v):
    return TO_MM(v.x) - OX, TO_MM(v.y) - OY


def load():
    return pcbnew.LoadBoard(BOARD)


def save(board):
    board.Save(BOARD)


# ------------------------------------------------------------ panel datums
#
# A connector that goes through a panel is placed by its DATUM: the point, in
# the footprint's own coordinates, where its axis meets the panel face, and the
# direction its front faces. The panel's inner face is the board edge, so the
# datum goes on the edge. This is what keeps the XLR genders swappable: the
# female (NC3FAH2) faces +x in its footprint and the male (NC3MAH) faces +y, at
# different origins, but both have their flange front face at the datum below,
# so swapping one for the other and re-running place.py leaves the panel
# cut-out exactly where it was. Values read off the stock footprints' F.Fab
# outlines.
DATUMS = {
    # footprint name:                          (datum x, datum y, front x, front y)
    "Jack_XLR_Neutrik_NC3FAH2_Horizontal":      (12.70, 3.81, 1, 0),   # flange front face
    "Jack_XLR_Neutrik_NC3MAH_Horizontal":       (3.81, 17.78, 0, 1),   # flange front face
    "RJ45_Hanrun_HR911105A_Horizontal":         (4.44, 17.26, 0, 1),   # body front
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12":      (0.00, 3.65, 0, 1),    # shell front
    "BarrelJack_Kycon_KLDX-0202-xC_Horizontal": (-13.90, 0.00, -1, 0),  # body front
    "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS":   (2.25, -2.59, 0, -1),  # body front; plunger 3.3 mm proud
    "ESP32-S3-WROOM-1":                         (0.00, -12.75, 0, -1),  # antenna end of the module
}


def _rot(vx, vy, deg):
    """Rotate a footprint-local vector the way KiCad rotates a footprint by
    `deg` (positive = counter-clockwise on screen, y down)."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return vx * c + vy * s, -vx * s + vy * c


def place_by_datum(fp, x, y, facing, overhang=0.0):
    """Put fp's datum at board (x, y), front facing `facing` (one of
    (1,0) (-1,0) (0,1) (0,-1)), pushed `overhang` mm out past the edge."""
    name = fp.GetFPID().GetLibItemName().wx_str()
    dx, dy, fx, fy = DATUMS[name]
    for deg in (0, 90, 180, 270):
        rfx, rfy = _rot(fx, fy, deg)
        if round(rfx) == facing[0] and round(rfy) == facing[1]:
            break
    else:
        raise ValueError(facing)
    ox, oy = _rot(dx, dy, deg)
    x += facing[0] * overhang
    y += facing[1] * overhang
    fp.SetOrientationDegrees(deg)
    fp.SetPosition(at(x - ox, y - oy))
    return deg


# ------------------------------------------------------------ courtyards

def courtyard(fp, pad=0.0):
    """The footprint's courtyard as a polygon set, grown by `pad` mm. Falls
    back to its bounding box if it has none."""
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount() == 0:
        cy = pcbnew.SHAPE_POLY_SET()
        bb = fp.GetBoundingBox(False)
        cy.NewOutline()
        for px, py in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                       (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
            cy.Append(px, py)
    else:
        cy = pcbnew.SHAPE_POLY_SET(cy)
    if pad:
        cy.Inflate(MM(pad), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, MM(0.05))
    return cy


def rect_poly(x0, y0, x1, y1):
    p = pcbnew.SHAPE_POLY_SET()
    p.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        v = at(px, py)
        p.Append(v.x, v.y)
    return p


def overlaps(a, b):
    c = pcbnew.SHAPE_POLY_SET(a)
    c.BooleanIntersection(b)
    return c.OutlineCount() > 0 and c.Area() > 0
