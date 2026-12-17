# ISA 1.0 release evidence

**Freeze decision.** Keep the 0.2 programs binary compatible. Add FOLD at E. Leave F illegal. The [ISA specification](isa.md) is authoritative. The [0.2 report](stress.md) is historical. Only instruction-level behavior was evaluated. No processor implementation was selected.

## Why this operation

The old controller can pass data to a host for checking. It can also implement some checks through branches, but TX shifting normally writes a pin and using sampled RX bits in arithmetic is awkward. FOLD lets a program process a bit before OUT or after IN without changing pins or adding state. In MSB-first mode, mask 0x07 implements the [SMBus PEC polynomial](https://www.smbus.org/specs/SMBus_3_3_1_20241020.pdf). In LSB-first mode, 0x8C implements the reflected [Dallas recurrence](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf). Mask 1 in LSB-first mode implements parity in an otherwise zero byte. Seed and any final adjustment are firmware responsibilities. Wider CRCs have no single-instruction guarantee.

No dedicated ACK, stuffing, automatic FIFO, register-read, timeout or repeat instruction was needed for the tested transfers. Automatic transfer features could change externally visible timing on empty/full queues. Bounded waits can use counted polling, trading sample rate for a bound. A direct USB device, Ethernet link, CAN controller and arbitrary-width parallel bus remain outside the validated scope.

## End-to-end model results

All programs start at word zero independently. The test harness supplies pre-synchronized inputs and checks digital behavior. Programs below use 15 million slots/s where wall-clock timing applies.

| Firmware | Words | Test and limits |
|---|---:|---|
| [UART 8E1 TX](../experiments/isa/transactions/uart_even_tx.asm) / [RX](../experiments/isa/transactions/uart_even_rx.asm) | 11 / 21 | All 256 bytes × clean, parity inversion, bad stop. Each followed by another byte after idle. RX returns data/status pairs. Negative control shows that a missing stop with no idle can swallow the next start |
| [SPI generator](../experiments/isa/transactions/spi.py) | 12 / 15 | Paired controller and target transfer four bytes under one select. Four modes × two bit orders × 32 seeded pairs of payloads. Independent sampling checks both directions. Fixed length, gaps between bytes, no early deselect handling |
| [I²C controller](../experiments/isa/transactions/i2c_read.asm) / [target](../experiments/isa/transactions/i2c_memory.asm) | 45 / 55 | Single-controller combined read of register 0x31 at 0x50. START, write address, index, repeated START, read address, byte, final NACK, STOP. All 256 returned values with four distributed SCL hold durations plus NACK at each transmitted byte. One-register fixture, no arbitration |
| [SMBus write byte](../experiments/isa/transactions/smbus_write.asm) | 41 | Preload exactly address-W, command and payload. Wire monitor checks generated PEC over all three bytes for 256 payloads and NACK at each of four positions. TXEMPTY marks end of input. Never refill mid-transfer |
| [1-Wire Read ROM](../experiments/isa/transactions/read_rom.asm) | 39 | Reset, presence, 0x33, eight bytes, CRC residue. 16 good and 16 corrupted ROMs plus absent peer. Single device. Host drains FIFO during transfer. Read result length at HALT to distinguish absent response |
| [PS/2 frame](../experiments/isa/transactions/ps2_frame.asm) | 23 | All data with valid, parity-error and stop-error frames. Accelerated clock. One device-to-host frame per run |
| [JTAG IDCODE](../experiments/isa/transactions/jtag_id.asm) | 37 | Five TMS-high clocks, TAP reset, 32-bit DR scan, Update-DR, idle. Four IDs checked against a TAP state model. Assumes reset selects IDCODE |
| [SWD read](../experiments/isa/transactions/swd_read.asm) | 44 | Connected DP IDCODE read, request 0xA5, one turnaround period, OK/WAIT/FAULT, data/parity on OK, turnaround and idle clocks. No link initialization or automatic retries. Stream results to host to avoid blocking the final status byte |

The longest program leaves nine words in a 64-word store. Separately loaded tests do not prove simultaneous fit. The 8E1 TX/RX, SPI controller and I²C controller together require 89 words before relocation. A 64-word shared store cannot hold that combination as written.

## Reproduce from repository root

```sh
python3 -B -m unittest discover -s experiments/isa -v
python3 -B experiments/isa/check.py
python3 -B experiments/isa/stress.py
python3 -B experiments/isa/draft.py experiments/isa/transactions/*.asm
```

The [transaction tests](../experiments/isa/test_transactions.py) check FOLD on both directions, four destinations, four input selections and every mask. CRC expectations use polynomial long division and the 123456789 check values F4 and A1. Paired firmware shares an interpreter, so a common bug could escape. Independent wire expectations reduce that risk. Future implementations should replay these vectors and add asynchronous phase sweeps, physical timing, simultaneous host access, reset/abort and gate-level checks. The current tests do not establish silicon compliance or the cost of FOLD.
