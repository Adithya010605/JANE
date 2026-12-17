# ISA 0.2 stress report

**Decision.** Retain 16-bit words and the original 13 instruction classes. Evaluate one additional class, BIT, in RTL. Leave E and F reserved. Keep all tested programs runnable without a protocol decoder. BIT saves four words in the Manchester test and supports a transition on zero without branching on the previous pin state. The extra output-latch selection path needs synthesis and STA before freezing the ISA.

## Reproduce

From the repository root, using standard Python 3.10+ with assertions enabled:

```sh
python3 -B experiments/isa/check.py
python3 -B experiments/isa/test_isa.py -v
python3 -B experiments/isa/stress.py
python3 -B experiments/isa/draft.py experiments/isa/kernels/*.asm
```

The [original smoke tests](../experiments/isa/check.py) use a separate limited interpreter. The [slot model](../experiments/isa/engine.py) executes encoded words on one context, one opportunity at a time. The [boundary suite](../experiments/isa/test_isa.py) and [protocol suite](../experiments/isa/stress.py) compare it to expected outputs. Tests use fixed seeds. No RTL, analog behavior, multi-context scheduler, SRAM hazards or timing closure is implied.

## Results

Each program is independently assembled at address zero. Programs can share a larger store only after relocation. Timings below assume 15 million opportunities/s with no branch penalty.

| Workload | Words | What passed |
|---|---:|---|
| UART TX / RX | 7 / 10 | All byte values. RX also 2,304 byte × phase × frequency combinations (±2% and nominal), false start and stuck low |
| SPI controller | 10 | 2,048 combinations of four modes, both orders and 256 TX bytes with seeded RX data. Checked clock transitions and data |
| SPI target | 10 | Mode 0 complete single-byte frames, all 256 values. A two-slot half-period fails the setup test, three through eight pass under ideal alignment |
| I²C address probe | 23 | ACK/NACK × four SCL stretch lengths |
| I²C target address phase | 17 | All 256 address/RW bytes, only 0xA0 acknowledged. Assumes idle before START |
| JTAG scan | 11 | Eight shifts from Shift-DR and final TMS assertion for each byte. No TAP initialization |
| SWD turnaround | 15 | One request byte, released OE and all eight three-bit ACK patterns, including invalid ones. No data phase |
| PS/2 capture | 16 | 256 LSB-first data bytes with raw parity and stop bits captured. Accelerated external clock, no on-chip parity validation |
| 1-Wire write | 13 | All bytes, 6 or 60 µs low in 70 µs slots. No presence or read test |
| WS2812B-V5/W | 17 | 256 three-byte test frames, edge spacing across byte boundaries and reset low. Nominal highs 267/667 ns and lows 1000/600 ns. Zero low is exactly at the specified maximum. No margin claim |
| Manchester | 10 → 6 | Baseline and BIT versions emit identical half-bit sequences for 256 bytes after compensating one startup slot. Both use ten slots per bit |
| USB-style NRZI + stuffing | 19 | All 65,536 two-byte prefixes followed by FF, LSB first. Independent reference inserts a zero after six ones. Verified exact ten-slot spacing including cross-byte stuffing |
| Pulse-width link | 11 | Both symbols, all bytes, equal symbol periods |
| Fault injection | 8 | Delayed three-slot pulse after third trigger |

## Important limitations and decisions

- SPI target has to execute LOOP and OUT after detecting the falling edge. At a two-slot half-period, the output update can coincide with the peer's sample. Three slots gives only one ideal slot of margin. Synchronizer and pad delay reduce it further. Test this loop first on the three candidate pipelines. A faster context or fused loop may help. A cache alone cannot remove the instruction dependency.
- USB-style code produces one logical line, starts with a zero run count and assumes prefilled data. It blocks at the next empty PULL. Real packet output also needs SYNC state, framing, CRC, differential signaling, EOP and turnaround. This is an encoder benchmark only.
- PS/2 and SWD report raw fields. JTAG assumes an existing TAP state. I²C needs additional repeated-START, aborted-transaction and data-phase tests. Full FIFO or missing input can still block a context indefinitely. Any product-level claim needs independent peers and a bounded recovery policy.
- The encoding sweep checks 28,691 unique legal encodings and 36,845 fault encodings against the encoder's generated set. It checks legality, not every semantic state. The suite also covers all branch conditions, 256 counts including wrap, maximum delay, PC overflow and FIFO retries. A shared misunderstanding of the specification can survive this check. Independent RTL lockstep and assertion proofs are next.
- No need for a general ALU, automatic cache fills or specialized USB hardware has been established by these kernels. CRC and parity generation remain gaps. Compare an optional XOR step against software before spending another opcode. Measure BIT area and worst path against the unextended core.

## Reference points

The [USB bandwidth paper](https://www.usb.org/sites/default/files/bwpaper2.pdf) describes stuffing. See also [Worldsemi V5/W timing](https://www.world-semi.com/web/userfiles/productfile/WS2812B_V5WDatasheet_V6.1_EN.pdf), [Analog Devices 1-Wire timing](https://www.analog.com/en/resources/technical-articles/2022/07/16/06/39/1wire-communication-through-software.html), [Arm SWD transfer phases](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/Low_Pin-Count_Debug_Interfaces_for_Multi-device_Systems.pdf) and [NXP I²C timing](https://www.nxp.com/docs/en/user-guide/UM10204.pdf).
