"""Audit Magic obsm4 markers against actual IHP macro metal, in tile coordinates."""
import argparse
from pathlib import Path
import klayout.db as db

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("gds", type=Path)
parser.add_argument("extraction", type=Path)
args = parser.parse_args()
layout = db.Layout()
layout.read(str(args.gds))
top = layout.top_cell()
scale = float((args.extraction / "cif_scale.txt").read_text()) / layout.dbu
layer = layout.find_layer(50, 0)
if layer is None or top.name != "tt_um_jane":
    raise SystemExit("Unexpected layout or missing Metal4")
macros = {}
for inst in top.each_inst():
    if inst.cell.name.startswith("RM_IHPSG13_1P_"):
        metal = db.Region(inst.cell.begin_shapes_rec(layer)).transformed(inst.trans)
        macros[f"{inst.cell.name} at {inst.bbox().p1}"] = (inst.bbox(), metal)
if len(macros) != 3:
    raise SystemExit("Expected three SRAMs")
counts = dict.fromkeys(macros, 0)
lines = (args.extraction / "feedback.txt").read_text().splitlines()
if len(lines) % 2:
    raise SystemExit("Incomplete Magic feedback")
for box, reason in zip(lines[::2], lines[1::2]):
    if not box.startswith("box ") or reason != 'feedback add "Illegal overlap between obsm4 and metal4 (types do not connect)" medium':
        raise SystemExit(f"Unexpected feedback: {box} {reason}")
    marker = db.Box(*(round(int(v) * scale) for v in box.split()[1:]))
    owners = [name for name, (bounds, _) in macros.items() if marker.inside(bounds)]
    if len(owners) != 1:
        raise SystemExit(f"Marker outside SRAM: {box}")
    name = owners[0]
    if not (db.Region(marker) & macros[name][1]).is_empty():
        raise SystemExit(f"Marker intersects macro Metal4: {box}")
    counts[name] += 1
for name, count in counts.items():
    print(name, count, "markers contained, no macro Metal4 intersection")
