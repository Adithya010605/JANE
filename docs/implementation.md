# CMOS5L physical implementation

> Historical V1 document. See [V2-A](v2a.md) for this branch. Use the `baseline-v1` checkout to reproduce V1.

The [manifest](../info.yaml) requests the 8×4 slot. The [configuration](../src/config.json) targets 16.666 ns and selects JANE_IHP for both single-port memories. Both use FS orientation with signal pins facing into the tile. Coordinates are measured in µm.

| Instance under system_i | Lower left | Width × height |
| --- | --- | --- |
| program_ram.program_store.ram | 228.16, 3.78 | 236.8 × 118.78 |
| packet_ram.packet_store.ram | 1172.32, 3.78 | 236.8 × 336.46 |

The 1724.16 × 710.64 boundary comes from the tt-support-tools 8×4 DEF at a329b99. The x origins preserve the example's 3.36 µm reference plus five and 26 vertical PDN pitches respectively. Check final placement after grid snapping. Both supply rails and ground are declared for each SRAM. The custom PDN script and Project.ExtendPowerStripes extend Metal4 over the macros. The example relaxes early PDN and overlap checks and disables Magic DRC. Review all affected markers, check final IR connectivity, run LVS and require clean KLayout DRC and Tiny Tapeout precheck.

## Reproduction

- Run `make layout-check` with Python, PyYAML, Verilator and Yosys. It synthesizes the manifest, compares flattened macro names, and checks declared geometry and supplies. This static check cannot establish connectivity.
- Run `scripts/screen-timing` for the typical-corner pre-layout diagnostic. It uses checksum-pinned Liberty files and a local OpenSTA or a pinned Docker image. The script reports violations without enforcing sign-off. Inspect `build/sta/timing.log` and `build/sta/map.log`.
- The manual [GDS workflow](../.github/workflows/gds.yaml) runs the ttihp27a build and precheck actions. For local runs place tt-support-tools at tt/, install its requirements and LibreLane 3.1.0rc1 in a Python 3.11 environment, and provide Docker. From the repository root run the following commands. The harden tool replaces runs/wokwi, so archive any earlier results first.

```sh
python tt/tt_tool.py --create-user-config --pdk ihp-sg13cmos5l
python tt/tt_tool.py --harden --pdk ihp-sg13cmos5l
```

## Routed experiment at 60 MHz

The first LibreLane synthesis mapped 15,948 cells including two hard macros. Standard cells alone totalled 273,125 µm². The selected route reports 39.20% utilization and 26.03% global routing resource usage with zero overflow. The 8×4 boundary and SRAM locations were checked on the selected GDS. The first three experiments reused a global routing checkpoint. The fourth reused the detailed placement checkpoint and rebuilt the clock tree before routing. The table uses extracted values from OpenROAD.STAPostPNR. Counts are the worst corner in each category.

| Post-global-route repair | Setup slack (ns) | Hold slack (ns) | Cap violations | Slew violations |
| --- | ---: | ---: | ---: | ---: |
| Disabled | +1.1057 | +0.0838 | 16 | 20 |
| 35% cap and slew margins, 250 µm maximum wire | +3.1548 | +0.0745 | 1 | 1 |
| Same margins with 150 µm maximum wire | +2.0962 | +0.0770 | 0 | 0 |
| Selected, 150 µm wire target and 120 µm CTS buffer spacing | +2.0799 | +0.1002 | 0 | 0 |

The 250 µm route missed the program memory A_MEN transition and A_DOUT[12] capacitance limits. The shorter target cleared both. Four clock-tree buffers still drove 16 loads against a limit of 8. Setting CTS_DISTANCE_BETWEEN_BUFFERS to 120 µm cleared all four fanout violations. The selected route has zero setup and hold TNS, routing DRC errors, antenna violations and disconnected pins. The slow setup path runs from local_addr[0] to local_addr[2]. The shortest fast-corner hold path feeds running[0] back to itself. All three views use nominal extracted RC. Physical corners are labelled by the standard-cell libraries. The SRAM fast view is characterized at −55 °C.

| Standard-cell corner | Setup slack (ns) | Hold slack (ns) |
| --- | ---: | ---: |
| Fast, 1.32 V, −40 °C | +9.7540 | +0.1002 |
| Typical, 1.20 V, 25 °C | +7.3662 | +0.2807 |
| Slow, 1.08 V, 125 °C | +2.0799 | +0.6060 |

**Open findings.** The router warned about off-grid SRAM terminals and unsupported LEF58 enclosure syntax. See the [sign-off benchmark](signoff.md) for independent connectivity and timing checks. The IR report confirms all VPWR and VGND shapes connect after stripe extension. No board voltage-source locations were supplied. The report does not establish board-level voltage drop.

Run `python3 scripts/check-route.py runs/wokwi` to audit the final metrics and IR report. It exits nonzero for negative slack, nonzero TNS, electrical or routing violations, disconnected pins or missing power connectivity evidence. Run `PDK_ROOT=/path/to/pdk scripts/gate-host` for zero-delay functional simulation with the PDK standard-cell and SRAM models. The optional first argument overrides the netlist path. This checks the host, one UART frame, SPI full duplex and an I²C probe with clock stretching. The selected pre-fill detailed-routing netlist passed all four test groups with the shuttle PDK models. Its SHA-256 was `be2c073ea8a51a170f5321572cbaae850de0a335e96cfa9e9854b42bed3a4ad6`. The SDF smoke tests are recorded separately. Analog pad behavior and full protocol compliance remain open.

The local experiment used LibreLane 3.1.0rc1, PDK e73adb4045731ddec21634146d536380057f6a26, Yosys 0.66 and OpenROAD 26Q3-771-g7cfb2105c9 from the ORFS container. The Tiny Tapeout utilities generated the merged config. LibreLane ran in stages with locally supplied executables and a separate KLayout stream-out. This is a development result. The selected resolved configuration matched a fresh manifest merge and LibreLane lint run. Tiny Tapeout boundary, layer, cell-name and pin-label checks passed with KLayout 0.30.7. Full-deck checking of earlier exploratory layouts was stopped during connectivity analysis when those layouts were superseded. The [sign-off benchmark](signoff.md) tracks the subsequent checks on the selected GDS. The selected GDS SHA-256 is `d4f2e6a8ab2ebcfbde6c3776c4f669fbe304959948207b5678cab1afc650d7b9`. Generated artifacts stay out of Git.

## Timing screen

Yosys 0.66 and OpenSTA 3.1.0 reported 230,176 µm² of mapped cells excluding SRAMs, +3.065 ns core setup slack and **−0.224 ns hold slack** to the program SRAM A_ADDR[4] pin. Its 0.241 ns arrival precedes the 0.465 ns hold requirement. The longest setup path ran from the context zero PC to the context three output latch. The Fast and Normal paths share logic.

This screen assumes ideal clocks, no extracted wires, typical 1.20 V 25 °C cells and illustrative 2 ns external delays. It does not model board timing or resolve asynchronous reset release. A slower clock cannot fix a same-edge hold failure. Inspect resizer hold repair and extracted min and max paths after CTS and routing at all required corners.

## Provenance

Adapted the [Tiny Tapeout IHP template](https://github.com/TinyTapeout/ttihp-verilog-template/tree/3b87b05b738e62103995470f655c4d218d6407fb) manifest and workflow for Jane. The [Tiny Tapeout SRAM example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db) supplies librelane_plugin_sram_pdn.py, odb_stripes.py and src/pdn_cfg.tcl. Its src/config.json and src/sram_bb.v were adapted for two SRAMs. See the [upstream Apache 2.0 license](../third_party/TinyTapeout-LICENSE).
