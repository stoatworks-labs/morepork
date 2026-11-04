"""Put every printed part on one plate as a 3MF, each its own object.

    python -I plate_3mf.py v0.1

Reads morepork_case_<version>-<part>.stl, which are already in print pose, and writes
morepork_case_<version>.3mf: the base and lid side by side, the two panels in front of them,
the seven light pipes in a row in front of those, in millimetres. The pipes want clear PETG or
PC, not PA6-GF: give them their own filament or move them to a plate of their own in the
slicer. Needs trimesh.
"""
import sys
import zipfile
from pathlib import Path

import trimesh

HERE = Path(__file__).resolve().parent
ver = sys.argv[1]
GAP = 8.0

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""
RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

# rows from the back of the plate: (part, how many)
ROWS = [[("base", 1), ("lid", 1)],
        [("front_panel", 1), ("rear_panel", 1)],
        [("pipe_single", 3), ("pipe_low", 2), ("pipe_high", 2)]]

objects, items, y = [], [], 0.0
n = 0
for row in ROWS:
    x, depth = 0.0, 0.0
    for part, count in row:
        src = trimesh.load(HERE / f"morepork_case_{ver}-{part}.stl", force="mesh")
        for k in range(count):
            n += 1
            m = src.copy()
            m.apply_translation([x - m.bounds[0][0], -y - m.bounds[1][1], -m.bounds[0][2]])
            x = m.bounds[1][0] + GAP
            depth = max(depth, m.extents[1])
            verts = "\n".join(f'     <vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in m.vertices)
            tris = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
            name = part.replace("_", " ") + (f" {k + 1}" if count > 1 else "")
            objects.append(f'  <object id="{n}" name="morepork {name}" type="model">\n'
                           f"   <mesh>\n    <vertices>\n{verts}\n    </vertices>\n"
                           f"    <triangles>\n{tris}\n    </triangles>\n   </mesh>\n  </object>")
            items.append(f'  <item objectid="{n}"/>')
            (HERE / "build").mkdir(exist_ok=True)
            m.export(HERE / "build" / f"plate_{n}.stl")  # for preview.scad's picture of the plate
    y += depth + GAP

model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<model unit="millimeter" xml:lang="en-GB" '
         'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
         f' <metadata name="Title">Morepork case {ver}</metadata>\n'
         " <resources>\n" + "\n".join(objects) + "\n </resources>\n"
         " <build>\n" + "\n".join(items) + "\n </build>\n</model>\n")

out = HERE / f"morepork_case_{ver}.3mf"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", CONTENT_TYPES)
    z.writestr("_rels/.rels", RELS)
    z.writestr("3D/3dmodel.model", model)
print(f"wrote {out.name}: {len(objects)} objects")
