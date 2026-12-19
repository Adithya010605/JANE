# Board control port

[tt_um_jane](../src/tt_um_jane.sv) exposes the Tiny Tapeout digital interface. Hold CS high and SCK low through reset and for at least eight core clocks after selection and reset release. Deselecting disables outputs and invalidates the session. Reload after reselecting. UO1 indicates that all contexts and the packet engine are stopped.

## Wire format

Use SPI mode 0, MSB first, UI0 CS_n, UI1 SCK, UI2 MOSI and UO0 MISO. MISO is a dedicated output driven low outside transfers. Do not share it with other drivers. Start with 1 MHz SCK at 60 MHz core. Allow at least eight core periods for each SCK half, CS lead, CS trail and interframe high gap. Set MOSI on falling edges, sample MISO on rising edges. These are conservative simulation targets pending physical timing checks.

Transfer exactly four bytes per assertion of CS. CS rising commits the request. Read its reply during the **next** frame. Send zero as a harmless status poll to collect a reply. An invalid bit count returns 0xC0000000 without executing that frame. A denied request returns 0x80000000. Success returns zero or the requested data. No checksum or automatic retry is provided. A disrupted load can leave an executable prefix. Restart loading at zero and verify all words before RUN.

| Opcode [31:28] | Index [27:16] | Value [15:0] or result |
|---|---|---|
| 0 | ignored | Read running [3:0], faults [7:4], busy [8], done [9], short [10], start ready [11], byte count [23:12] |
| 1 / 2 | bank [11:10], word address [9:0] | Write / read a word |
| 3 / 9 | configuration register | Write / read a register |
| 4 / 5 / 6 | 0 | Start / abort / flush queues |
| 7 / 8 | context 0–3 | Push TX / pop RX byte in low eight bits |

[Memory rules](memory.md) apply. Configure while stopped. Abort preserves queue contents. Never retry a FIFO command blindly after a lost response.

## Configuration registers

All reset to zero. Write unused bits as zero. Context zero occupies the least significant field. Logical pin number is four times the context plus the local pin number.

| Decimal index | Contents |
|---|---|
| 0 | Enabled contexts [3:0], LSB-first mask [7:4], fast mode [8] |
| 1–2 | Two byte entry PCs per word |
| 3–5 | Logical idle, initial drive enable and open-drain masks respectively |
| 6 | Burst length [11:0], owner [13:12], capture [14] |
| 7–14 / 15–22 | Seeds / taps, two words per context, low word first |
| 23–26 | One word per context, four input selectors from P0 in the low nibble to P3 in the high nibble |
| 27–33 | Two output selectors per word, low byte first, in order UIO0–7 then UO2–7 |

Input selectors 0–7 read UIO0–7, 8–12 read UI3–7, 13–15 read zero. Each output byte selects a logical source in bits 3–0 and enables routing with bit 4. Disabled routes output zero and release bidirectional drivers. Each pad has one owner. A source may fan out. Dedicated outputs ignore direction, so use only UIO for open drain. A DIR instruction may change drive enable on an assigned bidirectional output. Use the routing enable as the ownership gate.

## Reproduction

Run `make host` or `make ihp`. The [driver](../host/jane.py) accepts a callable that exchanges four bytes under one CS assertion and returns four bytes. The [test generator](../test/host_image.py) assembles [V2-A UART TX](../experiments/isa/v2a/uart_tx.asm) and records the driver's requests. The [pin test](../test/host_tb.sv) replays them, checks replies and compares all 5,200 clocks of byte 0x55 on UO2. Each bit lasts 520 clocks, equivalent to 115,385 baud at 60 MHz. Simulation uses an ideal clock and does not measure pad delays.

The [mapping command](memory.md#v1-evidence-and-limits) with top tt_um_jane instead of jane_system on V1 reported 227,911 µm² of standard cells, excluding both SRAMs, CTS and routing. Template integration, power connections, physical timing and shuttle precheck remain open.

## Concurrent controller regression

See [V2-B mixed mode](v2b.md) for the bank assignments and valid context masks when register 0 bit 8 is set.

The pin test also links spi.asm and i2c_probe.asm at distinct entries in one instruction image. Context 0 sends 0x96 on UO2 with active-low select on UO3 and mode-0 clock on UO4. A target returns 0x39 via UIO2. While select is low, context 2 issues START on UIO0 (SDA) and UIO1 (SCL), sends 0xA4, samples ACK and issues STOP. The target holds SCL low for 96 extra core clocks during the third bit. The host reads both RX queues over the management port.

A previous combinational output-enable path briefly asserted both open-drain enables in RTL simulation when launching from stale latch state. Effective enables now update in flops on launch, retirement, halt, fault, abort and reset. The test observes the first falling SDA edge directly, including launch. This test covers an address probe with ideal pull-ups, not analog rise time or a multi-controller bus.
