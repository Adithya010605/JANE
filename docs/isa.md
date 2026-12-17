# Protocol engine ISA 1.1 — selected programming contract

Use the same binary encoding across A, B and C. Reassemble delay fields for each guaranteed execution rate. The hardware has to publish its instruction timing before a binary can be certified for that configuration. The [assembler](../experiments/isa/draft.py) and [kernel checks](../experiments/isa/check.py) make this proposal testable. The previous architecture sketch is superseded here for encoding and assembly syntax.

## What earned a place

- One aligned 16-bit word per instruction. On a 16-bit port an 8-bit encoding leaves only four operand bits after a four-bit opcode, so an absolute branch or byte literal needs extension or implicit state. A 24-bit word needs packing, another fetch or a wider store. A 32-bit word gives space for simultaneous actions at the price of twice the bits per instruction. Try wider words only if measured action count warrants them.
- Four logical pins with runtime mapping per context. Two bits select a pin. P3 is also the optional simultaneous output for a clock or strobe. Four pins cover standard single-lane SPI. Quad SPI with clock and select exceeds this mapping. Consider a pin group operation if a real benchmark needs it.
- Four 8-bit registers X, Y, TX, RX. X/Y count nested loops and hold comparison literals. TX/RX shift independently, enabling full duplex. MOV supports echo, saving a received byte, or reusing one payload. No flags, general register file, stack, indirect branch, load/store bus or arithmetic ALU in this version. FOLD handles parity and 8-bit recurrences. Arbitrary packet parsing is limited.
- Delay fields are specific to the instruction. This keeps a full byte address for every branch and gives common shifts up to 256 slots. Firmware can split a longer delay into action plus DELAY. Reserve an extension only after measuring an unmet use case.

## Normative bit layout

Bit 15 is the MSB. Bits 15:12 are opcode. Remaining fields below run from bit 11 to bit 0. Z means mandatory zero. Operand numbers in the prototype use decimal or 0x hex. All operands are explicit. Labels resolve to absolute word addresses in one image.

| Hex | Assembly | Bits 11..0 | On successful retirement |
|---|---|---|---|
| 0 | DELAY d | d12 | Occupy 1+d slots including this one. DELAY 0 is NOP |
| 1 | SET p v d | p2 v1 d9 | Set output latch, retain direction |
| 2 | DIR p v d | p2 v1 d9 | Set drive permission on bidirectional pin |
| 3 | WAIT p v d | p2 v1 d9 | Retry until synchronized level equals v, then delay |
| 4 | OUT p side d | p2 side2 d8 | Drive next TX bit and shift TX |
| 5 | IN p side d | p2 side2 d8 | Shift synchronized input bit into RX |
| 6 | LDI r imm | r2 Z2 imm8 | Write byte literal |
| 7 | BR cond label | cond4 addr8 | Jump if condition true |
| 8 | LOOP r label | Z3 r1 addr8 | Decrement X or Y modulo 256, jump if new value nonzero |
| 9 | PULL | Z12 | TX gets one host byte, retry on empty |
| A | PUSH | Z12 | Queue RX to host, leave RX unchanged, retry on full |
| B | MOV dst src | dst2 src2 Z8 | Copy byte, self-copy permitted |
| C | HALT | Z12 | Stop context, release bidirectional pins, dedicated outputs return to configured idle |
| D | BIT p fn d | p2 fn3 d7 | Update output using a bit operation, delay 0–127 additional slots |
| E | FOLD r src mask | r2 src2 mask8 | Shift one register with conditional XOR feedback |
| F | LFSR fn | Z8 fn4 | 32-bit serial feedback, reset or readback |

**LFSR semantics.** Each context owns 32-bit state, seed and tap mask. Configure seed and taps while stopped. RUN and function 5 RESET load state from seed. Functions 0–3 use NEXT, LAST, ZERO and ONE as in FOLD. Function 4 SHIFT uses NEXT and consumes one TX bit in configured order. For functions 0–4, take the XOR of state bit 31 and the source bit. Shift state left by one with zero fill, discarding overflow. XOR with taps only if that feedback bit is one. Functions 6–9 BYTE0 through BYTE3 copy bits 31:24 through 7:0 respectively to RX without changing state. All inputs are pre-instruction values. No auto-push, pin changes or extra delay. All other F words fault.

For a width w of 1 through 32 place the initial value and polynomial without the leading term in the top w bits. Leave low padding zero. Feed bits in wire order. Reflection and final XOR are conventions handled by the caller. One instruction advances one bit at any supported width. A finite datapath cannot offer unbounded width or unbounded input length in one cycle. See [measured evidence](links.md).

**FOLD semantics.** Use only pre-instruction values. Sources in order 0–3 are NEXT (outgoing TX bit), LAST (newest RX bit), ZERO and ONE. LAST is a combinational selection of RX bit 0 in MSB-first mode or bit 7 in LSB-first mode, including after MOV or LDI. For destination r, take the outgoing bit and shift with zero fill as for OUT. If the outgoing bit differs from the source, XOR the shifted byte with the literal mask. Write only r. No pin change, implicit input consumption, flags or extra delay. Source and destination may alias. Example: FOLD Y LAST 1 in LSB-first mode accumulates parity in an initially zero Y. See [transaction results](transactions.md).

**BIT semantics.** Let b be the next bit of TX and q the selected pin's output latch before retirement. Function 0 INV writes the complement of b without consuming it. Function 1 XNORPOP writes q XNOR b and shifts TX once using OUT rules. Function 2 TOGGLE writes the complement of q without shifting. Codes 3–7 fault. These operate on the logical latch even when the external line is released. They never sample the physical pad. No new architectural register is required. See the [stress report](stress.md) for evidence and limits.

Register codes 0–3 are X, Y, TX, RX. LOOP accepts X and Y only. A count initialized to zero gives 256 iterations in a bottom-tested loop. Side codes 0, 1, 2 mean keep, drive P3 low, drive P3 high. Spell them `-`, `0`, `1`. Code 3 is illegal. Reject a simultaneous side action if primary is P3 or physically aliases P3. Side actions respect the same ownership and drive rules as SET.

BR conditions in code order 0 through 15 are AL, XZ, YZ, TXBIT, P0L, P0H, P1L, P1H, P2L, P2H, P3L, P3H, TXEMPTY, RXFULL, RXEQX, RXEQY. TXBIT peeks the next transmitted bit. Pin conditions read the synchronized level. TXEMPTY and RXFULL test FIFO occupancy before the edge. RXEQX/Y compare full bytes. Check comparator and next-PC timing during synthesis. All 16 conditions are mandatory.

**Shift order.** MSB-first OUT extracts bit 7 and shifts left with zero fill. IN shifts left and inserts the sample at bit 0. LSB-first OUT extracts bit 0 and shifts right with zero fill. IN shifts right and inserts at bit 7. After eight samples RX is the original byte. Short fields may need an initial LDI RX 0. There is no implicit FIFO operation or threshold.

**Pin rules.** Load aliases, pin ownership, bit order, idle values, drive permissions and open-drain mask while stopped. Reject multiple writers, unsupported directions and unreadable aliases before RUN. On open drain, data is always zero and OE = running AND drive_permission AND NOT latch. A logical one releases the bus. Pin changes occur at retirement. IN with side samples the already synchronized value before any response to the new edge. For an externally clocked target, budget synchronization, scheduling and turnaround separately.

**Execution rules.** Reset clears run, tags, queues, registers, delay, errors and program-valid state. SRAM contents are unspecified. RUN starts at a validated entry with configured idle outputs. Each opportunity first honors reset/abort, then any pending delay, then fetch validity and instruction execution. Failed waits and queue operations have no instruction side effects. External FIFO activity remains independent. Successful operations advance PC unless redirected or halted. A branch and a LOOP each cost one slot on either path. Trap an invalid address before executing it, including fall-through past the last word. Use a carry or explicit bound check to avoid accidental wrap at 255. Any reserved or invalid encoding faults. The encoder checks source operands. The [slot model](../experiments/isa/engine.py) checks binary legality and PC bounds. It assumes a validated pin configuration.

## Original five kernels

See the [expanded test report](stress.md) for ISA 0.2. The original tests below use a second, smaller interpreter.

Run from the repository root with Python 3.10 or later.

```sh
python3 -B experiments/isa/draft.py experiments/isa/*.asm
python3 -B experiments/isa/check.py
```

| Kernel | Words | Timing at 15 million opportunities/s | Scope |
|---|---:|---|---|
| [UART TX](../experiments/isa/uart_tx.asm) | 7 | 130 slots/bit, about 115385 baud | 8N1 with extra idle between bytes |
| [UART RX](../experiments/isa/uart_rx.asm) | 10 | Start check slot 65, data 195 through 1105, stop 1235 relative to detection | Ideal aligned input, valid frames tested |
| [SPI](../experiments/isa/spi.asm) | 10 | Six slots per half-period, 1.25 MHz | Mode 0, one byte per CS |
| [I²C](../experiments/isa/i2c_probe.asm) | 23 | 24+14 minimum command slots per bit, at most 394.74 kHz | Address probe, ACK/NACK result, assumes free bus |
| [Pulse](../experiments/isa/pulse.asm) | 11 | 2 or 6 µs high, 10 µs period | Data-dependent pulse width with equal total duration |

The first four total **50 words** before linking. All five total 61. Each example starts at zero. A combined image needs relocation and independent entry PCs. This does not prove complete firmware fits in 64 words or that two engines can run four tasks concurrently. The checker executes only the required subset of encoded instructions, uses ideal synchronized inputs, and skips empty delay slots. It covers all byte values for the UART, SPI and pulse kernels and eight ACK/stretch combinations with scripted I²C inputs. It does not model electrical timing, pipeline bubbles, macro latency, arbitration or arbitrary host stalls.

## Compatibility requirements

- Version 1.1 has 16 mandatory opcode classes. Only F000–F009 became legal. Existing valid 1.0 programs retain their encodings. Reserved bit patterns trap. No implementation-specific remapping. Binary images are sequences of little-endian 16-bit words. Targets are absolute word indices 0–255. Validate an image against the installed store capacity and declared entry before running. The assembler emits a word listing. Transport headers, relocation and thread placement are outside this ISA.
- A slot is a fixed, declared interval per context. One successful instruction consumes one slot plus d idle slots, with d=0 unless encoded. No hidden stalls, including on taken branches and loop-buffer boundaries. A candidate must expose a slower fixed rate or reject a schedule it cannot execute. Never run a binary built for a different slot rate without recalculating delays.
- Four logical aliases per context, separately configured idle, permission and open-drain bits, one shift direction per context. SET and OUT affect the logical latch even when disabled. DIR does not change its value. Pin reads use the synchronized external level. P3 side actions occur on the same retirement as the shift. Validate pin capabilities and conflicts before RUN.
- Four bytes per queue in the reference profile. Use pre-edge occupancy to determine acceptance. At empty a simultaneous host write cannot satisfy a PULL until the next slot. At full a simultaneous host read cannot unblock PUSH until the next slot. Both accepted operations on an intermediate occupancy preserve FIFO order.
- RUN initializes registers and delay to zero and preserves preloaded queues. HALT, fault and host abort stop retirement, restore idle levels and release bidirectional pins. Keep queued results readable until host clear or reset. Reset wins over abort, which wins over retirement. A restart must validate configuration again. Host control and physical multiplexing are separate from instruction decoding.
- WAIT is a level test, potentially unbounded. For bounded sampling use BR and LOOP with a counter, accounting for two slots per unsuccessful poll. Use host abort as recovery for an indefinite wait. No implicit timeouts, hidden automatic shifter refill, cache instructions or protocol-specific exceptions.
- The [encoding test](../experiments/isa/test_isa.py) pins the 32,787 original pairs by digest and verifies ten extension mappings explicitly. The remaining 32,739 patterns fault. The transaction and regression suites constrain behavior. A future incompatible change requires a separate version. Do not update the digest to accommodate an implementation shortcut.

## Research behind the choices

- [RP2040 datasheet, chapter 3](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) and the official [SPI](https://github.com/raspberrypi/pico-examples/blob/master/pio/spi/spi.pio), [UART RX](https://github.com/raspberrypi/pico-examples/blob/master/pio/uart_rx/uart_rx.pio) and [I²C](https://github.com/raspberrypi/pico-examples/blob/master/pio/i2c/i2c.pio) programs illustrate side-set, loop timing, automatic FIFO transfers and host-supplied sequences. Use simultaneous shifts and clock changes, but explicit queue instructions to make blocking points obvious.
- [CORE-V hardware loops](https://docs.openhwgroup.org/projects/cv32e40p-user-manual/en/cv32e40p_v1.5.0/corev_hw_loop.html) illustrate restrictions on loop bodies, placement and control flow. A counted branch is easier to specify for loops with conditional exits. CORE-V restrictions do not apply directly to this design.
- [XMOS clocked ports](https://www.xmos.com/documentation/XM-015254-AN/pdf/AN03001_v1.0.0.pdf) distinguish timed and conditional I/O. WAIT plus a relative delay cannot promise an absolute deadline after a variable path. Use a separate timer only if this becomes a measured need.
- [PRET](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2008/EECS-2008-40.pdf) and [FlexPRET](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2013/EECS-2013-172.pdf) motivate fixed spacing and explicit timing contracts. [NXP UM10204 Table 11](https://www.nxp.com/docs/en/user-guide/UM10204.pdf) defines timing limits for actual I²C lines. Slot arithmetic alone cannot establish compliance.
