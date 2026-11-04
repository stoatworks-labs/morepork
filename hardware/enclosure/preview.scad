// README pictures, from the STLs check.py and plate_3mf.py put in build/ (OpenSCAD's preview
// mode keeps colours on imported meshes; it draws differenced parts inside out).
view = "case";  // case | rear | open | exploded | print
include <board_rev_a.scad>
lid_c = "Gainsboro";
base_c = "SteelBlue";
panel_c = "DimGray";
pipe_c = "Gold";

module board() {
    color("ForestGreen") cube([board[0], board[1], board_t]);
    color("DarkSlateGray") import("build/board_parts_moved.stl");   // kicad-cli's models
    color("Silver") import("build/board_proxies.stl");              // check.py's stand-ins
}
module base() color(base_c) import("build/base_fit.stl");
module lid() color(lid_c) import("build/lid_fit.stl");
module front() color(panel_c) import("build/front_panel_fit.stl");
module rear() color(panel_c) import("build/rear_panel_fit.stl");
module pipes() color(pipe_c) for (l = leds) import(str("build/pipe_", l[0], "_fit.stl"));

if (view == "case" || view == "rear") { base(); lid(); front(); rear(); pipes(); board(); }
if (view == "open") { base(); board(); front(); rear(); pipes(); }
if (view == "exploded") {
    base();
    translate([0, 0, 22]) board();
    translate([0, -30, 22]) front();
    translate([0, -42, 22]) pipes();
    translate([0, 30, 22]) rear();
    translate([0, 0, 62]) lid();
}
if (view == "print")   // the 3MF's plate: base, lid, panels, then the pipes
    for (i = [1:11])
        color(i == 1 ? base_c : i == 2 ? lid_c : i <= 4 ? panel_c : pipe_c)
            import(str("build/plate_", i, ".stl"));
