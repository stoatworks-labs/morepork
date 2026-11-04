// Morepork Rev A enclosure: a base tray and a lid that clamp the board at its four holes, a
// front panel screwed to the three XLRs, a rear panel, and seven light pipes.
//
// Every board number comes from board_rev_a.scad, which board_to_scad.py writes from the
// KiCad board. A Rev B with moved connectors, holes or LEDs needs only that file run again.
//
//   openscad -o morepork_case_v0.1-base.stl -D 'part="base"' morepork_case.scad
//
// Frame (as the board file): X from the board's left edge (the DC jack's end), Y from its
// front edge (the XLRs) towards the rear, Z = 0 on its underside. Parts come out in print
// pose; pose = "fit" puts them in the board's frame; "assembled" and "exploded" are for looking.

include <board_rev_a.scad>

part = "assembled";  // base | lid | front_panel | rear_panel | pipe_single | pipe_low | pipe_high | pipe | pipes | assembled | exploded
pose = "print";      // print: as exported; fit: in the board's frame
led_ref = "D5";      // part = "pipe": the light pipe over this LED
version = "v0.1";

/* [Fit] */
edge_gap = 0.3;      // board's side edges to the side walls
top_gap = 0.5;       // tallest part (the XLRs, 25.3 [?]) to the roof
pin_gap = 1.0;       // pins under the board to the floor
keep_gap = 0.3;      // lips stand this far off pins
panel_gap = 0.15;    // a panel in its slots and grooves, each side
board_relief = 0.5;  // the panels' inner faces are relieved this deep where the board edge meets them
seat_gap = 0.15;     // lid to base at the joint: the posts clamp the board, not the walls
hole_gap = 0.2;      // the XLR cut-out over Neutrik's minimum, each side (PA6-GF holes print small)
screw_gap = 0.1;     // the XLR screw holes over Neutrik's minimum, each side
port_gap = 0.25;     // round the rear connectors' fronts
plunger_gap = 0.3;   // round SW3's plunger
pipe_fit = 0.05;     // light pipes press into their holes
pipe_gap = 0.3;      // light pipe above its LED
btn_gap = 0.15;      // button post above SW1/SW2's actuators

/* [Shell] */
wall = 2.5;          // side walls, roof and floor: six 0.42 mm lines of PA6-GF
floor_t = 2.5;
roof_t = 2.5;
front_t = 2.5;       // front panel: the XLR noses stand 2.7 past their flanges, so 0.2 proud
rear_t = 2.0;        // rear panel: USB-C stands 0.8 past the edge, 1.2 short of the face
bumper = 2.0;        // side walls and floor reach this far past the panels
slot_d = 1.2;        // panel edges go this far into the side walls
lip_h = 2.0;         // floor lips either side of a panel's foot (and the roof's at the rear)
lip_w = 1.2;
rebate = 1.2;        // the front panel's top edge goes this far up into the roof
corner_r = 2.0;
chamfer = 0.8;
joint_z = 0;         // the lid meets the base at the board's underside
lap_h = 3.0;         // the lid's skirt laps this far down over the base
skirt_t = 1.2;
lap_gap = 0.1;
antenna_air = 1.0;   // the right wall stands this much further off the ESP32's antenna

/* [Fixings] */
post_d = 6.8;        // lid posts onto the board round its holes (pads are 6.4)
insert_d = 4.0;      // M3 x 5.7 brass heat-set insert, for a 4.0 mm hole [?]
insert_depth = 6.5;
tap_d = 2.5;         // H2, beside the coil: no insert, tap M3 for a nylon screw
tap_depth = 8;
plastic_only = ["H2"];
boss_d = 7.0;        // base bosses under the board's holes
screw_d = 3.4;       // M3 clearance
head_d = 6.0;        // M3 socket cap head (5.5) recess
head_depth = 3.0;

/* [Feet and strap] */
feet = [[16, 12], [124, 12], [16, 78], [124, 78]];
foot_d = 13.5;       // for 12.7 mm stick-on rubber feet [?]
foot_depth = 1.0;
strap_w = 26;        // loops on the sides for a 25 mm hook-and-loop strap or cable ties
strap_gap = 3.5;
strap_bar = 2.5;
strap_z = 2.0;       // loops' foot, above the joint
strap_h = 14;        // at the wall; the top slopes down at 45 degrees (it prints face down)

/* [Openings] */
dc_hole = 10.5;      // the DC plug's moulding goes in to the jack's face [?]
usbc_r = 0.8;         // small, so a square-cornered shell fits too
usbc_mould = [12.35, 6.5];  // the largest USB-C plug overmould the spec allows [?], let in to the receptacle's face
usbc_mould_r = 0.8;  // small, so a square-cornered overmould fits too

/* [Light pipes] */
pipe_w = 2.0;        // square section
pipe_sep = 0.2;      // between a pair's two pipes (the lower one's ribs hold it)
head_w = 1.0;        // heads reach this far either side, in a counterbore on the panel's face
head_t = 0.6;
rib_w = 0.3;

/* [Buttons] */
btn_w = 5.0;         // tongues in the lid over SW1 and SW2 (6.2 apart: they share the slot between them)
btn_len = 20;        // long, so the 24 mm post's foot slides little as the tongue tips
btn_tip = 2.2;       // tongue end past the post's centre
btn_slot = 0.7;
hinge_t = 0.8;       // the root is the outer skin only, this thick...
hinge_len = 5;       // ...for this far
btn_post_d = 3.0;
post_tip_d = 2.4;
dimple = 0.4;
dimple_d = 4;

/* [Labels] */
labels = true;
label_depth = 0.4;
label_font = "Liberation Sans:style=Bold";
text_fn = 8;         // segments per glyph curve
text_spacing = 1.08; // a little apart, so small bold glyphs don't touch
button_labels = [["SW1", "RST"], ["SW2", "BOOT"]];
port_labels = [["J5", "OUT A"], ["J6", "OUT B"], ["J7", "IN"], ["J1", "DC IN"], ["J3", "LAN"], ["J4", "USB-C"]];
led_labels = [["D5", "FLT"], ["D6", "ON"], ["D7", "FLT"], ["D8", "ON"],  // place.py: fault, powered
              ["D9", "ST"], ["D10", "NET"], ["D11", "PWR"]];            // status, net, power
nfc_ring = [22, 1.0];  // tap mark over the coil: diameter, line

$fn = 64;
eps = 0.01;

// ---------------------------------------------------------------- derived
L = board[0];
D = board[1];
T = board_t;

function max_h(s) = max(concat([0], [for (p = parts) if (p[1] == s) p[3]]));
function max_pin() = max(concat([0], [for (p = pins) p[3]]));
function find(list, r) = [for (p = list) if (p[0] == r) p][0];
function lookup_label(list, r) = let (m = [for (p = list) if (p[0] == r) p[1]]) len(m) ? m[0] : "";

cx0 = -edge_gap;            // the cavity between the side walls
cx1 = L + edge_gap;
x_lo = cx0 - wall;
x_hi = cx1 + wall;
y_fp = -front_t;            // the front panel's face
y_rp = D + rear_t;          // the rear panel's face
y_lo = y_fp - bumper;
y_hi = y_rp + bumper;
z_floor = -max_pin() - pin_gap;
z_bot = z_floor - floor_t;
z_roof = T + max_h("F") + top_gap;
z_top = z_roof + roof_t;
z_j = joint_z;
z_pb = z_floor + 2 * panel_gap;           // panels' feet
z_fpt = z_roof + rebate - 2 * panel_gap;  // front panel's top, up in the roof's rebate
z_rpt = z_roof - 2 * panel_gap;           // rear panel's top, between the roof's lips
px0 = cx0 - slot_d + panel_gap;           // panels' ends, in the side walls' slots
px1 = cx1 + slot_d - panel_gap;
z_axis = T + xlr_axis_h;

// The identify button's plunger and boss (from the model).
sw3_x = (sw3[1][0] + sw3[1][1]) / 2;
sw3_z = T + (sw3[2][0] + sw3[2][1]) / 2;
sw3_d = max(sw3[1][1] - sw3[1][0], sw3[2][1] - sw3[2][0]);

// Light pipes: a LED with another behind it in the same column (D5, D7) gets the low,
// straight pipe; the one behind (D6, D8) the high, L-shaped one; the rest a single.
function column(l) = [for (m = leds) if (abs(m[1][0] - l[1][0]) < 0.5 && m[0] != l[0]) m];
function pipe_kind(l) = let (c = column(l))
    len(c) == 0 ? "single" : c[0][1][1] > l[1][1] ? "low" : "high";
function pipe_zb(l) = let (c = column(l))
    T + max(concat([l[3]], [for (m = c) m[3]])) + pipe_gap;
function pipe_top(l) = pipe_zb(l) + (pipe_kind(l) == "single" ? pipe_w : 2 * pipe_w + pipe_sep);

echo(str("CASE ", x_hi - x_lo, " x ", y_hi - y_lo, " x ", z_top - z_bot, " mm; floor ", floor_t,
         ", roof ", roof_t, ", walls ", wall, ", front panel ", front_t, ", rear panel ", rear_t));

// ---------------------------------------------------------------- helpers
module box(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

module outline(inset = 0)
    offset(delta = -inset) offset(r = corner_r) offset(delta = -corner_r)
        translate([x_lo, y_lo]) square([x_hi - x_lo, y_hi - y_lo]);

module slab(z, inset) translate([0, 0, z]) linear_extrude(eps) outline(inset);

module outer(z0, z1, cb, ct) hull() {
    slab(z0, cb);
    slab(z0 + cb, 0);
    slab(z1 - ct - eps, 0);
    slab(z1 - eps, ct);
}

module within_outline(z0, z1) intersection() {
    translate([0, 0, z0]) linear_extrude(z1 - z0) outline();
    children();
}

// The side walls' outer band, t thick, between the panels' slots (the slots and the lap would
// otherwise take the whole wall): the lid's skirt (skirt_t) or what it needs (+ lap_gap).
lap_y = [panel_gap + 2, D - panel_gap - 2];
module side_band(t, inset = 0) {
    translate([x_lo - 1, lap_y[0] + inset]) square([t + 1, lap_y[1] - lap_y[0] - 2 * inset]);
    translate([x_hi - t, lap_y[0] + inset]) square([t + 1, lap_y[1] - lap_y[0] - 2 * inset]);
}

// A profile drawn in (Y, Z), extruded along X from x0 to x1.
module along_x(x0, x1) translate([x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(x1 - x0) children();

// A cylinder (or anything along Z) turned to run along Y, centred on (x, z).
module along_y(x, z) translate([x, 0, z]) rotate([90, 0, 0]) children();

// Text on a face looking along -Y (the front) or +Y (the rear), cut `depth` into it.
module front_text(t, x, y, z, s, depth = label_depth)
    translate([x, y + depth, z]) rotate([90, 0, 0]) linear_extrude(depth + 1)
        text(t, size = s, font = label_font, halign = "center", valign = "center", spacing = text_spacing, $fn = text_fn);
module rear_text(t, x, y, z, s, depth = label_depth)
    translate([x, y - depth, z]) rotate([90, 0, 180]) linear_extrude(depth + 1)
        text(t, size = s, font = label_font, halign = "center", valign = "center", spacing = text_spacing, $fn = text_fn);

// The two panels' slots in the side walls (Y range of each panel, up to z1). They reach 0.1
// further than the lips beside them, so no lip's face lies in a slot's face.
module panel_slots(z0, zf, zr)
    let (g = panel_gap + 0.1)
    for (s = [[y_fp - g, g, zf], [D - g, y_rp + g, zr]]) {
        box(cx0 - slot_d, s[0], z0, cx0 + 0.5, s[1], s[2]);
        box(cx1 - 0.5, s[0], z0, cx1 + slot_d, s[1], s[2]);
    }

// ---------------------------------------------------------------- base
// Lips either side of each panel's foot. The outer ones run to the case's face; the inner ones
// stand off every pin that comes through the board.
module floor_lips() {
    within_outline(z_floor - 0.5, z_floor + lip_h) union() {
        box(cx0 - slot_d - 0.5, y_lo - 1, z_floor - 0.5, cx1 + slot_d + 0.5, y_fp - panel_gap, z_floor + lip_h);
        box(cx0 - slot_d - 0.5, y_rp + panel_gap, z_floor - 0.5, cx1 + slot_d + 0.5, y_hi + 1, z_floor + lip_h);
    }
    translate([0, 0, z_floor - 0.5]) linear_extrude(lip_h + 0.5) difference() {
        union() {
            // their ends run past the slots, into the side walls
            translate([cx0 - slot_d - 0.5, panel_gap]) square([cx1 - cx0 + 2 * slot_d + 1, lip_w]);
            translate([cx0 - slot_d - 0.5, D - panel_gap - lip_w]) square([cx1 - cx0 + 2 * slot_d + 1, lip_w]);
        }
        for (p = pins) if (p[1] == "B")
            translate([p[2][0] - keep_gap, p[2][1] - keep_gap])
                square([p[2][2] - p[2][0] + 2 * keep_gap, p[2][3] - p[2][1] + 2 * keep_gap]);
    }
}

module base_body() {
    difference() {
        union() {
            difference() {
                outer(z_bot, z_j, chamfer, 0);
                box(cx0, y_lo - 1, z_floor, cx1, y_hi + 1, z_j + 1);   // open front and rear
                translate([0, 0, z_j - lap_h - seat_gap])
                    linear_extrude(lap_h + seat_gap + 1) side_band(skirt_t + lap_gap);
                panel_slots(z_floor, z_j + 1, z_j + 1);
            }
            floor_lips();
            for (h = holes) translate([h[1][0], h[1][1], z_floor - 0.5]) cylinder(d = boss_d, h = z_j - z_floor + 0.5);
        }
        for (h = holes) {
            translate([h[1][0], h[1][1], z_bot - 1]) cylinder(d = screw_d, h = z_j - z_bot + 2);
            translate([h[1][0], h[1][1], z_bot - 1]) cylinder(d = head_d, h = head_depth + 1);
        }
        for (f = feet) translate([f[0], f[1], z_bot - 1]) cylinder(d = foot_d, h = foot_depth + 1, $fn = 96);
        if (labels) {
            // read from underneath: mirrored
            c = [(nfc[0] + nfc[2]) / 2, (nfc[1] + nfc[3]) / 2];
            translate([c[0] - 8, c[1], z_bot - 1]) linear_extrude(label_depth + 1) mirror([1, 0, 0])
                text("NFC", size = 5, font = label_font, halign = "center", valign = "center", spacing = text_spacing, $fn = text_fn);
            translate([L / 2, D / 2, z_bot - 1]) linear_extrude(label_depth + 1) mirror([1, 0, 0])
                text(str("Morepork Rev A  ", version), size = 4, font = label_font, halign = "center", valign = "center", spacing = text_spacing, $fn = text_fn);
        }
    }
}

// ---------------------------------------------------------------- lid
module skirt()
    intersection() {
        translate([0, 0, z_j - lap_h]) linear_extrude(lap_h + seat_gap + eps) side_band(skirt_t, lap_gap);
        translate([0, 0, z_j - lap_h - 1]) linear_extrude(lap_h + 2) outline();
    }
// A profile drawn in (X, Z), extruded along +Y.
module linear_extrude_y(h) rotate([-90, 0, 0]) mirror([0, 1, 0]) linear_extrude(h) children();

module rear_roof_lips()
    within_outline(z_roof - lip_h, z_roof + eps) union() {
        box(cx0 - 0.5, y_rp + panel_gap, z_roof - lip_h, cx1 + 0.5, y_hi + 1, z_roof + eps);
        box(cx0 - 0.5, D - panel_gap - lip_w, z_roof - lip_h, cx1 + 0.5, D - panel_gap, z_roof + eps);
    }

module strap_loops()
    for (s = [-1, 1]) {
        xw = s < 0 ? x_lo : x_hi;
        reach = 0.3 + strap_gap + strap_bar;
        y0 = D / 2 - strap_w / 2 - strap_bar;
        difference() {
            // a block from inside the wall out to the bar, its top sloping down at 45 degrees
            translate([xw, y0, 0]) mirror([s < 0 ? 1 : 0, 0, 0])
                linear_extrude_y(strap_w + 2 * strap_bar)
                    polygon([[-1, strap_z], [reach, strap_z], [reach, strap_z + strap_h - reach],
                             [-1, strap_z + strap_h + 1]]);
            // the strap's way through, 0.3 off the wall so nothing ends on the wall's face
            box(s < 0 ? xw - 0.3 - strap_gap : xw + 0.3, D / 2 - strap_w / 2, strap_z - 1,
                s < 0 ? xw - 0.3 : xw + 0.3 + strap_gap, D / 2 + strap_w / 2, strap_z + strap_h + 1);
            // the bar's top flat, so upside down it prints as a bridge between the end blocks
            box(s < 0 ? xw - reach - 1 : xw + 0.3, D / 2 - strap_w / 2, strap_z + strap_h - reach,
                s < 0 ? xw - 0.3 : xw + reach + 1, D / 2 + strap_w / 2, strap_z + strap_h + 1);
        }
    }

// The tongues' free end and root, from each button's centre.
function tongue_y(b) = [b[1][1] - btn_tip, b[1][1] - btn_tip + btn_len];
module button_cuts() {
    translate([0, 0, z_roof - 1]) linear_extrude(z_top - z_roof + 2) difference() {
        union() for (b = buttons) let (x = b[1][0], y = tongue_y(b))
            translate([x - btn_w / 2 - btn_slot, y[0] - btn_slot]) square([btn_w + 2 * btn_slot, btn_len + btn_slot + 0.15]);
        union() for (b = buttons) let (x = b[1][0], y = tongue_y(b))
            translate([x - btn_w / 2, y[0]]) square([btn_w, btn_len + 1]);
    }
    for (b = buttons) {
        x = b[1][0];
        y1 = tongue_y(b)[1];
        box(x - btn_w / 2 - btn_slot / 2, y1 - hinge_len, z_roof - 1, x + btn_w / 2 + btn_slot / 2, y1 + 0.3, z_top - hinge_t);
        if (dimple > 0) {
            r = (dimple_d * dimple_d / 4 + dimple * dimple) / (2 * dimple);
            translate([x, b[1][1], z_top - dimple + r]) sphere(r = r, $fn = 96);
        }
    }
}

module button_posts()
    for (b = buttons) translate([b[1][0], b[1][1], T + b[2] + btn_gap]) {
        cylinder(d = post_tip_d, h = 1 + eps);
        translate([0, 0, 1]) cylinder(d = btn_post_d, h = z_roof - T - b[2] - btn_gap - 1 + eps);
    }

module lid_labels() {
    module word(t, at, s, h = "center")
        translate([at[0], at[1], z_top - label_depth]) linear_extrude(label_depth + 1)
            text(t, size = s, font = label_font, halign = h, valign = "center", spacing = text_spacing, $fn = text_fn);
    word("morepork", [L * 0.36, D * 0.42], 9);
    for (b = buttons) word(lookup_label(button_labels, b[0]), [b[1][0], b[1][1] - btn_tip - btn_slot - 2.4], 2.2);
    // the tap mark over the coil
    c = [(nfc[0] + nfc[2]) / 2, (nfc[1] + nfc[3]) / 2];
    translate([c[0], c[1], z_top - label_depth]) linear_extrude(label_depth + 1) difference() {
        circle(d = nfc_ring[0], $fn = 96);
        circle(d = nfc_ring[0] - 2 * nfc_ring[1], $fn = 96);
    }
    word("NFC", [c[0], c[1]], 5);
}

module lid_body() {
    difference() {
        union() {
            difference() {
                outer(z_j + seat_gap, z_top, 0, chamfer);
                box(cx0, y_lo - 1, z_j - 1, cx1, y_hi + 1, z_roof);
                // nothing of the lid in front of the front panel, so the XLRs' latches stay free
                box(cx0, y_lo - 1, z_roof - 1, cx1, y_fp, z_top + 1);
            }
            skirt();
            rear_roof_lips();
            for (h = holes) translate([h[1][0], h[1][1], T]) cylinder(d = post_d, h = z_roof - T + eps);
            button_posts();
            strap_loops();
        }
        panel_slots(z_j - lap_h - 1, z_roof + rebate, z_roof);
        // the front panel's top goes up into the roof
        box(cx0, y_fp - 1, z_roof - 1, cx1, panel_gap, z_roof + rebate);
        // a chamfer along the roof's front edge, over the XLRs
        along_x(cx0, cx1)
            polygon([[y_fp - 1, z_top + 1], [y_fp - 1, z_top - chamfer - 1], [y_fp + chamfer + 1, z_top + 1]]);
        // stand the right wall off the antenna
        box(cx1 - 0.5, antenna[1] - antenna_air, z_j, cx1 + antenna_air, antenna[3] + antenna_air, z_roof - eps);
        for (h = holes) {
            plastic = len([for (p = plastic_only) if (p == h[0]) 1]) > 0;
            translate([h[1][0], h[1][1], T - 1])
                cylinder(d = plastic ? tap_d : insert_d, h = (plastic ? tap_depth : insert_depth) + 1);
        }
        button_cuts();
        if (labels) lid_labels();
    }
}

// ---------------------------------------------------------------- panels
module pipe_holes()
    for (l = leds) {
        k = pipe_kind(l);
        if (k != "high") {
            zb = pipe_zb(l);
            zt = pipe_top(l);
            x = l[1][0];
            box(x - pipe_w / 2 - pipe_fit, y_fp - 1, zb - pipe_fit, x + pipe_w / 2 + pipe_fit, 1, zt + pipe_fit);
            box(x - pipe_w / 2 - head_w - 0.1, y_fp - 1, zb - 0.1, x + pipe_w / 2 + head_w + 0.1, y_fp + head_t + 0.05, zt + 0.1);
        }
    }

module front_panel_body() {
    difference() {
        box(px0, y_fp, z_pb, px1, 0, z_fpt);
        for (p = ports) if (p[2] == "front" && p[1] == "xlr") {
            along_y(p[3], z_axis) cylinder(d = xlr_cutout[0] + 2 * hole_gap, h = 20, center = true, $fn = 128);
            for (e = xlr_ears)
                along_y(p[3] + e[0], z_axis + e[1]) cylinder(d = xlr_cutout[1] + 2 * screw_gap, h = 20, center = true);
        }
        // SW3: its plunger through, its boss in a pocket from the inside
        along_y(sw3_x, sw3_z) cylinder(d = sw3_d + 2 * plunger_gap, h = 20, center = true);
        box(sw3[4][0] - plunger_gap, -sw3[6] - plunger_gap, T + sw3[5][0] - plunger_gap,
            sw3[4][1] + plunger_gap, 1, T + sw3[5][1] + plunger_gap);
        pipe_holes();
        box(px0 - 1, -board_relief, -0.3, px1 + 1, 1, T + 0.3);
        if (labels) {
            for (p = ports) if (p[2] == "front" && p[1] == "xlr")
                front_text(lookup_label(port_labels, p[0]), p[3], y_fp, z_axis - xlr_nose[0] / 2 - 2.4, 2.4);
            front_text("ID", sw3_x, y_fp, sw3_z + sw3_d / 2 + plunger_gap + 2.2, 2.4);
            for (l = leds) {
                k = pipe_kind(l);
                t = lookup_label(led_labels, l[0]);
                if (k == "single") front_text(t, l[1][0], y_fp, pipe_top(l) + 1.9, 1.5);
                else front_text(t, l[1][0] + pipe_w / 2 + head_w + 2.6, y_fp,
                                k == "low" ? pipe_zb(l) + pipe_w / 2 : pipe_zb(l) + 1.5 * pipe_w + pipe_sep, 1.6);
            }
        }
    }
}

module rear_panel_body() {
    difference() {
        box(px0, D, z_pb, px1, y_rp, z_rpt);
        for (p = ports) if (p[2] == "rear") {
            if (p[1] == "dc") translate([0, D, 0]) along_y(p[3], T + dc_socket[1]) cylinder(d = dc_hole, h = 20, center = true, $fn = 96);
            if (p[1] == "rj45")
                box(p[3] - rj45_face[0] / 2 - port_gap, D - 1, T - port_gap,
                    p[3] + rj45_face[0] / 2 + port_gap, y_rp + 1, T + rj45_face[1] + port_gap);
            if (p[1] == "usbc") {
                w = usbc_face[0] + 2 * port_gap;
                h = usbc_face[1] + 2 * port_gap;
                translate([p[3], D - 1, T + usbc_face[1] / 2]) rotate([-90, 0, 0])
                    linear_extrude(rear_t + 2) offset(r = usbc_r) square([w - 2 * usbc_r, h - 2 * usbc_r], center = true);
                mw = usbc_mould[0] + 2 * port_gap;
                mh = usbc_mould[1] + 2 * port_gap;
                translate([p[3], D + p[4], T + usbc_face[1] / 2]) rotate([-90, 0, 0])
                    linear_extrude(rear_t + 1) offset(r = usbc_mould_r) square([mw - 2 * usbc_mould_r, mh - 2 * usbc_mould_r], center = true);
            }
        }
        box(px0 - 1, D - 1, -0.3, px1 + 1, D + board_relief, T + 0.3);
        if (labels) for (p = ports) if (p[2] == "rear") {
            top = p[1] == "dc" ? T + dc_socket[1] + dc_hole / 2
                : p[1] == "rj45" ? T + rj45_face[1] + port_gap : T + usbc_face[1] / 2 + usbc_mould[1] / 2 + port_gap;
            rear_text(lookup_label(port_labels, p[0]), p[3], y_rp, top + 2.8, 2.6);
        }
    }
}

// ---------------------------------------------------------------- light pipes
// Each runs from flush with the front panel's face to over its LED, where a 45 degree face
// turns the LED's light out through the panel. A pair's pipes share one slot: the L-shaped
// high one goes in first, its leg reaching down over the far LED, then the low one under it
// locks it up. Heads in counterbores stop them going in too far.
module pipe_body(l) {
    k = pipe_kind(l);
    x = l[1][0];
    y = l[1][1];
    zb = pipe_zb(l);
    w = pipe_w;
    h2 = w / 2;
    if (k == "high") {
        z0 = zb + w + pipe_sep;   // the bar
        along_x(x - h2, x + h2)
            polygon([[y_fp, z0], [y - h2, z0], [y - h2, zb], [y + h2, zb], [y + h2, z0],
                     [y - h2, z0 + w], [y_fp, z0 + w]]);
        box(x - h2 - head_w, y_fp, z0, x + h2 + head_w, y_fp + head_t, z0 + w);
    } else {
        along_x(x - h2, x + h2)
            polygon([[y_fp, zb], [y + h2, zb], [y - h2, zb + w], [y_fp, zb + w]]);
        box(x - h2 - head_w, y_fp, zb, x + h2 + head_w, y_fp + head_t, zb + w);
        if (k == "low") for (s = [-1, 1])
            box(s < 0 ? x - h2 : x + h2 - rib_w, y_fp + head_t, zb + w - eps,
                s < 0 ? x - h2 + rib_w : x + h2, y - h2 - 0.2, zb + w + pipe_sep);
    }
}

// Print pose: on the face that is flat and lies on the bed, its 45 degree face up or
// overhanging at 45: the single and low pipes on their bottoms, the high one on its top.
module pipe_print(l) {
    k = pipe_kind(l);
    if (k == "high") translate([0, 0, pipe_top(l)]) rotate([180, 0, 0]) translate([-l[1][0], -y_fp, 0]) pipe_body(l);
    else translate([-l[1][0], -y_fp, -pipe_zb(l)]) pipe_body(l);
}

function first_led(kind) = [for (l = leds) if (pipe_kind(l) == kind) l][0];

// ---------------------------------------------------------------- output
module base() base_body();
module lid() lid_body();
module front_panel() front_panel_body();
module rear_panel() rear_panel_body();
module pipes() for (l = leds) pipe_body(l);

echo(str("FRAME z_top=", z_top, " z_bot=", z_bot, " z_roof=", z_roof, " z_floor=", z_floor,
         " y_lo=", y_lo, " y_hi=", y_hi, " x_lo=", x_lo, " x_hi=", x_hi));

if (part == "base") if (pose == "fit") base(); else translate([0, 0, -z_bot]) base();
else if (part == "lid") if (pose == "fit") lid(); else translate([0, 0, z_top]) rotate([180, 0, 0]) lid();
else if (part == "front_panel") if (pose == "fit") front_panel(); else translate([0, 0, front_t]) rotate([90, 0, 0]) front_panel();
else if (part == "rear_panel") if (pose == "fit") rear_panel(); else translate([0, 0, y_rp]) rotate([-90, 0, 0]) rear_panel();
else if (part == "pipes") pipes();
else if (part == "pipe") let (l = find(leds, led_ref)) if (pose == "fit") pipe_body(l); else pipe_print(l);
else if (part == "pipe_single" || part == "pipe_low" || part == "pipe_high") {
    l = first_led(part == "pipe_single" ? "single" : part == "pipe_low" ? "low" : "high");
    if (pose == "fit") pipe_body(l); else pipe_print(l);
} else if (part == "exploded") {
    color("SteelBlue") base();
    color("Gainsboro", 0.9) translate([0, 0, 45]) lid();
    color("DimGray") translate([0, -25, 22]) front_panel();
    color("DimGray") translate([0, 25, 22]) rear_panel();
    color("Gold") translate([0, -40, 22]) pipes();
} else {
    color("SteelBlue") base();
    color("Gainsboro", 0.9) lid();
    color("DimGray") front_panel();
    color("DimGray") rear_panel();
    color("Gold") pipes();
}
