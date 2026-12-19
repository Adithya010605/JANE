# Jane V2-A dual barrel

This experiment changes how often an instruction can execute. The [ISA 1.1 encoding](isa.md), four contexts, GPIO routing, 32-word exclusive fast store and single packet mover are unchanged. Compare against the immutable `baseline-v1` tag.

## Schedule at a 60 MHz input clock

| Property | V1 | V2-A |
| --- | --- | --- |
| Normal execution engines | 1 | 2 |
| First normal execution edge per context, starting at edge 0 after launch | 3, 4, 5, 6 | 1, 2, 1, 2 |
| Clocks between slots for a context | 4 | 2 |
| Normal slots per second per context | 15 million | 30 million |
| Peak aggregate normal slots per second | 60 million | 120 million |
| Exclusive fast slots per second | 60 million | 60 million |
| Physical program SRAMs | 1 | 2 |
| Unique normal instruction words | 256 | 256 |

The [core](../src/jane_core.sv) gives contexts 0 and 1 to one [engine](../src/jane_pair.sv) and 2 and 3 to the other. Each SRAM samples a PC at edge n. The engine uses the registered word at edge n+1 while the other context fetches. A taken branch updates its PC before its next fetch at n+2. A wait, delay, FIFO stall or disabled context consumes its own slot. Scheduling has no cache misses or arbitration. Two simultaneous pushes can carry distinct bytes. The FIFO and host interfaces still limit sustained throughput.

Bank 0 writes both SRAMs in one cycle. The [driver](../host/jane.py) reads both copies using banks 0 and 3 before execution. Bank 3 rejects writes and uses the same valid prefix. A shorter load hides the previous tail in both copies. For V1 hardware use the V1 driver. The V2-A driver expects replica readback.

## Repeat the comparison

Run `make compare-schedules` for the [cycle model experiment](../test/compare_schedules.py). The echo loop uses identical words on both designs. It pulls a byte, copies TX to RX, pushes the byte and branches. Counts exclude 100 warm-up clocks and cover 12,000 measured clocks. The ideal external agent checks each received byte and offers one byte to each non-full TX queue per service interval.

| Model measurement | V1 | V2-A |
| --- | ---: | ---: |
| Four-context echo, service every clock | 3,000 bytes | 6,000 bytes |
| Four-context echo, service every 100 clocks | 480 bytes | 480 bytes |
| Exclusive fast echo, service every clock | 3,000 bytes | 3,000 bytes |
| Stable input to output for WAIT then SET | 6–9 clocks | 4–5 clocks |

Latency includes the two input synchronizer stages and sweeps arrival phase across all four contexts. It excludes the pads, board, metastability and mux delays. The echo rates describe a synthetic FIFO service model. A single management SPI link cannot service four queues every clock.

The UART test runs two links simultaneously, 0 to 2 and 1 to 3, with all 256 byte values and complementary traffic. Both designs use 520 clocks per bit. Time-sensitive code must use the [retimed programs](../experiments/isa/v2a) on V2-A. A UART bit takes 260 slots. OUT occupies 256, DELAY 2 occupies three, and LOOP occupies one. The original programs in the parent directory and the original schedule study retain V1 timing.

Run `make core memory host` for RTL differential checks, SRAM and packet tests, and management-port replay. The pin tests cover UART TX, SPI mode 0 and I²C address probing with clock stretching. The paired UART links run in the model. Run `make ihp` to substitute the foundry memory models. Protocol experiments elsewhere in the repository do not by themselves establish V2-A pin timing.

## Physical comparison

The [V2-A benchmark](../benchmarks/c3b910c.json) records the routed design from `c3b910c` and deltas from [V1](../benchmarks/c08a18c.json). Both use the 8×4 Tiny Tapeout boundary, the same CMOS5L libraries and a 16.666 ns constraint. The new 256×16 replica sits at (677.76, 3.78) µm with FS orientation. Its 236.8 × 118.78 µm footprint adds about 0.0281 mm². The V2-A placement target was reduced from 60% to 52% after seeing congestion in the first attempt. The comparison includes this physical tuning along with the RTL changes.

| Extracted result | V1 | V2-A |
| --- | ---: | ---: |
| Worst setup slack (slow) | +2.0799 ns | +1.5894 ns |
| Worst hold slack (fast) | +0.1002 ns | +0.0571 ns |
| OpenROAD utilization | 39.1978% | 43.2454% |
| Wire length | 1,155,417 µm | 1,336,891 µm |
| Vias | 144,959 | 162,284 |
| Estimated typical power | 12.767 mW | 14.158 mW |
| Estimated peak VPWR / VGND drop | 0.268 / 0.202 mV | 0.319 / 0.256 mV |

The typical power estimates use default activity without a workload trace. The voltage-drop runs use modeled supplies without board source locations. Neither is a silicon measurement. Both rails have complete connectivity after stripe extension. Setup and hold TNS are zero. Route DRC, antenna, fanout, slew, capacitance, disconnected pins and Netgen LVS each report zero violations.

Magic reported 76 Metal4 obstruction overlaps. The [geometry audit](../scripts/check-overlaps.py) located 24 inside each instruction macro and 28 inside the packet macro. No marker intersected macro Metal4 drawing geometry. Preserve the original markers for review.

All 10 local Tiny Tapeout checks passed, including the full KLayout SG13CMOS5L DRC. The [original precheck report](../benchmarks/c3b910c-precheck.xml) covers the GDS, LEF and netlist identified by the benchmark hashes.

### Gate-level findings

The initial mapped design returned unknown bits on the first FIFO echo. Tracing the TX pointer back to the delay counter exposed unknown state during reset with unread SRAM outputs. V2-A now presents a NOP to decode on invalid fetches. No SRAM contents are assumed at reset. The corrected synthesis and final routed netlists both passed the complete zero-delay host replay with the IHP models.

At 16.666 ns, fast, typical and slow SDF smoke tests passed for management SPI, fast GPIO and abort. Observed clock-root delays were 0.191, 0.267 and 0.398 ns respectively. The [Icarus runner](../scripts/sdf-host.py) retained 47,442 of 47,806 interconnect arcs and 66,110 of 66,158 IOPATH arcs. It skips vector and escaped interconnect endpoints and uses behavioral macro models. Timing checks rely on extracted STA. The broader zero-delay host tests and these partial SDF tests cover different risks.

### Reproduce

Run the [Tiny Tapeout flow](implementation.md) with this branch's manifest and configuration. The local comparison used LibreLane through OpenROAD.IRDropReport, KLayout.StreamOut, then Magic.WriteLEF through Checker.LVS. Set the two directory variables to the matching stages of a new run. Use the same directory for both if it contains all reports.

```sh
route=src/runs/v2a2
signoff=src/runs/v2a-signoff
python3 scripts/check-route.py "$route"
python3 scripts/check-overlaps.py "$signoff"/final/gds/tt_um_jane.gds "$signoff"/*-magic-spiceextraction
python3 scripts/benchmark.py "$signoff" --compare benchmarks/c08a18c.json
scripts/gate-host "$route"/final/nl/tt_um_jane.nl.v
for corner in fast typ slow; do
    python3 scripts/sdf-host.py "$route/final" "$corner" || exit 1
done
```

Set PDK_ROOT to the directory containing ihp-sg13cmos5l. Use the GDS, LEF and gate netlist from the same sign-off run when repeating precheck. Keep the precheck reports directory present and writable.

### Decision

Develop concurrent protocols on V2-A. The extra 4.05 percentage points of utilization buy twice the normal execution slots and reduce the maximum modeled WAIT-to-SET delay by four clocks. Preserve V1 for host-limited work and as the timing reference. V2-A has less hold margin, and a second instruction SRAM cannot improve the single host port or exclusive fast mode. Measure sustained packet service with representative traffic before spending more area on execution engines.
