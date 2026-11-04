#!/bin/sh
# The printable files from morepork_case.scad: one STL per part, in print pose, and a 3MF with
# every part on one plate (seven pipes: three single, two low, two high). Needs OpenSCAD and a
# Python with trimesh (see check.py).
set -e
cd "$(dirname "$0")"
v=$(sed -n 's/^version = "\(.*\)";.*/\1/p' morepork_case.scad)
for p in base lid front_panel rear_panel pipe_single pipe_low pipe_high; do
    openscad -o "morepork_case_$v-$p.stl" -D "part=\"$p\"" morepork_case.scad 2>/dev/null
done
"${PYTHON:-python3}" -I plate_3mf.py "$v"
