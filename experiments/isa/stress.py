"""Run with python3 -B experiments/isa/stress.py. Deterministic ideal-slot tests."""

from pathlib import Path
from random import Random

from draft import assemble
from engine import Engine

root = Path(__file__).parent
# Slot counts in this suite belong to V1. Never shadow a kernel with a
# retimed variant that happens to share its filename.
code = {}
for directory in (root, root / "kernels", root / "transactions"):
    for path in sorted(directory.glob("*.asm")):
        if path.stem in code:
            raise ValueError(f"duplicate kernel: {path}")
        code[path.stem] = [v for v, _ in assemble(path.read_text(), 64)]
rng = Random(20270118)


def run(name, tx=(), peer=lambda t: 0, *, until=0, **kwargs):
    m = Engine(code[name], tx, **kwargs)
    while not m.stop and m.t < (until or 12000):
        m.step(peer(m.t))
        assert not (m.oe & m.data & m.od)
    assert m.stop == "halt" or (until and m.t == until), (name, m.t, m.pc, m.stop)
    return m


def writes(m, pin=0):
    return [(t, b) for t, p, b in m.events if pin == p]


def bits(b, lsb=False):
    return [(b >> (i if lsb else 7 - i)) & 1 for i in range(8)]


def edges(m, initial):
    result = []
    for t, b in writes(m):
        if initial != b:
            result.append(t)
        initial = b
    return result


def streams():
    for b in range(256):
        a = bits(b)
        m = run("manchester", [b])
        baseline = run("manchester_base", [b])
        assert writes(baseline) == [(t + 1, v) for t, v in writes(m)]
        assert writes(m) == [
            (2 + 5 * i, v) for i, v in enumerate(x for bit in a for x in (1 - bit, bit))
        ]
        m = run("onewire", [b], lsb=True, od=1, idle=1)
        assert edges(m, 1) == [
            2 + 1050 * i + d
            for i, v in enumerate(a[::-1])
            for d in (0, 90 if v else 900)
        ]
        frame = [b, 255 - b, rng.randrange(256)]
        m = run("ws2812", frame)
        assert edges(m, 0) == [
            3 + 19 * i + d
            for i, v in enumerate([bit for byte in frame for bit in bits(byte)])
            for d in (0, 10 if v else 4)
        ]
        assert m.t - edges(m, 0)[-1] > 4200
    for b in range(256):
        for suffix in range(256):
            stream = [b, suffix, 255]
            state, ones, expected = 1, 0, []
            for byte in stream:
                for bit in bits(byte, True):
                    state ^= 1 - bit
                    expected.append(state)
                    ones = ones + 1 if bit else 0
                    if ones == 6:
                        state ^= 1
                        expected.append(state)
                        ones = 0
            m = run("usb_bits", stream, lsb=True, idle=1, until=10 * len(expected) + 5)
            assert writes(m) == [(5 + 10 * i, s) for i, s in enumerate(expected)], (
                b,
                suffix,
                m.events,
            )


def buses():
    for b in range(256):
        data = bits(b)
        m = run(
            "i2c_target",
            peer=lambda t, data=data: (
                3
                if t < 4
                else 2
                if t < 20
                else (
                    int((t - 20) % 38 >= 24) * 2
                    | (data[(t - 20) // 38] if t < 324 else 1)
                )
            ),
            od=1,
            idle=1,
        )
        assert list(m.rx) == [b]
        assert writes(m) == ([(326, 0), (363, 1)] if b == 160 else [])
        m = run(
            "spi_target",
            [b],
            lambda t, data=data: (
                4
                if t < 6
                else (
                    8 * int((t - 6) % 12 >= 6) | 2 * (1 - data[min(7, (t - 6) // 12)])
                )
            ),
        )
        assert list(m.rx) == [255 - b] and [v for _, v in writes(m)] == data
        assert all(t < 12 + 12 * i for i, (t, _) in enumerate(writes(m)))
        m = run(
            "jtag",
            [b],
            lambda t, data=data: 2 * (1 - data[min(7, max(0, (t - 2) // 10))]),
            lsb=False,
        )
        assert writes(m, 2) == [(76, 1)] and list(m.rx) == [255 - b]
        assert writes(m, 3) == [(2 + 5 * i, i % 2) for i in range(17)]
        frame = [0] + data[::-1] + [1 - (b.bit_count() % 2), 1]
        m = run(
            "ps2",
            peer=lambda t, frame=frame: (
                3 if t < 5 else 2 * int((t - 5) % 20 >= 10) + frame[(t - 5) // 20]
            ),
            lsb=True,
        )
        assert list(m.rx) == [b, 128 + 64 * frame[-2]]
    for ack in range(8):
        m = Engine(code["swd"], [0xA5], lsb=True)
        for t in range(160):
            if m.stop:
                break
            m.step(ack >> min(2, max(0, (t - 110) // 12)) & 1)
            if t >= 99:
                assert not m.oe & 1
        assert m.stop == "halt" and list(m.rx) == [ack << 5]
        assert [v for _, v in writes(m)] == bits(0xA5, True)
    assert writes(run("fault", peer=lambda t: 2 * int(t % 20 >= 10))) == [
        (62, 1),
        (65, 0),
    ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    streams()
    buses()
    print("PASS", {k: len(v) for k, v in sorted(code.items())})
