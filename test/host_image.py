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
        if op == 1 and index < 256:
            memory[1, 3 << 10 | index] = word & 65535
    previous = reply
    reply = memory[1 if op == 2 else 3, index] if op in (2, 9) else 0
    return previous.to_bytes(4, "big")


image = [w for w, _ in assemble(Path("experiments/isa/v2a/uart_tx.asm").read_text())]
uart_demo(Jane(exchange), image)
with Path("build/uart.spi").open("w") as out:
    for n, (request, result) in enumerate(zip(frames, expected)):
        # Each first response belongs to the previous status poll.
        print(f"{request:08x} {result:08x} {n % 2}", file=out)

# Link both programs together so all branches have absolute shared-store PCs.
spi = Path("experiments/isa/v2a/spi.asm").read_text()
probe = Path("experiments/isa/v2a/i2c_probe.asm").read_text().replace("bit", "probe_bit")
for mixed in (False, True):
    frames.clear()
    expected.clear()
    memory.clear()
    device = Jane(exchange)
    if mixed:
        device.load(1, [w for w, _ in assemble(spi)])
        device.load(0, [w for w, _ in assemble(probe)])
    else:
        device.load(0, [w for w, _ in assemble(spi + "\n" + probe)])
    for reg, value in (
        (0, 0x105 if mixed else 5), (2, 0 if mixed else len(assemble(spi))), (3, 0x304), (4, 0x300), (5, 0x300),
        (23, 0x20), (25, 0x10), (27, 0x1918), (31, 0x1210), (32, 0x13),
    ):
        device.configure(reg, value)
    device.command(7, 0, 0x96)
    device.command(7, 2, 0xA4)
    with Path("build/mixed.spi" if mixed else "build/buses.spi").open("w") as out:
        for n, (request, result) in enumerate(zip(frames, expected)):
            print(f"{request:08x} {result:08x} {n % 2}", file=out)
