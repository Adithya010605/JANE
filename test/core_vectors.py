"""Compare scheduler timing with Machine, using a fixed-latency memory boundary."""

from pathlib import Path
from random import Random

from draft import assemble
from machine import Machine
from stress import code
from vectors import pack


def scenarios():
    yield [0x9000, 0xBE00, 0xA000, 0x7000], (0, 0, 0, 0), 0, 4000, -1
    for path in sorted(Path("experiments/isa/v2a").glob("*.asm")):
        yield [w for w, _ in assemble(path.read_text())], (0, 0, 0, 0), 0, 5400, -1
    for name, image in sorted(code.items()):
        for fast in (0, 1):
            if fast and len(image) > 32:
                continue
            yield image, (0,), fast, 1600, -1
    # Different entry PCs, branches, FIFO stalls, illegal word and a GPIO wait.
    mixed = [
        0x9000,
        0x4001,
        0x7000,
        0x3200,
        0x5000,
        0xA000,
        0x7003,
        0x6004,
        0xD100,
        0x8008,
        0xC000,
        0xFFFF,
    ]
    for abort in (-1, *range(8)):
        yield mixed, (0, 0, 3, 7), 1, 500 if abort < 0 else 14, abort
    yield [0x9000, 0xBE00, 0xA000, 0x7000], (0, 0, 0, 0), 1, 6000, -1
    yield mixed, (0, 3, 7, 11), 0, 400, -1
    for edge in range(8):
        yield [0x9000, 0x7000], (0, 0, 0, 0), 0, 12, edge
    yield [0] * 255 + [0x1200], (255,), 0, 12, -1
    yield [0x1200] * 32, (31,), 1, 4, -1
    yield [0x7005], (0,), 1, 5, -1


def bundle(values, width):
    return sum(int(x) << (i * width) for i, x in enumerate(values))


def generate():
    rng = Random(771)
    for image, entries, fast, cycles, abort in scenarios():
        configs = {
            i: {
                "lsb": bool(i % 2 or fast),
                "idle": 0,
                "enable": 15,
                "od": i,
                "seed": 0x89ABCDEF,
                "taps": 0x04C11DB7,
            }
            for i in range(len(entries))
        }
        if fast and len(entries) == 4:
            active = (entries[0], None, *entries[2:])
            m = Machine(image, active, fast_image=image, configs=configs, dual=True)
        else:
            m = Machine(image, entries, fast=fast, configs=configs, dual=True)
        cs = list(m.ctx.values())
        print(cycles, fast, len(image), len(entries), f"{bundle(entries, 8):x}")
        print(*(f"{w:04x}" for w in image))
        for t in range(cycles):
            pins = [rng.randrange(16) for _ in range(4)]
            for c in cs:
                if not c.tx and rng.randrange(7) == 0:
                    c.tx.append(rng.randrange(256))
                if c.rx and rng.randrange(20) == 0:
                    c.rx.popleft()
            stim = pack(
                (t == abort, 1),
                (bundle(pins, 4), 16),
                (bundle([not c.tx for c in cs], 1), 4),
                (bundle([len(c.rx) == 4 for c in cs], 1), 4),
                (bundle([c.tx[0] if c.tx else 0 for c in cs], 8), 32),
            )
            tx = [len(c.tx) for c in cs]
            rx = [len(c.rx) for c in cs]
            m.tick(pins, abort=t == abort)
            pop = bundle([len(c.tx) < tx[i] for i, c in enumerate(cs)], 1)
            push = bundle([len(c.rx) > rx[i] for i, c in enumerate(cs)], 1)
            byte = sum(c.rx[-1] << (8 * (i // 2)) for i, c in enumerate(cs) if push >> i & 1)
            status = pack(
                (bundle([not c.stop for c in cs], 1), 4),
                (bundle([c.stop == "fault" for c in cs], 1), 4),
                (bundle([c.data for c in cs], 4), 16),
                (bundle([c.oe for c in cs], 4), 16),
            )
            print(f"{stim:x} {pop:x}{push:x}{byte:04x} {status:x}")
    print("0 0 0 0 0")


if __name__ == "__main__":
    generate()
