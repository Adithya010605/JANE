"""Cross-check the Tiny Tapeout manifest against actual flattened SRAM names."""
import json
from pathlib import Path
import subprocess

import yaml

project = yaml.safe_load(Path("info.yaml").read_text())["project"]
config = json.loads(Path("src/config.json").read_text())
top = project["top_module"]
assert project["tiles"] == "8x4" and project["clock_hz"] == 60_000_000
assert 16.66 <= config["CLOCK_PERIOD"] <= 1e9 / project["clock_hz"]
assert config["meta"]["substituting_steps"]["+OpenROAD.GeneratePDN"] == "Project.ExtendPowerStripes"
assert config["PDN_CFG"] == "dir::pdn_cfg.tcl"
sources = ["src/" + f for f in project["source_files"]]
defines = ["-D" + d for d in config["VERILOG_DEFINES"]]
subprocess.run(["verilator", "--lint-only", "--top-module", top, *defines, *sources], check=True)
Path("build").mkdir(exist_ok=True)
subprocess.run(["yosys", "-q", "-p",
                f"read_verilog -sv {' '.join(defines + sources)}; "
                f"synth -flatten -top {top} -noabc; check -assert; write_json build/layout.json"],
               check=True)
cells = json.loads(Path("build/layout.json").read_text())["modules"][top]["cells"]
actual = {n: c["type"] for n, c in cells.items() if c["type"].startswith("RM_IHP")}
expected = {}
power = []
boxes = []
for depth, height in [(256, 118.78), (1024, 336.46)]:
    cell = f"RM_IHPSG13_1P_{depth}x16_c2_bm_bist"
    macro = config["MACROS"][cell]
    assert len(macro["instances"]) == (2 if depth == 256 else 1)
    for name, site in macro["instances"].items():
        expected[name] = cell
        x, y = site["location"]
        assert site["orientation"] == "FS"
        assert 0 < x < 1724.16 - 236.8 and 0 < y < 710.64 - height
        assert abs((x - 3.36) / config["PDN_VPITCH"] - round((x - 3.36) / config["PDN_VPITCH"])) < 1e-6
        boxes.append((x, x + 236.8))
        for rail in ("VDD!", "VDDARRAY!"):
            power.append(f"{name} VPWR VGND {rail} VSS!")
    for ext in ("lef", "gds"):
        assert macro[ext] == [f"pdk_dir::libs.ref/sg13cmos5l_sram/{ext}/{cell}.{ext}"]
    assert len(macro["lib"]) == 3
    assert all(cell in path for paths in macro["lib"].values() for path in paths)
boxes.sort()
assert all(a[1] < b[0] for a, b in zip(boxes, boxes[1:]))
assert actual == expected, (actual, expected)
assert sorted(config["PDN_MACRO_CONNECTIONS"]) == sorted(power)
print("PASS: manifest synthesis, three SRAM instances, footprint bounds and supply declarations")
