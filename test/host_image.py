"""Generate the actual SPI driver transcript for pin-level replay."""
from pathlib import Path

from draft import assemble
from jane import Jane, uart_demo

frames = []
expected = []
memory = {}
reply = 0


def exchange(data):
    global reply
    word = int.from_bytes(data, "big")
    op, index = word >> 28, (word >> 16) & 4095
    frames.append(word)
    expected.append(reply)
    if op in (1, 3):
        memory[op, index] = word & 65535
    previous = reply
    reply = memory[1 if op == 2 else 3, index] if op in (2, 9) else 0
    return previous.to_bytes(4, "big")


image = [w for w, _ in assemble(Path("experiments/isa/uart_tx.asm").read_text())]
uart_demo(Jane(exchange), image)
with Path("build/uart.spi").open("w") as out:
    for n, (request, result) in enumerate(zip(frames, expected)):
        # Each first response belongs to the previous status poll.
        print(f"{request:08x} {result:08x} {n % 2}", file=out)

# Link both programs together so all branches have absolute shared-store PCs.
spi = Path("experiments/isa/spi.asm").read_text()
probe = Path("experiments/isa/i2c_probe.asm").read_text().replace("bit", "probe_bit")
frames.clear()
expected.clear()
device = Jane(exchange)
device.load(0, [w for w, _ in assemble(spi + "\n" + probe)])
for reg, value in (
    (0, 3), (1, len(assemble(spi)) << 8), (3, 0x34), (4, 0x30), (5, 0x30),
    (23, 0x20), (24, 0x10), (27, 0x1514), (31, 0x1210), (32, 0x13),
):
    device.configure(reg, value)
device.command(7, 0, 0x96)
device.command(7, 1, 0xA4)
with Path("build/buses.spi").open("w") as out:
    for n, (request, result) in enumerate(zip(frames, expected)):
        print(f"{request:08x} {result:08x} {n % 2}", file=out)
