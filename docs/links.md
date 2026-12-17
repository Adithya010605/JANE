# Link simulations and architecture decision

## Selected implementation target

Use one execution path in two mutually exclusive modes. At a target 60 MHz, normal mode gives four contexts 15 million slots/s each using one synchronous 256×16 instruction SRAM. Fast mode gives one context 60 million slots/s from 32 local words loaded while stopped. The local program must fit completely. Reject oversize images before starting. Preload a separate single-port 1024×16 packet SRAM (2 KiB) before a burst or drain it afterward. Use a byte packer and sequential transfer engine between it and the existing four-byte queues. Define direction, byte count, start and completion before enabling. Flag underrun or overrun rather than silently stretching a time-critical packet. Only one direction per burst is guaranteed. External management remains independent of instruction fetch.

This combines the fixed four-way schedule with a software-managed instruction store. A single barrel schedule cannot produce one edge every three core clocks. Two 64-word engines would still need to prove single-cycle branches and give only two contexts. The original eight-word loop buffers cannot hold the tested 18-word Manchester TX or 22-word USB timing program. A 32-word local store fits both individually. A previous registered memory experiment measured 41,442 µm² for 32 words. Re-measure this specific combinational-read implementation. No routed frequency or total area is established. If the fast path misses 60 MHz, reduce advertised rates. Do not hide extra cycles inside the ISA.

## What actually ran

[Link reference](../experiments/isa/link_model.py), [packet tests](../experiments/isa/test_links.py), [service model](../experiments/isa/schedule.py) and [limit tests](../experiments/isa/test_limits.py) use the binary interpreter. Python also performs substantial endpoint work. These are digital co-simulations, not autonomous implementations of complete standards. Receiver and transmitter programs are separate runs or separate modeled chips. No attached device, post-route design or silicon was tested.

| Workload | Encoded instructions | Reference environment and gaps |
|---|---|---|
| Ethernet II | CRC-32 in passes, Manchester TX and phase-aligned RX in separate tests | ARP query and reply, padding, preamble, FCS check via zlib, boundary sizes through 1500-byte payload and every single-bit corruption of the minimum test frame. Host builds headers, reorders CRC, aligns receive phase and delimits bursts. No analog PHY, link pulses, autonomous interframe control, collision handling or independent-clock RX recovery |
| Low-speed USB | CRC-5/16 in passes, TX stuffing and NRZI, separate 40× firmware sampling of raw levels | Scripted endpoint-zero control transfers for device, configuration and HID report descriptors, address change after status, set configuration and unsupported request STALL. Host builds packets, supplies SE0 and termination, validates CRC and handles requests. No physical attach/reset, real-time response scheduling, full host enumeration, retry/toggle recovery or operating-system compliance. Raw final partial receive bytes were inspected via simulation |
| Classical CAN | CRC-15, timed dominant/recessive writes, arbitration loss, ACK sampling | Host encodes, stuffs and decodes standard/extended data and remote frames. All 2048 standard IDs with empty payload, DLC 0–8 patterns, paired contenders at all 29 extended bit positions, standard versus extended, data versus remote, no ACK and corruption. Modeled 30 slots/bit at 15 MHz. Receiver ACK is scripted after validation. No general bit-error versus arbitration discrimination, error confinement, automatic retry, resynchronization or CAN FD |
| JTAG | Generic streamed TMS/TDI and sampled TDO, plus standalone IDCODE firmware | TAP fixture visits all 16 states including pauses and resumes, reads 32-bit IDCODE and shifts through BYPASS. Host supplies edge sequence. Fixed four-bit IR fixture, no arbitrary board BSDL or electrical validation |
| I²C | Two copies of the same firmware wired open-drain | 32,896 unordered first-byte pairs covering all values by controller symmetry. Lowest byte wins, equal contenders stay together. No slave ACK in this test. Does not cover unequal clocks, later-byte conflict or recovery with other controllers |

The USB reference uses an ideal run-length detector separately from the firmware receiver. The [10× program](../experiments/isa/transactions/clock_10x.asm) lost alignment on 4 of 10 initial phases for eight FF bytes at +1.5% period offset. The [40× program](../experiments/isa/transactions/clock_recover.asm) polls around each predicted boundary and recenters on transitions. It passed 2,304 repeated-byte, phase and offset cases. No jitter or metastability injection. Switching fast programs during a USB turnaround has not been demonstrated.

## Measured constraints

- The 1,526-byte service test models two engines with fixed phase. For the same six-slot bit program, 1, 2 and 4 clocks/slot yield 10, 5 and 2.5 Mbit/s. At one clock/slot, a byte every 48 clocks kept up. A period of 49 on either side failed the long transfer. The proposed 1 MHz serial loader needs at least 480 core clocks per byte. A packet store can handle a staged burst, not sustained line rate from this loader.
- For WAIT then SET, the latency model assumes an input just after a clock edge, two synchronizer stages, phase sweep, and 10 ns total external delay. Worst modeled latency is 76.7 ns at stride one and 176.7 ns at stride four. Physical pad and synchronizer measurements remain open.
- LFSR uses a left-aligned programmable recurrence. Tests compare polynomial long division for 32 widths × eight lengths. The driver currently reloads state between chunks of up to 192 bits. Packet CRCs are computed offline, not fused into the line-rate program.
- [Feedback RTL](../experiments/feedback.sv) mapped to 163 cells and 2,923.6 µm² at 32 bits with the nominal research library. This includes state flops but excludes seed/tap storage, interfaces, routing and clock distribution. Three-step Yosys SAT checked load priority, hold and both feedback branches. No power or whole-engine timing measurement is available.

## Reproduction

Run from the repository root with the library described in [physical design](physical.md).

```sh
python3 -B -m unittest discover -s experiments/isa -v
python3 -B experiments/isa/check.py
python3 -B experiments/isa/stress.py
yosys experiments/prove_feedback.ys
bash experiments/map_feedback.sh .research/typ.lib
```

## References

Use the [USB-IF specification library](https://usb.org/documents), [Bosch CAN 2.0 specification](https://tekeye.uk/downloads/can2spec.pdf), [Microchip Ethernet frame description](https://ww1.microchip.com/downloads/en/DeviceDoc/60001155D.pdf), [LAN9217 PHY description](https://ww1.microchip.com/downloads/en/DeviceDoc/00002411A.pdf), and [NXP I²C specification](https://www.nxp.com/docs/en/user-guide/UM10204.pdf) for the next external compliance checks.
