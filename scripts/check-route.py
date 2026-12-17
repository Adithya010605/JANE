"""Check extracted LibreLane reports. This does not replace shuttle sign-off."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("run", type=Path, help="LibreLane run directory through IRDropReport")
args = parser.parse_args()
metrics = json.loads((args.run / "final/metrics.json").read_text())
issues = []
for corner in ("nom_fast_1p32V_m40C", "nom_typ_1p20V_25C", "nom_slow_1p08V_125C"):
    for check in ("setup", "hold"):
        slack = float(metrics[f"timing__{check}__ws__corner:{corner}"])
        print(f"{corner:22} {check:5} {slack:+.4f} ns")
        if not slack >= 0:
            issues.append(f"{corner} {check}")

for key in ("timing__setup__tns", "timing__hold__tns", "route__drc_errors",
            "route__antenna_violation__count", "design__disconnected_pin__count",
            "design__max_fanout_violation__count",
            "design__max_cap_violation__count", "design__max_slew_violation__count"):
    print(key, metrics[key])
    if float(metrics[key]) != 0:
        issues.append(key)

(report,) = args.run.glob("*-openroad-irdropreport/irdrop.rpt")
power = report.read_text()
for net in ("VPWR", "VGND"):
    if f"All shapes on net {net} are connected." not in power:
        issues.append(f"{net} connectivity unconfirmed")
    else:
        print(net, "connected")

if issues:
    raise SystemExit("Unresolved checks: " + ", ".join(issues))
print("PASS: extracted timing, cap, slew, detailed routing, antennas, pins and supply connectivity")
