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
