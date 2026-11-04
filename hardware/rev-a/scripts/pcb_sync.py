#!/usr/bin/env python3
"""Bring a board's footprints and pad nets in line with its schematic.

Copied from ANTeater's (another Stoatworks board).
One change for this board: pins in plan.json's no_connect list get no net,
whatever their pintype. The TPS26600, W5500 and ST25DV have hidden NC-type
pins that F8 leaves netless; giving them their "unconnected-(...)" nets fails
parity with "no corresponding pin".

A scripted stand-in for "Update PCB from Schematic" (F8), which kicad-cli does
not offer and which until now needed a GUI trip for every footprint or net
change. Covers what F8 does for this project:

  * a component in the netlist with no footprint on the board -> added from the
    library, parked at PARK (off-board) for the placement script to pick up
  * a footprint whose library id differs from the schematic's -> swapped in
    place: same position, rotation and side, reference and value carried over
  * every pad's net set from the netlist; pads the netlist does not name
    (paste sub-pads, NPTH posts, unused connector pins) are left unconnected
  * footprints on the board that the netlist no longer has are REPORTED, not
    removed, unless --prune (H* mounting holes and other FP_BOARD_ONLY parts
    are never touched)
  * --refresh REF[,REF...] swaps those footprints for a fresh library copy even
    though the library id is unchanged, which is the only way a library edit
    (a courtyard, say) reaches a board: the board embeds its own copy. Silk
    and fab text keep their board positions.

Nothing here re-fills zones or routes anything.

Verify afterwards, in a fresh process:
    kicad-cli pcb drc --schematic-parity --format json -o /tmp/p.json BOARD
and read schematic_parity in the report - it should be empty.

Usage:
    python3 scripts/pcb_sync.py BOARD.kicad_pcb [--netlist X.net] [--prune] [--dry-run]
                                [--refresh REF[,REF...]]

The netlist is exported with kicad-cli from the .kicad_sch beside the board
when --netlist is not given. Runs on a Mac or in a KiCad container.

SWIG trap (see head_clean.py): pcbnew loses its type registry for footprints
after any Remove() in the same process, so every read happens before the first
removal and nothing iterates the board afterwards.
"""
import os, re, shutil, subprocess, sys, tempfile
import pcbnew

MM = pcbnew.FromMM
PARK = (0.0, 0.0)          # new parts go here; the placement script moves them

# ---------------------------------------------------------------- arguments
args = sys.argv[1:]
if not args:
    sys.exit(__doc__)
BOARD = os.path.abspath(args[0])
NETLIST = None; PRUNE = False; DRY = False; REFRESH = set()
i = 1
while i < len(args):
    if args[i] == '--netlist': NETLIST = args[i + 1]; i += 2
    elif args[i] == '--prune': PRUNE = True; i += 1
    elif args[i] == '--dry-run': DRY = True; i += 1
    elif args[i] == '--refresh': REFRESH |= set(args[i + 1].split(',')); i += 2
    else: sys.exit(f"unknown argument {args[i]}")

boarddir = os.path.dirname(BOARD)
sch = os.path.splitext(BOARD)[0] + '.kicad_sch'

# ---------------------------------------------------------------- netlist
def kicad_cli():
    for c in (os.environ.get('KICAD_CLI'), shutil.which('kicad-cli'),
              '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'):
        if c and os.path.exists(c): return c
    sys.exit("kicad-cli not found")

if NETLIST is None:
    NETLIST = os.path.join(tempfile.mkdtemp(), 'sync.net')
    r = subprocess.run([kicad_cli(), 'sch', 'export', 'netlist', '--format',
                        'kicadsexpr', '-o', NETLIST, sch],
                       capture_output=True, text=True)
    if r.returncode or not os.path.exists(NETLIST):
        sys.exit(f"netlist export failed:\n{r.stdout}\n{r.stderr}")

def sexp(s):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', s); st = [[]]
    for t in tok:
        if t == '(': st.append([])
        elif t == ')': x = st.pop(); st[-1].append(x)
        else: st[-1].append(t[1:-1] if t.startswith('"') else t)
    return st[0][0]

def kids(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]

root = sexp(open(NETLIST).read())
comps = {}                                   # ref -> (fpid, value)
fields = {}                                  # ref -> {name: value}
for c in kids(kids(root, 'components')[0], 'comp'):
    d = {k[0]: (k[1] if len(k) > 1 else '') for k in c if isinstance(k, list)}
    comps[d['ref']] = (d.get('footprint', ''), d.get('value', ''))
    fl = kids(c, 'fields')
    fields[d['ref']] = {kids(f, 'name')[0][1]: (f[2] if len(f) > 2 else '')
                        for f in kids(fl[0], 'field')} if fl else {}
_plan = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'plan.json')
NC_PLAN = set()
if os.path.exists(_plan):
    import json
    NC_PLAN = {(n['ref'], n['pin']) for n in json.load(open(_plan))['no_connect']}
padnet = {}                                  # (ref, pin) -> net name
for n in kids(kids(root, 'nets')[0], 'net'):
    name = kids(n, 'name')[0][1]
    for nd in kids(n, 'node'):
        d = {k[0]: k[1] for k in nd if isinstance(k, list)}
        # A pin carrying a no-connect FLAG (pintype "<type>+no_connect") gets no
        # net on the board, as F8 does; giving it its single-node
        # "unconnected-(...)" net fails the parity check. A pin whose TYPE is
        # no_connect, unflagged, is the opposite: parity wants that net.
        if '+no_connect' in d.get('pintype', '') or (d['ref'], d['pin']) in NC_PLAN:
            continue
        padnet[(d['ref'], d['pin'])] = name

# ---------------------------------------------------------------- libraries
def stock_dir():
    for d in (os.environ.get('KICAD10_FOOTPRINT_DIR'),
              os.environ.get('KICAD9_FOOTPRINT_DIR'),
              '/usr/share/kicad/footprints',
              '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'):
        if d and os.path.isdir(d): return d
    sys.exit("stock footprint directory not found")

libs = {}
tbl = os.path.join(boarddir, 'fp-lib-table')
if os.path.exists(tbl):
    for m in re.finditer(r'\(lib \(name "([^"]+)"\).*?\(uri "([^"]+)"\)', open(tbl).read()):
        uri = m.group(2).replace('${KIPRJMOD}', boarddir)
        uri = re.sub(r'\$\{KICAD\d*_FOOTPRINT_DIR\}', stock_dir(), uri)
        libs[m.group(1)] = os.path.normpath(uri)

def load_fp(fpid):
    nick, _, name = fpid.partition(':')
    path = libs.get(nick) or os.path.join(stock_dir(), nick + '.pretty')
    if not os.path.isdir(path):
        sys.exit(f"library {nick} not found for {fpid} (looked in {path})")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        sys.exit(f"footprint {name} not in {path}")
    fp.SetFPIDAsString(fpid)
    return fp

# ---------------------------------------------------------------- board: READ PHASE
b = pcbnew.LoadBoard(BOARD)
on_board = {}
for f in b.GetFootprints():
    on_board[f.GetReference()] = f

netcodes = {}
def netcode(name):
    if name not in netcodes:
        ni = b.FindNet(name)
        if ni is None:
            ni = pcbnew.NETINFO_ITEM(b, name)
            b.Add(ni)
        netcodes[name] = ni.GetNetCode()
    return netcodes[name]

added, swapped, removed, changed_pads = [], [], [], 0
to_remove = []

changed_fields = 0

def sync_fields(fp, ref):
    """Symbol fields (MPN, Manufacturer...) live on the footprint too; F8 copies
    them and the parity check reports every one that is missing or stale."""
    global changed_fields
    for name, val in fields[ref].items():
        if name in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description'):
            continue
        try:
            if fp.HasField(name) and fp.GetFieldText(name) == val:
                continue
            fp.SetField(name, val); changed_fields += 1
            # SetField creates VISIBLE silkscreen text at the origin; F8 brings
            # fields in hidden on F.Fab, and so does this. (KiCad 10 has no
            # GetFieldByName in the bindings - find it by iterating.)
            for fld in fp.GetFields():
                if fld.GetName() == name:
                    fld.SetVisible(False); fld.SetLayer(pcbnew.F_Fab)
        except Exception as e:
            print(f"  {ref}: could not set field {name}: {e}")

def adopt(nf, ref):
    """Put a library footprint on the board and give it its schematic identity.
    SetNetCode resolves nets through the parent board, so Add() comes first."""
    b.Add(nf)
    nf.SetReference(ref); nf.SetValue(comps[ref][1])
    sync_fields(nf, ref)
    assign_pads(nf, ref)

def assign_pads(fp, ref):
    global changed_pads
    for p in fp.Pads():
        num = p.GetNumber()
        if num == '':
            continue                     # paste sub-pads, NPTH posts
        want = padnet.get((ref, num))
        code = netcode(want) if want else 0
        if p.GetNetCode() != code:
            p.SetNetCode(code); changed_pads += 1

for ref, (fpid, value) in sorted(comps.items()):
    f = on_board.get(ref)
    if f is None:
        nf = load_fp(fpid)
        nf.SetPosition(pcbnew.VECTOR2I(MM(PARK[0]), MM(PARK[1])))
        if not DRY: adopt(nf, ref)
        added.append(f"{ref} {fpid}")
        continue
    if f.GetFPIDAsString() != fpid or ref in REFRESH:
        nf = load_fp(fpid)
        nf.SetPosition(f.GetPosition())
        if f.IsFlipped():
            try:    nf.Flip(nf.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
            except AttributeError: nf.Flip(nf.GetPosition(), False)
        nf.SetOrientation(f.GetOrientation())
        if f.GetFPIDAsString() == fpid:
            # A refresh: keep the reference and value text where the board had
            # them (the silk stage placed them), and the lock.
            for old, new in ((f.Reference(), nf.Reference()), (f.Value(), nf.Value())):
                new.SetPosition(old.GetPosition()); new.SetTextAngle(old.GetTextAngle())
                new.SetLayer(old.GetLayer()); new.SetVisible(old.IsVisible())
                new.SetTextSize(old.GetTextSize()); new.SetTextThickness(old.GetTextThickness())
            nf.SetLocked(f.IsLocked())
        if not DRY: adopt(nf, ref)
        to_remove.append(f)
        swapped.append(f"{ref} {f.GetFPIDAsString()} -> {fpid}" if f.GetFPIDAsString() != fpid
                       else f"{ref} {fpid} (refreshed)")
        continue
    if f.GetValue() != value:
        f.SetValue(value)
    sync_fields(f, ref)
    assign_pads(f, ref)

for ref, f in on_board.items():
    if ref in comps: continue
    if f.GetAttributes() & pcbnew.FP_BOARD_ONLY: continue
    removed.append(f"{ref} {f.GetFPIDAsString()}")
    if PRUNE: to_remove.append(f)

# ---------------------------------------------------------------- board: WRITE PHASE
print(f"netlist: {len(comps)} components, {len(set(padnet.values()))} nets")
print(f"added   ({len(added)}): " + (', '.join(added) or '-'))
print(f"swapped ({len(swapped)}): " + (', '.join(swapped) or '-'))
print(f"orphans ({len(removed)}){' REMOVED' if PRUNE else ' (kept; --prune to remove)'}: "
      + (', '.join(removed) or '-'))
print(f"pad nets changed: {changed_pads}, fields set: {changed_fields}")
if DRY:
    print("dry run - board not written"); sys.exit(0)
for f in to_remove: b.Remove(f)
b.Save(BOARD)
print(f"saved {BOARD}")
