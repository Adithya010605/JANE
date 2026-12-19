# Jane V2-B asymmetric protocol emulator

IHP SG13CMOS5L • Tiny Tapeout 8×4 • SystemVerilog • ISA 1.1

Two engines each alternate between two contexts. Mirrored instruction SRAMs allow two independent fetches every clock. At 60 MHz each normal context has 30 million slots per second. In mixed mode context 0 runs every clock while contexts 2 and 3 keep their normal slots.

Start with the [V2-B architecture and comparison](docs/v2b.md), [example programs](experiments/isa/v2a) and [host interface](docs/host.md). Run `make compare-schedules` for the model benchmarks. The tags `baseline-v1` and `benchmark-v2a-dual-barrel` preserve earlier designs.

**The demonstration worth building** is a faulty device you can reprogram. Load a normal I²C target, reload it to stretch SCL on just the third byte, then have it NACK a selected transfer. Show the observed bus trace alongside the assembler's predicted trace. Keep an unrelated UART transmitting during the fault. After freezing RTL, add a user-defined pulse-width link with a delayed response, using only the assembler and host loader. Publish the same netlist hash for both demos. Target mode and trace capture are stretch work. The firmware-only pulse link and an externally captured trace are the lower-risk demonstration.

## Engineering notes

- [Research and alternatives](docs/research.md) compares seven architectures and connects papers and implementations to specific design decisions.
- [Architecture and firmware](docs/architecture.md) defines the timing contract, proposed ISA, host and pin mapping, example programs and limits.
- [Core-edge simulator](experiments/isa/machine.py) models normal and fast execution, input synchronization and packet transfers.
- [Link simulations and architecture decision](docs/links.md) identifies what runs in firmware, external assumptions and remaining gaps.
- [ISA 1.1](docs/isa.md) defines the encoding and links the expanded protocol tests.
- [ISA freeze and transaction tests](docs/transactions.md) records the 1.0 decisions, tested transfers and limits.
- [Stress report](docs/stress.md) records protocol coverage, negative controls and measured model limits.
- [Physical design](docs/physical.md) records the measured memory costs, SRAM power strategy, timing constraints and sign-off gates.
- [Verification and delivery](docs/verification.md) lays out independent test oracles, formal properties, physical checks, a calendar and scope cuts.

## What has evidence today

Run `python3 experiments/schedules.py` for the V1 timing study. It checks ideal SPI edges, UART sample positions and I²C clock intervals. At 60 MHz, the proposed schedule allows 130 thread slots per 115200-baud bit, 6 per half-period at 1.25 MHz SPI, and 38 per Fast-mode I²C bit before extra stretching. These are design targets. Board delays and actual instruction paths still need verification.

The [memory experiment](experiments/word_store.sv) mapped a 256×16 flip-flop store to 10,770 cells in an IHP library. Its cell area was 11.56 times the bare SRAM footprint. See the [reproduction steps](docs/physical.md#measured-storage-cost) for the comparison limits.

The [SystemVerilog core](src/jane_core.sv) implements two dual-context engines and a concurrent fast path with external memory and FIFO interfaces. Run `make core` for cycle comparisons. The [decoder](src/jane_decode.sv) and [execution datapath](src/jane_execute.sv) implement one ISA 1.1 opportunity. Run `make rtl` for lint, synthesis checks, formal properties and model comparisons. The [integrated system](docs/memory.md) adds program and packet SRAM, a fast store and eight byte queues. Run `make memory` for portable tests or `make ihp` to fetch checksum-pinned IHP behavioral models and test the macro configuration. Run `make host` for the [SPI loader, programmable pin routing and UART pin test](docs/host.md). See the [V2-B physical comparison](docs/v2b.md#physical-comparison) for the 8×4 floorplan, extracted 60 MHz timing and sign-off checks. Base shuttle integration on the [official template](https://github.com/TinyTapeout/ttihp-verilog-template).

V2-B closed timing at 60 MHz and passed LVS and [all 10 local prechecks](benchmarks/9c86bf8-precheck.xml). See the [three-way comparison](docs/v2b.md#physical-comparison).

V2-A closed timing at 60 MHz, passed LVS and passed [all 10 local prechecks](benchmarks/c3b910c-precheck.xml). See the [V2-A results](docs/v2a.md#physical-comparison) for the tradeoffs.

The V1 60 MHz baseline passed local LVS and all 10 Tiny Tapeout prechecks. See the [physical benchmark](docs/signoff.md) for the exact artifact hashes, SDF limitations and repeatable comparisons.

## Development

Use Python 3.10+, PyYAML, GNU Make, Verilator, Icarus Verilog and Yosys (tested with 0.66). The Python models use only the standard library. Run `make verify` from the repository root. The default checks are independent of the PDK. Technology-specific mapping is separate and described in [physical design](docs/physical.md).

Stage only the sources, tests and documentation for one change. Review `git diff --cached`, then run `make verify-staged` before committing. This exports the index to a temporary directory and runs the suite there so missing files and unstaged fixes cannot mask failures. Keep generated waveforms and reports under `build/`. Record tool versions, constraints and assumptions with published measurements.
