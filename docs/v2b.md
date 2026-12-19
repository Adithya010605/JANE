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
