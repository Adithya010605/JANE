# Physical benchmark for c08a18c

> Historical V1 document. See [V2-A](v2a.md) for this branch. Use the `baseline-v1` checkout to reproduce V1.

The [baseline](../benchmarks/c08a18c.json) identifies the GDS, LEF and final unpowered gate netlist by SHA-256. It covers the dual-SRAM design at 16.666 ns. The [implementation notes](implementation.md) describe the four routing experiments and tools. No RTL or layout changes were made for this measurement.

## Local Tiny Tapeout precheck

**All 10 applicable checks passed** on the identified GDS, LEF and netlist. See the [original test report](../benchmarks/c08a18c-precheck.xml). The main CMOS5L deck completed in about 78 minutes with zero reported items. The pin-label and zero-area decks also returned zero items. The unmodified precheck ran locally with tt-support-tools a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd, KLayout 0.30.7 and IHP PDK e73adb4045731ddec21634146d536380057f6a26. A redundant flat-mode diagnostic was stopped after the default deck passed. The result covers the local candidate. Hosted CI and shuttle submission remain separate.

To repeat with PDK_ROOT configured and the matching tools installed, stage the generated views alongside info.yaml. Run from the repository root.

```sh
export PDK=ihp-sg13cmos5l
final=src/runs/signoff/final
dest="$PWD/build/signoff/submission"
mkdir -p "$dest"
cp info.yaml "$final/gds/tt_um_jane.gds" "$final/lef/tt_um_jane.lef" "$dest/"
cp "$final/nl/tt_um_jane.nl.v" "$dest/tt_um_jane.v"
(cd tt/precheck && python3 precheck.py --gds "$dest/tt_um_jane.gds" --tech "$PDK")
```

## What to compare

| Metric | Value |
| --- | ---: |
| Worst extracted setup slack, slow corner | +2.0799 ns |
| Worst extracted hold slack, fast corner | +0.1002 ns |
| Setup and hold total negative slack | 0 ns |
| Utilization reported by OpenROAD | 39.1978% |
| Routed wire length | 1,155,417 µm |
| Routed vias | 144,959 |
| Estimated typical power | 12.767 mW |
| Worst VPWR / VGND drop | 0.268 / 0.202 mV |
| Netgen LVS errors | 0 |
| Detailed routing errors, antenna violations, disconnected pins | 0 |
| Max fanout, transition and capacitance violations | 0 |

Use power only for comparisons with identical activity assumptions. The estimate comes from OpenSTA's typical-corner report without a workload trace. No board source locations were provided to the IR solver. Neither number is a silicon measurement.

## Extraction and LVS

LibreLane 3.1.0rc1 resumed from the selected KLayout stream-out state. Magic 8.3.715 wrote the abstract and extracted SPICE. Netgen 1.5.337 found a unique match with equivalent pin lists, 23,926 nets and 23,879 device instances on each side of the top-level comparison. This verifies connectivity with black-box cells and SRAMs. It does not verify transistors inside those cells.

Magic reported 38 illegal overlaps of Metal4 with LEF obstructions. [The marker audit](../scripts/check-overlaps.py) scales the Magic boxes by cif_scale.txt and intersects them with the transformed macro GDS on the Metal4 drawing layer (50/0). All 24 program SRAM markers and 14 packet SRAM markers were inside their respective macro bounds. None intersected actual macro Metal4. Both power nets passed the post-extension IR connectivity checks. Keep the warning count visible and recheck the geometry on each new layout.

## Delay simulation

The [pin test](../test/sdf_tb.sv) exercises reset, management SPI, register readback, fast instruction loading, GPIO assertion and abort at 16.666 ns. Icarus 13 aborted in VPI when given the complete SDF. The [runner](../scripts/sdf-host.py) preserves 43,356 of 43,612 interconnect entries and 59,591 of 59,623 IOPATH entries per view. It excludes vector and escaped interconnect endpoints and the two macro timing models. The typical SDF header omits the middle voltage and temperature fields. The runner fills them only when both endpoints agree.

All three smoke runs passed. Root clock delay measured 0.173 ns for the fast minimum, 0.247 ns for typical and 0.373 ns for the slow maximum. Those observations confirm that simulation includes delay. They do not measure total clock skew.

The smoke test uses functional SRAM models and exercises the fast store. Icarus does not enforce timing checks. Use extracted STA for setup and hold. The separate zero-delay gate regression exercises program SRAM, UART, SPI and I²C.

## Reproduction

Use the project root and an environment with the same PDK, LibreLane, KLayout Python bindings and simulation tools. The local run used separate stage directories. For a continuous run use the same run directory for both variables.

```sh
route=src/runs/clocktrial
signoff=src/runs/signoff
python3 scripts/check-route.py "$route"
python3 scripts/check-overlaps.py "$signoff"/final/gds/tt_um_jane.gds "$signoff"/*-magic-spiceextraction
python3 scripts/benchmark.py "$signoff" --compare benchmarks/c08a18c.json
for corner in fast typ slow; do
    python3 scripts/sdf-host.py "$route/final" "$corner" || exit 1
done
```

The benchmark tool reports signed candidate-minus-baseline deltas in LibreLane units, including watts and fractional utilization. It rejects a different design name, clock period, die area or PDK name. Check the exact PDK revision and tool versions separately before attributing a difference to RTL.

To reproduce the staged extraction from this checkout's stream-out checkpoint, use a new run tag and the pre-existing merged configuration.

```sh
python -m librelane --manual-pdk --pdk-root "$PDK_ROOT" --pdk ihp-sg13cmos5l \
    --run-tag signoff-repeat --with-initial-state src/runs/layout4/01-klayout-streamout/state_out.json \
    --from Magic.WriteLEF --to Checker.LVS src/config_merged.json
```
