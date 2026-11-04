#!/bin/sh
# README pictures into this folder. Run export.sh and check.py first: they make the STLs in build/.
set -e
cd "$(dirname "$0")"
shot() { # name view rotation(rx,ry,rz) [more openscad options]
    name=$1 view=$2 rot=$3
    shift 3
    openscad -o "$name.png" --imgsize=1400,1000 --camera="0,0,0,$rot,400" --viewall --autocenter \
        --colorscheme=Tomorrow -D "view=\"$view\"" "$@" preview.scad 2>/dev/null
}
shot preview_case      case     62,0,335
shot preview_case_rear rear     62,0,145
shot preview_open      open     50,0,335
shot preview_exploded  exploded 64,0,330
shot preview_print     print    35,0,0
