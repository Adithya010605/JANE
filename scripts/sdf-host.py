"""Run Icarus delay smoke tests on a LibreLane final netlist and SDFs."""
import argparse
import os
import re
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("final", type=Path, help="LibreLane final directory")
parser.add_argument("corner", choices=("fast", "typ", "slow"))
args = parser.parse_args()
corner = args.corner
delay = {"fast": "min", "typ": "typ", "slow": "max"}[corner]
out = Path("build/signoff") / args.final.parent.name / corner
out.mkdir(parents=True, exist_ok=True)
(source,) = (args.final / "sdf").glob(f"nom_{corner}_*/*.sdf")
raw = source.read_text()
head, top, *cells = raw.split(" (CELL\n")
if '(CELLTYPE "tt_um_jane")' not in top or "(TIMESCALE 1ns)" not in head:
    raise ValueError("expected tt_um_jane OpenSTA SDF in ns")
# OpenSTA writes equal min and max values but omits typical metadata.
# Fill the middle field only when the header endpoints are identical.
if corner == "typ":
    head = re.sub(r'\((VOLTAGE|TEMPERATURE) (-?[0-9.]+)::\2\)',
                  r'(\1 \2:\2:\2)', head)
# Icarus 13 aborts on vector and escaped hierarchical interconnect endpoints.
# Keep scalar arcs, and only standard-cell instances with specify blocks.
scalar = "".join(line for line in top.splitlines(True)
                 if "INTERCONNECT" not in line or ("[" not in line and "\\" not in line))
kept = [cell for cell in cells if '(CELLTYPE "sg13cmos5l_' in cell]
if len(cells) - len(kept) != 2 or not all("RM_IHPSG13" in cell for cell in cells if 'sg13cmos5l_' not in cell):
    raise ValueError("unexpected missing macro or extra cell type")
annotated = head + " (CELL\n" + scalar + "".join(" (CELL\n" + cell for cell in kept)
sdf = out / "scalar.sdf"
sdf.write_text(annotated)
for arc in ("INTERCONNECT", "IOPATH"):
    print(arc, annotated.count(arc), "of", raw.count(arc), flush=True)
    if not annotated.count(arc):
        raise ValueError("empty delay set")
libs = Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l/libs.ref"
std = libs / "sg13cmos5l_stdcell/verilog"
ram = libs / "sg13cmos5l_sram/verilog"
binary = out / "sim"
with (out / "compile.log").open("w") as log:
    subprocess.run(["iverilog", "-g2012", "-gspecify", "-ginterconnect", "-T" + delay,
                    "-DFUNCTIONAL", "-DSIM", "-s", "sdf_tb", "-o", binary,
                    std / "sg13cmos5l_udp.v", std / "sg13cmos5l_stdcell.v",
                    *(ram / f"RM_IHPSG13_1P_{size}x16_c2_bm_bist.v" for size in (256, 1024)),
                    ram / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
                    args.final / "nl/tt_um_jane.nl.v", "test/sdf_tb.sv"],
                   stdout=log, stderr=subprocess.STDOUT, check=True)
report = out / "simulation.log"
with report.open("w") as log:
    subprocess.run(["vvp", "-N", binary, "+sdf=" + str(sdf)], stdout=log,
                   stderr=subprocess.STDOUT, check=True)
lines = [s for s in report.read_text().splitlines() if "TIMINGCHECK not supported" not in s]
if not any(s.startswith("PASS:") for s in lines) or any(
        tag in s.upper() for s in lines for tag in ("ERROR", "WARNING", "FATAL")):
    raise SystemExit(f"Check {report}")
print(*lines, sep="\n")
