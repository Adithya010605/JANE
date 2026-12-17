"""Snapshot selected metrics from a LibreLane run after LVS, or compare with a baseline."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("run", type=Path)
parser.add_argument("--compare", type=Path)
args = parser.parse_args()
final = args.run / "final"
metrics = json.loads((final / "metrics.json").read_text())
config = json.loads((args.run / "resolved.json").read_text())
artifacts = (final / "gds/tt_um_jane.gds", final / "lef/tt_um_jane.lef",
             final / "nl/tt_um_jane.nl.v")
fields = [
    "design__instance__utilization", "route__wirelength", "route__vias", "power__total",
    "timing__setup__tns", "timing__hold__tns", "route__drc_errors",
    "design__max_cap_violation__count", "design__max_slew_violation__count",
    "design__max_fanout_violation__count", "route__antenna_violation__count",
    "design__disconnected_pin__count", "design__lvs_error__count", "magic__illegal_overlap__count",
]
for corner in ("nom_fast_1p32V_m40C", "nom_typ_1p20V_25C", "nom_slow_1p08V_125C"):
    for mode in ("setup", "hold"):
        fields.append(f"timing__{mode}__ws__corner:{corner}")
values = {key: metrics[key] for key in fields}
settings = {k: config[k] for k in ("PDK", "DESIGN_NAME", "CLOCK_PERIOD", "DIE_AREA")}
result = {"settings": settings, "metrics": values,
          "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts}}
if args.compare:
    base = json.loads(args.compare.read_text())
    if base["settings"] != settings:
        raise SystemExit("Incompatible design, clock, die or PDK")
    result["delta"] = {k: v - base["metrics"][k] for k, v in values.items()}
print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
