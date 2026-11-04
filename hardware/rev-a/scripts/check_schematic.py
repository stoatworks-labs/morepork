#!/usr/bin/env python3
"""
Prove the drawn schematic is the plan: export its netlist with kicad-cli and
compare every net, part, value, footprint and field with plan.json.

    python3 -I hardware/rev-a/scripts/check_schematic.py              # the whole design
    python3 -I hardware/rev-a/scripts/check_schematic.py --sheet xlr  # one sheet's parts and pins

Exit 0 only if every planned net exists with exactly its planned pins (and its
planned name, local nets under their sheet path), every no-connect pin is
unconnected, and every part carries its planned symbol, value, footprint and
fields. ERC is a separate check (kicad-cli sch erc); this one catches the
mistake ERC can't: a pin on the wrong net.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.normpath(os.path.join(HERE, ".."))
PLAN = os.path.join(REV, "plan.json")
ROOT_SCH = os.path.join(REV, "countdown-driver.kicad_sch")
KICAD_CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")


def tokenize(text):
    return re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)


def parse(tokens):
    stack, cur = [], []
    for t in tokens:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return cur[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key, default=None):
    f = find(node, key)
    return f[0] if f else default


def export_netlist():
    out = tempfile.NamedTemporaryFile(suffix=".net", delete=False).name
    subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr",
                    "-o", out, ROOT_SCH], check=True, capture_output=True)
    return parse(tokenize(open(out, encoding="utf-8").read()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", help="check only this sheet (file stem, e.g. xlr)")
    only = ap.parse_args().sheet
    plan = json.load(open(PLAN, encoding="utf-8"))
    if only and only not in {s["file"][:-len(".kicad_sch")] for s in plan["sheets"]}:
        sys.exit(f"no sheet {only!r}")
    mine = {p["ref"] for p in plan["parts"] if not only or p["sheet"] == only}
    # KiCad names sheets (and local nets) by the sheet's display name, not its file.
    sheet_names = {s["file"][:-len(".kicad_sch")]: s["name"] for s in plan["sheets"]}
    net = export_netlist()
    errors = []

    # ------------------------------------------------------------ parts
    comps = {}
    for c in find(first(net, "components"), "comp"):
        ref = first(c, "ref")[1]
        fields = {f[1][1]: (f[2] if len(f) > 2 else "")
                  for f in find(first(c, "fields", []), "field") if isinstance(f[1], list)}
        src = first(c, "libsource")
        comps[ref] = dict(value=first(c, "value")[1],
                          footprint=(first(c, "footprint") or [None, ""])[1],
                          lib=f"{first(src, 'lib')[1]}:{first(src, 'part')[1]}",
                          fields=fields, sheet=first(c, "sheetpath"))
    for p in plan["parts"]:
        if p["ref"] not in mine:
            comps.pop(p["ref"], None)
            continue
        c = comps.pop(p["ref"], None)
        if c is None:
            errors.append(f"{p['ref']} missing")
            continue
        if c["lib"] != p["lib_id"]:
            errors.append(f"{p['ref']} symbol {c['lib']} != {p['lib_id']}")
        if c["value"] != p["value"]:
            errors.append(f"{p['ref']} value {c['value']!r} != {p['value']!r}")
        if c["footprint"] != p["footprint"]:
            errors.append(f"{p['ref']} footprint {c['footprint']!r} != {p['footprint']!r}")
        for k, v in p["fields"].items():
            if c["fields"].get(k) != v:
                errors.append(f"{p['ref']} field {k} {c['fields'].get(k)!r} != {v!r}")
        sheet_name = first(c["sheet"], "names")[1] if c["sheet"] else ""
        if sheet_name.strip("/") != sheet_names[p["sheet"]]:
            errors.append(f"{p['ref']} on sheet {sheet_name!r}, planned {p['sheet']!r}")
    for ref, c in comps.items():
        on = first(c["sheet"], "names")[1].strip("/") if c["sheet"] else ""
        if only and on != sheet_names[only]:
            continue
        if not ref.startswith("#"):
            errors.append(f"{ref} is drawn but not planned")

    # ------------------------------------------------------------- nets
    drawn = {}
    for n in find(first(net, "nets"), "net"):
        name = first(n, "name")[1]
        nodes = frozenset((first(x, "ref")[1], first(x, "pin")[1]) for x in find(n, "node"))
        drawn[name] = nodes
    by_pin = {pin: name for name, nodes in drawn.items() for pin in nodes}

    for pn in plan["nets"]:
        want = frozenset((m["ref"], m["pin"]) for m in pn["pins"] if m["ref"] in mine)
        if not want:
            continue
        names = {by_pin.get(pin) for pin in want}
        if None in names:
            missing = sorted(f"{r}.{p}" for r, p in want if (r, p) not in by_pin)
            errors.append(f"{pn['name']}: pins not in the netlist: {missing}")
            names.discard(None)
        if len(names) > 1:
            errors.append(f"{pn['name']}: split across {sorted(names)}")
            continue
        if not names:
            continue
        got_name = names.pop()
        extra = sorted(f"{r}.{p}" for r, p in drawn[got_name] - want
                       if not r.startswith("#") and r in mine)
        if extra:
            errors.append(f"{pn['name']}: extra pins {extra}")
        expect = (pn["name"] if pn["kind"] != "local"
                  else f"/{sheet_names[pn['sheets'][0]]}/{pn['name']}")
        if got_name != expect:
            errors.append(f"{pn['name']}: drawn as {got_name!r}, expected {expect!r}")

    for nc in plan["no_connect"]:
        if nc["ref"] not in mine:
            continue
        name = by_pin.get((nc["ref"], nc["pin"]))
        if name is not None and not name.startswith("unconnected-") and len(drawn[name]) > 1:
            errors.append(f"{nc['ref']}.{nc['pin']} should be no-connect, is on {name}")

    if errors:
        print(f"{len(errors)} problems:")
        for e in errors:
            print("  " + e)
        return 1
    what = f"sheet {only}" if only else "schematic"
    print(f"{what} matches plan.json: {len(mine)} parts, "
          f"{sum(1 for n in plan['nets'] if any(m['ref'] in mine for m in n['pins']))} nets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
