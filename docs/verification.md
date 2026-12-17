# Verification and delivery

The chip is a programmable machine. Test it with legal and illegal programs, then test the firmware through the external pins. Passing a loopback between two copies of the same design can conceal a shared bug.

## Independent checks

1. **Toolchain.** Write a small two-pass Python assembler. Produce a binary, symbol table, human-readable listing, program length and timing report. Unit-test hand-encoded golden words, all instruction formats, alias conflicts, branch ranges, counter boundaries, invalid images, loops and timing rejections. Require combined images to fit the selected store. Keep the decoder in the reference model independent of the assembler's pack functions.
2. **Instruction model.** Implement a pure Python state machine on binary words. Drive it with recorded synchronized inputs and host operations. On every core edge compare RTL thread ID, PC, instruction, commit/stall, next PC, register effects, FIFO events and pin writes. Compare idle cycles too. Keep this trace simulation-only. Check a separate wall-clock model of slot cadence so that a wrong RTL tag cannot choose its own reference.
3. **SystemVerilog RTL.** Lint with Verilator, simulate under Icarus/cocotb for four-state behavior, use Verilator for long random runs and check Yosys synthesis early. Exercise both the inferred store and the real SRAM model with matching read latency. Start from unknown memory and randomized unreset state. Load through the public port in end-to-end tests.
4. **Independent wire oracle.** Drive the DUT with behavioral peers using physical time, unrelated clock phases and jitter. Monitor only pin waveforms, including OE. Decode bytes and check timing independently of the program listing. Model I²C as resolved open drain with delayed rise and independently controlled pulling devices. Check for active-high drive even if the resolved value looks right.
5. **After routing.** Run the template gate-level job with the correct models. Boot, load/readback, branch, WAIT, simultaneous UART/SPI/I²C, open-drain release, abort, reset mid-byte and reload. Use external checks that survive flattening. Functional gate simulation cannot replace extracted STA. If available, use the same loader and programs on FPGA with a synchronous BRAM wrapper, logic analyzer and real peers. Save traces and state the board/clock. FPGA success does not establish ASIC power or timing.

## Test matrix

| Feature | Directed tests and random variations | Required result |
|---|---|---|
| Reset and loader | Reset in every stage, interrupted writes, invalid lengths, uninitialized PC, rewrite during RUN, repeated load, stuck bus and abort | No stale commit or uninitialized instruction drives pins. A new valid image runs |
| Execution | Every opcode, taken/untaken, 0/1/max count, PC boundaries, long delay, disabled contexts, FIFO full/empty and simultaneous operations | Trace matches model. On simultaneous requests evaluate acceptance using pre-edge occupancy, document the one-cycle retry at boundaries |
| UART | 9600/57600/115200, all bytes, back-to-back frames, phase sweep, ±2% peer mismatch, false start, break, bad stop, overflow | Independent decoder and RX agree. Error and recovery behavior match spec. Keep the 50 MHz/1 Mbaud negative case |
| SPI | Modes 0–3 × both bit orders × asymmetric TX/RX data, extreme clock-to-data delays, CS timing, multiple bytes, starvation | Correct first and last edge, eight sample edges per byte, stable data windows, no mid-word stall |
| I²C | 100/400 kHz classes, zero and long stretch, address/data NACK, repeated START, read final NACK, stuck SDA/SCL, sweep rise/fall and pull-up delays | Validate tLOW, tHIGH, tSU;DAT, tVD;DAT, START/STOP and bus-free windows against [Table 11](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). Lines release on abort |
| Concurrency | A/B UART, C SPI, D I²C. Repeat with D stretching for thousands of cycles and host activity isolated to D | Bit-identical A/B/C transition timestamps for identical inputs, queues and start phase |
| Extensibility | Freeze RTL, record hash, add an unknown pulse-width protocol with two profiles | Load through the public pins, verify using a separate decoder and publish the unchanged hardware hash |

**Coverage policy.** Track instruction × stall/success where legal, branch × direction, delay boundary, queue occupancy × operations, context × opcode, pin mode × direction, reset × stage, SPI mode × bit order and I²C phase × fault. Count actual hits, review unreachable bins and record exclusions. Start with ten reproducible seeds per change, extend nightly as runtime allows. Save seed, image, pin stimulus, tool versions, first divergent edge and minimized waveform for every failure. Mutate a delay by one, invert OE, leak a stale tag and swap CPHA to confirm the tests catch each bug.

## Formal work

Use SymbiYosys/Yosys with supported immediate assertions and explicit past-valid guards. Separate the core from the SRAM implementation with a checked one-port latency model. Prove control properties inductively where tractable. For bounded checks publish the depth and assumptions, and add covers for progress so a permanent reset cannot pass vacuously.

| Property | Harness and acceptance |
|---|---|
| Slot isolation | With RUN stable, each enabled thread gets an opportunity every four clocks. Only its tag can retire. A failed WAIT/PULL/PUSH retains PC and produces no thread write, pin event or queue consumption. Allow independent host activity |
| Timing | An action with delay d has no next commit for that context in the next d opportunities. With no blocking, fault or abort it commits at d+1. Check zero and maximum delays with induction or a ghost countdown |
| Output safety | At most one authorized writer per pin. Open-drain enabled implies output data zero. Reset/abort priority suppresses stale commits. No instruction write while executing |
| FIFO integrity | Occupancy stays in range. Track one arbitrary accepted byte across wrap and simultaneous operations to prove order and no duplication |
| Branch and loader | Loaded PC guard and tag match, taken branch selects target at next fetch, no partially loaded image executes, STOP flushes every stage |
| Noninterference | Two copies with identical A inputs, program, configuration and A host traffic, different B–D stalls and disjoint pins. Assert equal A outputs cycle by cycle. Exclude deliberate cross-thread events and global stop |
| Progress | Bound a WAIT only under an explicit environment assumption about when the synchronized condition holds. Otherwise prove host abort always works. Digital proofs do not cover metastability or pad slew |

## Calendar and decision points

The [deadline](https://blog.janestreet.com/protocol-emulator-asic-competition/) is 18 January 2027, 23:59 AoE, equivalent to **19 January 2027, 17:29 IST**. Use January 16 IST as the internal submission target. This is an aggressive single-team plan.

| Date, IST | Deliverable and decision |
|---|---|
| Dec 17–20 | Bring template into repository, set 8×4, harden SRAM readback, freeze slot/ISA draft, hand-assemble all three timing-critical loops. Start checking combined word count |
| Dec 21–25 | Loader, scheduler, SRAM/FF wrapper, minimal assembler/model, pin safety assertions. Exit with a reloaded UART TX image, clean synthesis and first routed core |
| Dec 26–30 | UART RX, SPI modes, queues and independent peers. Measure host throughput. If macro power remains unresolved, switch to the smallest proven store that fits firmware |
| Dec 31–Jan 4 | I²C controller, stretching and errors, all four contexts running, randomized trace comparison. Run full 8×4 flow and gate simulation |
| Jan 5–8 | Fix timing and coverage holes. Freeze base hardware. Add the unseen firmware protocol. Attempt target fault injection only if all baseline checks pass |
| Jan 9–12 | Feature freeze, final routing, repeated precheck, LVS, IR, STA, gate tests and optional FPGA captures. Preserve a known-good release candidate |
| Jan 13–16 | Reproduce from clean checkout. Publish source with chosen open-source license and retained third-party notices, docs, assembler, host scripts, example images, evidence and AI-use statement. Submit public link and confirm receipt |
| Jan 17–18 | Reserve for submission or flow failures. Avoid new features |

**Cut order** — USB/Ethernet, extra trace hardware, extra target roles, high-rate SPI and larger queues. Retain reprogrammability, a working loader, documented tools, core protocols, safety checks and a passing physical flow. If the 60 MHz run fails, retime firmware for the passing clock and rerun the complete suite.

**Writing the entry.** Show exactly how to add a protocol, include measured limits and a failing case that shaped the design. Separate simulated, FPGA, routed and silicon results. Document AI-assisted research, planning and experiment generation here, then track subsequent use, human review and independent tests. Never claim an unrun test or formal proof.

## Execution datapath regression

Run `make rtl`. [Deterministic vectors](../test/vectors.py) cover every 16-bit word twice, once per bit order, comparing the [RTL](../src/jane_execute.sv) against the Python model in Icarus. The vectors vary registers, pin state and queue flags and include PC overflow. This exhausts encodings, not all operand states. [Yosys SAT assertions](../formal/execute.sv) independently check FIFO strobes, blocking conditions, HALT, fall-through carry and suppression of effects on fault or stall for arbitrary inputs.

The combinational module operates only on an eligible opportunity. Its caller gates all effects on validity, handles delay countdown and enforces safe pin states on fault/stop. Registers pack X in the low byte, followed by Y, TX and RX. Retain the ninth PC bit until the next address validity check.

## Core regression

Run `make core`. The [vector generator](../test/core_vectors.py) runs the existing Machine reference with deterministic pin inputs and queue service. The [testbench](../test/core_tb.sv) supplies a synchronous program memory, combinational fast store and modeled FIFO heads. It compares transfer strobes and pushed bytes before each edge, then pin data, OE, run and fault masks after the edge. Additional cases check concurrent branches and stalls, abort during pipeline fill and execution, and PC bounds. The protocol images are used as instruction workloads for fixed simulation windows. This test does not establish end-to-end wire compliance, SRAM macro timing or physical clock closure.
