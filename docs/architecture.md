# Selected architecture and programming contract

**Normal mode** — a digital, single-clock SystemVerilog design, four hardware contexts and one 16-bit instruction path. Use a synthesizable subset accepted by Yosys, Verilator and Icarus. Keep assertions in verification wrappers where frontend support differs. Use Python for the assembler, model, host tools and cocotb. Hardcaml is optional in the competition and unnecessary here.

**Fast mode** — while stopped, select one exclusive context with a preloaded 32×16 combinational instruction store. Bypass registered SRAM fetch. Commit one instruction per clock, including branches. Other contexts stay stopped. No misses or live mode changes. The physical acceptance test is timing closure on the local PC → instruction → branch/IO → register path. [Architecture decision and evidence](links.md) covers the separate 2 KiB packet store, service requirements and scope. The four-stage diagram and slot timing below describe normal mode only.

## Which parts can change?

| After fabrication | Fixed at tapeout |
|---|---|
| Instruction image, entry PCs, enabled threads, legal pin mapping, idle state, open-drain mask, shift order, loop counts, clock polarity and phase, timing, error handling, host payloads | Physical pad directions, context count, SRAM ports/depth, instruction formats, counter widths, FIFO depth, synchronizer paths and worst-case clock rate |
| Protocol role, framing and length, unusual waveforms and intentional protocol faults where resources permit | No analog PHY, differential receiver, precise analog delay line or guaranteed detection of sub-clock pulses |

A Verilog parameter alone gives the end user no flexibility. Freeze hardware parameters for sign-off. Change the supported protocol through a documented binary and configuration registers. No UART, SPI or I²C decoder belongs in the execution unit.

## Implementation blocks

```text
Board host --> synchronized host port --> load/readback ----+--> program SRAM
                       |                                    |    256 x 16, 1P
                       +--> config, TX/RX FIFOs              |         |
                       |                                    |         v
                       +<-- status        four PCs --> address mux --> instruction + tag
                                               ^                       |
                                               +--- commit <--- shared execution
                                                       |           ^
                                                       v           |
                                            registered data/OE    synchronized inputs
                                                       |           |
                                                       +-- pins ---+
```

- **Fetch and execution.** At rising edge n register PC and context tag A. At n+1 SRAM samples that address and produces data after the edge. At n+2 capture instruction and tag. At n+3 commit A, including a taken branch. At n+4 register A's updated PC. B/C/D follow one core clock apart. Carry validity and context through every stage. A disabled context inserts a bubble. Confirm the latency with the actual macro model before freezing this contract.
- **Thread state.** 32-bit feedback state, taps and seed, 8-bit PC, X and Y 8-bit counters, 8-bit TX and RX shifters, 12-bit delay, run/fault flags, four logical pin aliases P0–P3, one fixed side output alias P3, per-thread bit order and independent 4×8 TX and RX queues. Separate the pin mapping from instruction encoding. A shared execution unit updates only the tagged context. No data-dependent scheduling.
- **Time.** A slot is four core cycles. An action with delay d commits once, then suppresses the next d opportunities for that thread. Recheck delay and run at commit, so speculative fetches cannot leak effects. A failed WAIT, PULL or PUSH retries the same PC without any architectural effect. STOP/reset invalidates pending instructions before load. No interrupts, caches, variable bus grants or clock gating on this path.
- **Pin safety.** Synchronize external single-bit inputs through two core flops. Read the second stage at commit. Never use external SCK/SCL as a clock. Register driven data and OE, gate writes by a static per-pin owner, allow multiple readers and reject conflicting maps before RUN. A side action and primary action cannot address the same physical output. For open drain, keep data zero and drive only for logical zero. Logical one releases OE. In push-pull mode initialize the output value before enabling it. Stop, fault and reset release bidirectional outputs. Dedicated outputs need defined idle values.
- **Waits.** Level waits can miss pulses between slots. Start with WAIT low then WAIT high for a fresh rising edge when the precondition is appropriate. Add one selectable full-clock edge detector per context with sticky pending and overrun flags only if needed. A sticky bit cannot count multiple edges. For stuck lines allow host abort at all times and use a bounded polling loop when autonomous recovery is necessary.

## Frozen 16-bit encoding

See the [ISA 1.1 specification](isa.md) for the current bit assignments, instruction behavior and executable kernels. The firmware sketches below use informal pseudocode.

## Host and board

Start with the [ETR board](https://tinytapeout.com/specs/pcb-etr/) RP2350 or a bench controller. Suggested slow, synchronous-to-core implementation of an external SPI-like mode-0 loader, with asynchronous pins oversampled by the core. Use ui[0..2] for CS_n, SCK, MOSI and uo[0..1] for MISO and ready/error indication. Start at 1 MHz, require CS lead/trail margins, sample on detected rising edges and change MISO on detected falling edges. Measure setup and hold including the board path. This fixed management port only transfers commands and data.

| Context | Demonstration mapping | Notes |
|---|---|---|
| A | UART TX uo[2] | Idle high |
| B | UART RX ui[3] | Separate thread for full duplex |
| C | MOSI uo[3], MISO ui[4], CS_n uo[4], SCK uo[5] | P3 maps to SCK |
| D | SDA uio[0], SCL uio[1] | Pull both lines up externally, both readable and releasable |

Leave ui[5..7], uo[6..7] and uio[2..7] free for new programs or debug. Check the [board pinouts](https://tinytapeout.com/specs/pinouts/) before wiring and document any adapter. The core uses 1.2 V, the board exposes 3.3 V digital I/O. Check external voltage compatibility.

**Loader contract.** CS frames command, address/context, length and payload bytes. Transfer 16-bit words low byte first. Accept complete bytes only and reject out-of-range bursts. Give each stopped image a sequential committed-word count wide enough for 256. Invalidate on a failed load. RESET → STOPPED → LOAD from address zero → readback compare on host → CONFIG → prefill queues → RUN. Validate entry points, guard fetches outside loaded length and lock program writes and mapping until stopped. HALT/abort flushes tags. Support status, FIFO burst read/write and abort during RUN. Never let a host command take an instruction slot. Reload after deselection or power loss.

**Throughput limit.** At 1 MHz even a perfect serial host moves at most 125 kB/s each direction before headers. A continuous 1.25 MHz SPI stream needs 156.25 kB/s each direction. Four bytes last 25.6 µs. Demonstrate preloaded short transactions and report inter-transaction gaps. Measure real host service time and sustained bandwidth. For continuous streams evaluate a faster tested port, autonomous generated data or a separate buffered data SRAM. No shared-port DMA that steals instruction fetches.

## Firmware feasibility at 60 MHz

The [schedule study](../experiments/schedules.py) uses 15 million thread slots/s. For any clock, the assembler should round absolute target times to slots, difference successive rounded times, subtract instruction costs and reject negative slack. Emit a listing of edge time, sample time, pin, earliest/latest path and assumptions. Mark an externally blocked interval as unbounded until an observed event re-anchors it. Use a bounded control-flow walk for counted loops and require explicit bounds for other cycles.

**UART 8N1.** Use 130 slots/bit for 115200 baud (+0.160%). Pseudocode for a complete TX loop with the idle level configured high, LSB first, and direction already enabled follows.

```text
next: PULL
      LDI X,8
      SET TX,0 [129]
bit:  OUT TX [128]
      LOOP X,bit
      SET TX,1 [129]
      BR always,next
```

An OUT consumes 129 slots including delay, then LOOP consumes one. The stop interval can grow between frames. For RX detect low, recheck at half a bit, sample eight centers one bit apart, check stop and push status/data. A false start must rearm. On a stuck-low break wait for high before resynchronizing. Handle FIFO full explicitly. At 50 MHz with ±2% peer error and 0–2 slots of detection lag, constant 12-slot sampling at 1 Mbaud fails the model. Rounding each center bounds the modeled offset to 0.374 bit. Validate with a phase sweep before claiming that rate.

**SPI controller.** For each bit, issue OUT with side=CPOL XOR CPHA, then IN with side=inverted first level, each [5]. Unroll eight pairs for the simplest constant spacing. Assert CS before the sequence and restore idle SCK before releasing CS. For CPHA=0 the first OUT preloads data and a final SET supplies the last trailing edge. For CPHA=1 the first OUT creates the first leading edge. Check MISO is valid early enough for the synchronized IN. Otherwise move the sample into a separate slot and recalculate timing. Begin with one byte, then test multibyte CS and FIFO policy. Two slots per bit imply a 7.5 MHz ideal edge-generation ceiling, with no allowance for loop overhead or input timing.

**I²C controller.** Start with single-controller 7-bit addressing. Verify both lines high for the bus-free interval, generate START, send address/RW then data, release SDA for ACK, branch on NACK, and STOP. Add repeated START, read, final NACK and stretching. For Fast-mode allocate 24 low slots and at least 14 from SCL release to the next low command. One possible ordinary bit is SET SCL low [5], OUT SDA [17], SET SCL release, WAIT SCL high [11], LOOP. That is 6+18 low and 1+12+1 high-side slots with immediate WAIT success. Longer rises or stretching extend the period. For Standard-mode use 75+75 slots with correspondingly longer delays. Rebudget ACK and transition paths separately. Check physical SDA timing relative to actual SCL thresholds, especially on slow falls. Validate against [UM10204 Table 11](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). Do not claim multi-controller support without arbitration and recovery tests.

## Expansion order

1. Add a completely new pulse protocol after RTL freeze. Encode zero as 2 µs high, one as 6 µs high, total period 10 µs, then release the line for a reply. Show the same binary hardware responding to two timing profiles. A second example could shift JTAG data using P3 as TCK.
2. Add capture of synchronized input transitions with a shared clock counter, sticky overflow and a small trace queue. Define timestamp wrap and maximum event rate. Test the I²C fault demonstration against an external decoder. A target waiting for host data must stretch lawfully or NACK.
3. Low-speed USB at 1.5 Mbit/s gives 40 core clocks or 10 slots/bit. First test offline NRZI, stuffing, CRC and end-of-packet vectors. Budget recovery, turnaround and external line interface separately. A packet encoder alone is not a USB device.
4. At 10 Mbit/s only six core clocks or 1.5 slots/bit remain. A Manchester half-bit is three clocks, shorter than one slot. Direct per-edge software output is infeasible in normal mode. Fast mode has demonstrated timed writes with ideal service. Try a generic programmable symbol shifter only after the core passes, with appropriate external circuitry and clock accuracy. Distinguish a PHY-assisted link from raw line coding. CAN likewise needs a transceiver and bit-level arbitration. Defer these before risking the base submission.

### A firmware-only test of generality

The pulse-width link should handle arbitrary bytes from the host. Use BR on the next TX bit to select one of two high durations. Both paths must consume a bit. For a zero, OUT at the falling edge consumes the bit. For a one, OUT while high leaves the level unchanged, then SET low at the falling edge. Equalize both paths up to the next rising edge. Freeze the netlist before writing the final challenge program.

At 60 MHz the rising-edge interval is 150 slots. For a simple proof of concept the host can instead compile a known burst directly to pairs of SET instructions. A zero emits SET high [29], SET low [119]. A one emits SET high [89], SET low [59]. Eight symbols cost 16 words. Add DIR to release the line, WAIT for a reply, then IN at a specified offset. That approach needs no TX condition and works for precomputed bursts, but it requires reloading the image for different data. Test both profiles and disclose whether payloads are streamed or precompiled.

## First cycle model

The [core model](../experiments/isa/machine.py) implements the selected A/C hybrid. Separate dual processors (B) remain an alternative if single-cycle local execution cannot meet timing or if two simultaneous high-rate streams become the priority. No comparative synthesis of the three CPUs has been performed.

Construct a Machine with a shared image, absolute entry addresses and per-context configuration. Each tick advances one rising edge. A normal-mode context i first retires at edge 3+i and gets another opportunity every four clocks. The tag and PC pass through address, synchronous read and instruction registers. Pending delays suppress instruction effects. Fast mode reads a local image combinationally and first retires at edge zero. Instantiate a fresh machine to model reloading while stopped. Both modes reuse the reference execution function, so agreement checks timing and state sequencing but cannot independently validate opcode semantics.

The optional Packet model transfers a single one-way burst. A source issues a word read, delivers the low byte on the next edge and the high byte when space allows. A sink packs adjacent bytes, zero padding the last odd one. Queue decisions use pre-edge occupancy. With cold queues and an initial PULL the transmitter retries on edges 0 and 1. Capture timestamps are core edges. Packet completion denotes transfer into the TX queue or out of the RX queue, not the final transmitted bit.

Run `python3 -B -m unittest discover -s experiments/isa -p test_machine.py -v`. Tests cover slot timing, isolated stalls, abort and aligned Manchester transfers through 2,048 bytes. RX starts seven core edges after TX with a three-slot startup delay and relocated loop target. Inputs are logical bundles with two sampling stages. Physical mapping, pad delays, independent clock recovery, actual SRAM models, reset sequencing and live host configuration remain outside this model.

## RTL boundary

The [core](../src/jane_core.sv) uses synchronous active-low reset. Supply a one-cycle start pulse while stopped. Reset or abort takes priority over start. Hold configuration and memory contents stable until all enabled contexts stop. The loader must validate image bounds, entries, pin ownership and fast-mode eligibility first. In fast mode enable only context zero and load at most 32 words. Each context occupies the corresponding low-to-high slice in the packed configuration buses.

The first rising edge after start is edge zero. Drive the normal memory as a registered read of imem_addr and supply the local instruction combinationally. The core handles address issue, tags, register writeback, delay, synchronization, fault and abort. The ninth PC bit catches fall-through past address 255. Normal mode keeps disabled contexts' slots empty.

FIFO heads and flags are pre-edge inputs. Consume the one-hot pop/push strobes at the rising edge. The [system wrapper](memory.md) supplies separate four-byte TX and RX queues for each context. Data and OE are logical pin bundles. External logic must map them onto physical pads and apply static ownership. Synchronize reset release in the wrapper. Configuration must give defined idle values even before the first start.
