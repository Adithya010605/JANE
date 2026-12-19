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
