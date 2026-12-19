# Jane V2-B asymmetric execution

V2-B lets one timing-critical program run at the full clock rate while two slower programs keep running. The [ISA 1.1](isa.md) encoding, four contexts, two mirrored 256-word SRAMs, 32-word local store, 2 KiB packet SRAM, host command format and 8×4 boundary match [V2-A](v2a.md).

## Which mode to use

| Mode at 60 MHz | Context 0 | Context 1 | Context 2 | Context 3 |
| --- | --- | --- | --- | --- |
| Normal, V2-A and V2-B | 30M | 30M | 30M | 30M |
| Exclusive fast, V2-A and V2-B | 60M | Off | Off | Off |
| Mixed, V2-B | 60M | Off | 30M | 30M |

Rates are execution slots per second with all available contexts enabled. In normal mode the [two engines](../src/jane_core.sv) alternate contexts 0/1 and 2/3. In mixed mode engine 0 uses its combinational local store every clock. Engine 1 independently fetches the normal program from the mirrored SRAM. Counting the first clock after launch as edge 0, the first opportunities for contexts 0, 2 and 3 are edges 0, 1 and 2. Stalls and disabled contexts leave unused slots. A context fault releases its pins without stopping its peer. Abort stops both engines.

Use normal mode for four independent links or long programs. Mixed mode gives one program twice its normal slot rate at the cost of context 1 and a 32-word limit for context 0. Peak aggregate capacity remains 120 million slots/s. The two background programs share the 256-word image, each with its own PC. Firmware delays count local slots. Reusing an unchanged normal-mode binary on the fast engine doubles its internal execution rate, including programmed waits between pin operations.

## Host sequence

1. While stopped, load the background image into bank 0. The [driver](../host/jane.py) verifies both SRAMs. Load the independent fast image into bank 1. Assemble each image from address zero.
2. Set the [entry PCs and pin maps](host.md). Register 0 bit 8 selects fast operation. With it set, valid low-nibble masks are 1, 5, 9 and 13. Context 0 must be enabled and context 1 disabled. The LSB-first mask in bits 7–4 is unchanged.
3. Configure FIFO data and optional packet transfer. A single enabled context owns the packet mover at a time. Issue START. The hardware checks every enabled entry against its own initialized store length. While running, use the host FIFOs for other contexts. Stop before reloading either store.

The [driver transcript](../test/host_image.py) provides a working example. With register 0 set to 0x105, context 0 executes the SPI controller in bank 1 and context 2 executes the I²C probe in bank 0. Their entry PCs are both zero. The matching normal test links both programs in bank 0.

## Evidence

Run `make compare-schedules`, `make core memory host` and `make ihp`. The [pin test](../test/host_tb.sv) checks both SPI directions and measures the SCK period at 48 clocks in normal mode and 24 clocks in mixed mode, equivalent to 1.25 and 2.5 MHz at 60 MHz. It checks all eight I²C address sample times and STOP relative to START against the normal run, with a 96-clock stretch, address 0xA4 and ACK.

The [system regression](../test/system_tb.sv) sweeps all fast-mode enable masks. It branches past a one-word local program while both background contexts echo distinct bytes. A separate 128-byte Manchester loopback uses the packet mover alongside background FIFO service. The [core regression](../test/core_vectors.py) compares 77 scenarios over 112,729 edges, including randomized stalls and abort phases.

The cycle model counts bytes after 100 warm-up clocks over 12,000 measured clocks. An ideal producer and consumer service each queue independently.

| Configuration | Every clock | Every 100 clocks |
| --- | ---: | ---: |
| V1 normal | 3,000 | 480 |
| V2-A or V2-B normal | 6,000 | 480 |
| Exclusive fast | 3,000 | 120 |
| V2-B mixed | 6,000 | 360 |

Mixed mode distributes the dense run as 3,000 bytes on context 0 and 1,500 on each background context. The throttled case loses one service opportunity per interval compared with four active contexts. These synthetic counts exclude management SPI overhead. The board still has one host port.

The first synthesis replay returned unknown bits on the FIFO echo. A delay counter was unknown at reset in the mapped simulation. The final [timers](../src/jane_pair.sv) have independent synchronous clears on reset, launch, abort and inactivity. The failing case is part of the host replay.

## Physical comparison

The [V2-B benchmark](../benchmarks/9c86bf8.json) records the 60 MHz run for `9c86bf8` and candidate-minus-[V2-A](../benchmarks/c3b910c.json) deltas. The [V1 results](../benchmarks/c08a18c.json) use the same 16.666 ns period and 8×4 die boundary.

| Metric | V1 | V2-A | V2-B |
| --- | ---: | ---: | ---: |
| Worst setup slack, slow (ns) | +2.0799 | +1.5894 | +1.1844 |
| Worst hold slack, fast (ns) | +0.1002 | +0.0571 | +0.0774 |
| OpenROAD utilization | 39.1978% | 43.2454% | 42.5248% |
| Wire length (µm) | 1,155,417 | 1,336,891 | 1,262,287 |
| Via count | 144,959 | 162,284 | 153,643 |
| Estimated typical power (mW) | 12.767 | 14.158 | 13.877 |
| Estimated VPWR / VGND drop (mV) | 0.268 / 0.202 | 0.319 / 0.256 | 0.266 / 0.217 |

Power uses default switching activity and IR drop uses modeled voltage sources. Placement, buffering and RTL all changed. The differences cannot be attributed solely to scheduling. V2-B adds the mixed schedule while preserving normal throughput. Budget for its smaller slow-corner setup margin when making further changes.

### Closure history

With the V2-A placement target of 52%, V2-B missed setup by 2.719 ns on a path from the context 1 running flag to the PC. Wire-length targets of 200 and 280 µm left negative setup slack and slew violations. At 58% placement density, the original 150 µm repair target closed timing but left fanout and slew violations. The 130 µm trial with 45% margins still missed slew on the packet SRAM. The selected 165 µm target with 40% cap and slew repair margins met all checks without changing clock or library limits.

Setup and hold TNS are zero. Detailed route, antenna, disconnected pin, fanout, slew, capacitance and Netgen LVS error counts are zero. Both supply nets are connected. Magic reported 76 obstruction overlaps. The GDS geometry audit found 24 in each program SRAM and 28 in the packet SRAM. None intersected macro Metal4 drawing geometry.

The final zero-delay gate replay passed in both modes. The partial SDF smoke test at 16.666 ns passed at fast, typical and slow corners with measured clock-root delays of 0.197, 0.273 and 0.405 ns. The Icarus-compatible subset retained 45,905 of 46,268 interconnect arcs and 63,129 of 63,177 IOPATH arcs. It omits unsupported endpoints and uses functional SRAMs. Use extracted STA for timing checks. The SDF test covers management SPI and fast GPIO, while mixed traffic is tested in zero-delay gates.

All 10 local Tiny Tapeout checks passed, including full KLayout SG13CMOS5L DRC. The [original report](../benchmarks/9c86bf8-precheck.xml) covers the GDS, LEF and netlist whose hashes are in the benchmark.

### Reproduction

Use the Tiny Tapeout flow with the checked-in configuration and PDK_ROOT pointing to the directory containing ihp-sg13cmos5l. The selected run resumed at OpenROAD.RepairDesignPostGRT from the first antenna-check checkpoint of the 58% placement. KLayout.StreamOut and Magic.WriteLEF through Checker.LVS used the resulting IRDropReport state and streamed GDS respectively. Substitute your run directories below.

```sh
route=src/runs/b58-165
signoff=src/runs/v2b58-signoff
python3 scripts/check-route.py "$route"
python3 scripts/check-overlaps.py "$signoff"/final/gds/tt_um_jane.gds "$signoff"/*-magic-spiceextraction
python3 scripts/benchmark.py "$signoff" --compare benchmarks/c3b910c.json
scripts/gate-host "$route"/final/nl/tt_um_jane.nl.v
for corner in fast typ slow; do
    python3 scripts/sdf-host.py "$route/final" "$corner" || exit 1
done
```
