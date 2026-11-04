"""Make the Rev A files JLC asks for, plus PDFs to review them by, with kicad-cli.

Usage: python3 hardware/rev-a/scripts/fab.py   (from anywhere; KICAD_CLI and KICAD_PYTHON
override where KiCad's kicad-cli and bundled python3 are)

After Cuckoo's (another Stoatworks board). The impedance pairs
here were sized for JLC's stack-up from the start, so there is one board, not a variant per
fab. Writes hardware/rev-a/fab/ (git-ignored; make it again rather than editing it):
  morepork-rev-a-gerbers.zip   Gerbers (Protel names, no X2, mask subtracted from
                                       silkscreen), Excellon drill in mm with plated and
                                       unplated apart, and impedance-requirements.jpg, the
                                       sheet JLC's impedance control asks for (impedance_sheet.py)
  morepork-rev-a-jlc-bom.csv   Comment, Designator, Footprint, LCSC Part #
  morepork-rev-a-jlc-cpl.csv   the placement as JLC reads it: each part at its pad
                                       centre (pad_centres.py), turned by parts.csv's JLC Rotation
  morepork-rev-a-bom.csv       every fitted part with its MPN, for a person or another
                                       assembler: who fits it (JLC SMT, JLC THT, by hand) and why
  hand-fit.csv                         what JLC can't fit, to solder on arrival (J1, SW3)
  drc.json                             the DRC report the files were made after
  review/                              schematic, top assembly drawing, copper layers (PDF) and
                                       renders of both sides (PNG)
JLC fits a part only if its schematic symbol has an LCSC field and no Fit=DNP. The script stops
if the board fails DRC or parity, the BOM and CPL name different parts, or parts.csv and the
schematic disagree about a part. It names the parts whose JLC rotation nobody has checked.
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from impedance_sheet import impedance_sheet  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.dirname(HERE)
PCB, SCH = os.path.join(REV, 'countdown-driver.kicad_pcb'), os.path.join(REV, 'countdown-driver.kicad_sch')
OUT = os.path.join(REV, 'fab')
CLI = os.environ.get('KICAD_CLI', '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
KPY = os.environ.get('KICAD_PYTHON', '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3')
NAME = 'morepork-rev-a'
LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'


def cli(*args):
    subprocess.run([CLI, *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def kpy(script, *args):
    subprocess.run([KPY, os.path.join(HERE, script), *args], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def drc(report):
    cli('pcb', 'drc', '--refill-zones', '--schematic-parity', '--format', 'json', '-o', report, PCB)
    d = json.load(open(report))
    errors = [v['type'] for v in d['violations'] if v['severity'] == 'error']
    if errors or d['unconnected_items'] or d['schematic_parity']:
        sys.exit(f'{PCB} fails DRC: {len(errors)} errors {sorted(set(errors))}, '
                 f'{len(d["unconnected_items"])} unconnected, {len(d["schematic_parity"])} parity')
    return d


def refs_of(cell):
    return [x.strip() for x in cell.split(',') if x.strip()]


shutil.rmtree(OUT, ignore_errors=True)
REVIEW = os.path.join(OUT, 'review')
os.makedirs(REVIEW)
report = drc(os.path.join(OUT, 'drc.json'))

# Gerbers and drill, with the impedance sheet
g = os.path.join(OUT, 'gerbers')
os.makedirs(g)
pairs = os.path.join(OUT, 'pairs.json')
kpy('pair_tracks.py', PCB, pairs)
impedance_sheet(os.path.join(g, 'impedance-requirements.jpg'), pairs)
os.remove(pairs)
cli('pcb', 'export', 'gerbers', '--layers', LAYERS, '--no-x2', '--subtract-soldermask', '--check-zones', '-o', g + '/', PCB)
cli('pcb', 'export', 'drill', '--format', 'excellon', '--excellon-units', 'mm', '--drill-origin', 'absolute',
    '--excellon-separate-th', '--generate-map', '--map-format', 'gerberx2', '-o', g + '/', PCB)
with zipfile.ZipFile(os.path.join(OUT, NAME + '-gerbers.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(g)):
        z.write(os.path.join(g, f), f)
shutil.rmtree(g)

# parts.csv: one row per part, keyed by LCSC (hand-fitted parts have none)
with open(os.path.join(REV, 'parts.csv'), newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(line for line in f if not line.startswith('#')))
parts = {r['LCSC']: r for r in rows if r['LCSC']}
by_ref = {ref: r for r in rows for ref in r['Refs'].split()}

# the schematic's parts, one row each
bom_raw = os.path.join(OUT, 'bom-raw.csv')
cli('sch', 'export', 'bom', '--fields', 'Reference,Value,Footprint,LCSC,Fit', '--labels', 'Designator,Comment,Footprint,LCSC,Fit',
    '--group-by', 'Value,Footprint,LCSC,Fit', '--ref-range-delimiter', '', '-o', bom_raw, SCH)
with open(bom_raw, newline='') as f:
    sch = {ref: r for r in csv.DictReader(f) for ref in refs_of(r['Designator'])}
os.remove(bom_raw)
problems = []
for ref, r in sch.items():
    p = by_ref.get(ref)
    if r['LCSC'] and r['LCSC'] not in parts:
        problems.append(f'{ref}: LCSC {r["LCSC"]} has no parts.csv row')
    if p and (p['LCSC'] or None) != (r['LCSC'] or None):
        problems.append(f'{ref}: schematic LCSC {r["LCSC"]!r}, parts.csv {p["LCSC"]!r}')
    if p and (p['Assembly'] == 'DNP') != (r['Fit'] == 'DNP') and p['LCSC'] != '':
        if not (p['Assembly'] != 'DNP' and r['Fit'] == 'DNP'):     # a DNP part on a fitted part's row is fine
            problems.append(f'{ref}: parts.csv says {p["Assembly"]}, schematic Fit {r["Fit"]!r}')
for ref in by_ref:
    if ref not in sch:
        problems.append(f'parts.csv names {ref}, which the schematic does not have')
if problems:
    sys.exit('parts.csv and the schematic disagree:\n  ' + '\n  '.join(problems))
jlc = {ref: r for ref, r in sch.items() if r['LCSC'] and r['Fit'] != 'DNP'}
hand = sorted((ref for ref, p in by_ref.items() if p['Assembly'] == 'Hand' and sch[ref]['Fit'] != 'DNP'),
              key=lambda x: (x.rstrip('0123456789'), int(x[len(x.rstrip('0123456789')):] or 0)))


def natural(refs):
    return sorted(refs, key=lambda x: (x.rstrip('0123456789'), int(x[len(x.rstrip('0123456789')):] or 0)))


# JLC's BOM, one line per LCSC part
lines = {}
for ref, r in jlc.items():
    lines.setdefault(r['LCSC'], []).append(ref)
with open(os.path.join(OUT, NAME + '-jlc-bom.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for lcsc, refs in sorted(lines.items(), key=lambda kv: natural(kv[1])[0]):
        refs = natural(refs)
        values = {sch[r]['Comment'] for r in refs}      # one value, or the MPN (J5 and J6 are OUT A and B)
        comment = values.pop() if len(values) == 1 else parts[lcsc]['MPN']
        w.writerow([comment, ','.join(refs), sch[refs[0]]['Footprint'].split(':')[-1], lcsc])

# everything fitted, for a person or another assembler
with open(os.path.join(OUT, NAME + '-bom.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Line', 'Qty', 'Designator', 'Value', 'MPN', 'Manufacturer', 'Package', 'LCSC', 'Fitted by', 'Notes'])
    groups = {}
    for ref, r in sch.items():
        p = by_ref.get(ref)
        if r['Fit'] == 'DNP' or p is None:
            continue
        groups.setdefault((p['LCSC'] or 'hand:' + p['MPN'], r['Comment']), []).append(ref)
    who = {'SMT': 'JLC (SMT)', 'THT': 'JLC (THT, by hand)', 'Hand': 'you, on arrival'}
    for n, ((_, value), refs) in enumerate(sorted(groups.items(), key=lambda kv: natural(kv[1])[0]), 1):
        refs = natural(refs)
        p = by_ref[refs[0]]
        w.writerow([n, len(refs), ','.join(refs), value, p['MPN'], p['Manufacturer'], p['Package'], p['LCSC'],
                    who[p['Assembly']], p['Notes']])
with open(os.path.join(OUT, 'hand-fit.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Designator', 'Value', 'MPN', 'Manufacturer', 'Notes'])
    for ref in hand:
        p = by_ref[ref]
        w.writerow([ref, sch[ref]['Comment'], p['MPN'], p['Manufacturer'], p['Notes']])

# placement from the board. JLC puts a part by its pad centre, its zero for a part is not always
# KiCad's, and parts.csv's JLC Rotation is what its placement preview needed. Every part is on
# top. kicad-cli's position file is only read for the rotation; through-hole parts JLC fits are in.
pos_raw, centres = os.path.join(OUT, 'pos-raw.csv'), os.path.join(OUT, 'pad-centres.json')
cli('pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both', '-o', pos_raw, PCB)
kpy('pad_centres.py', PCB, centres)
pads = json.load(open(centres))
cpl_refs, unchecked = set(), {}
with open(pos_raw, newline='') as f, open(os.path.join(OUT, NAME + '-jlc-cpl.csv'), 'w', newline='') as h:
    v = csv.writer(h)
    v.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in csv.DictReader(f):
        ref = r['Ref']
        if ref not in jlc:
            continue
        if r['Side'] != 'top':
            sys.exit(f'{ref} is on the bottom: fab.py only knows top-side placement')
        cpl_refs.add(ref)
        turn = parts[jlc[ref]['LCSC']]['JLC Rotation'].strip()
        if not turn:
            unchecked.setdefault(jlc[ref]['LCSC'], []).append(ref)
        x, y = pads[ref]
        v.writerow([ref, f'{x:.4f}mm', f'{-y:.4f}mm', 'Top', f'{(float(r["Rot"]) + float(turn or 0)) % 360:.1f}'])
for f in (pos_raw, centres):
    os.remove(f)
if set(jlc) != cpl_refs:
    sys.exit(f'BOM and CPL disagree: BOM only {sorted(set(jlc) - cpl_refs)}, CPL only {sorted(cpl_refs - set(jlc))}')

# PDFs and renders to review by
cli('sch', 'export', 'pdf', '-o', os.path.join(REVIEW, NAME + '-schematic.pdf'), SCH)
# assembly drawing: the fab layer (every reference, outline and pad) fitted to the page, no values
ASSY = ('--mode-single', '--sketch-pads-on-fab-layers', '--exclude-value', '--black-and-white', '--scale', '0')
cli('pcb', 'export', 'pdf', *ASSY, '--layers', 'F.Fab,Edge.Cuts', '-o', os.path.join(REVIEW, NAME + '-assembly-top.pdf'), PCB)
cli('pcb', 'export', 'pdf', '--mode-multipage', '--scale', '0', '--layers', 'F.Cu,In1.Cu,In2.Cu,B.Cu',
    '--common-layers', 'Edge.Cuts', '-o', os.path.join(REVIEW, NAME + '-copper.pdf'), PCB)
for side in ('top', 'bottom'):
    cli('pcb', 'render', '--side', side, '--width', '1600', '--height', '1100', '--quality', 'basic',
        '-o', os.path.join(REVIEW, f'{NAME}-{side}.png'), PCB)

warnings = sorted({v['type'] for v in report['violations']})
print(f'{len(jlc)} parts for JLC on {len(lines)} lines, {len(hand)} by hand ({", ".join(hand)}); '
      f'DRC clean ({len(report["violations"])} warnings: {", ".join(warnings)}); files in {OUT}')
if unchecked:
    print('JLC rotation unchecked (parts.csv), check them in JLC\'s placement preview: ' +
          ', '.join(f'{",".join(natural(refs))} ({lcsc})' for lcsc, refs in sorted(unchecked.items(),
                                                                                  key=lambda kv: natural(kv[1])[0])))
