"""Independent bitfield execution checks for the five draft kernels, ideal slots."""

from pathlib import Path

from draft import assemble

programs = {
    p.stem: [w for w, _ in assemble(p.read_text(), 64)]
    for p in Path(__file__).parent.glob("*.asm")
}


def run(name, byte, inputs=lambda t: 0, lsb=False):
    code = programs[name]
    r = [0] * 4
    t = pc = 0
    events, received = [], []
    for _ in range(3000):
        w = code[pc]
        pc += 1
        op, p, v, side = w >> 12, w >> 10 & 3, w >> 9 & 1, w >> 8 & 3
        cond, imm = w >> 8 & 15, w & 255
        delay = 0
        pins = inputs(t)
        txbit = r[2] & 1 if lsb else r[2] >> 7
        if op == 0:
            delay = w & 4095
        elif op == 1:
            events.append((t, p, v))
            delay = w & 511
        elif op == 3:
            if pins >> p & 1 == v:
                delay = w & 511
            else:
                pc -= 1
        elif op in (4, 5):
            if op == 4:
                events.append((t, p, txbit))
                r[2] = r[2] >> 1 if lsb else r[2] << 1 & 255
            else:
                bit = pins >> p & 1
                r[3] = r[3] >> 1 | bit << 7 if lsb else (r[3] << 1 | bit) & 255
            if side:
                events.append((t, 3, side - 1))
            delay = imm
        elif op == 6:
            r[p] = imm
        elif op == 7:
            if {0: True, 3: txbit, 4: not pins & 1, 5: pins & 1}[cond]:
                pc = imm
        elif op == 8:
            r[cond] = (r[cond] - 1) & 255
            if r[cond]:
                pc = imm
        elif op == 9:
            if byte is None:
                break
            r[2], byte = byte, None
        elif op == 10:
            received.append(r[3])
            if name == "uart_rx":
                break
        elif op == 12:
            break
        else:
            raise ValueError(hex(w))
        t += 1 + delay
    else:
        raise AssertionError("timeout")
    return events, received


def check():
    assert programs["uart_tx"] == [
        0x9000,
        0x6008,
        0x1081,
        0x4080,
        0x8003,
        0x1281,
        0x7000,
    ]
    for invalid in [
        "OUT P3 1 0",
        "SET P0 1 512",
        "LDI X 256",
        "BR AL nowhere",
        "loop: HALT\nloop: HALT",
        "HALT\n" * 65,
    ]:
        try:
            assemble(invalid, 64)
        except (ValueError, KeyError):
            continue
        raise AssertionError(invalid)
    for b in range(256):
        bits = [b >> i & 1 for i in reversed(range(8))]
        events, _ = run("uart_tx", b, lsb=True)
        assert events == [
            (2 + i * 130, 0, x) for i, x in enumerate([0, *bits[::-1], 1])
        ]
        frame = [0, *bits[::-1], 1]
        _, rx = run(
            "uart_rx",
            None,
            lambda t, frame=frame: 1 if t < 4 else frame[(t - 4) // 130],
            True,
        )
        assert rx == [b]
        events, rx = run(
            "spi",
            b,
            lambda t, bits=bits: (1 - bits[min(7, max(0, (t - 8) // 12))]) << 1,
        )
        assert rx == [255 - b]
        assert [(t, v) for t, p, v in events if p == 3] == [
            (8 + 6 * i, i % 2) for i in range(17)
        ]
        assert [(t, v) for t, p, v in events if p == 0] == [
            (8 + 12 * i, x) for i, x in enumerate(bits)
        ]
        events, _ = run("pulse", b)
        assert [(t, v) for t, _, v in events if not v] == [
            (2 + 150 * i + 30 + 60 * x, 0) for i, x in enumerate(bits)
        ]
        assert [
            t
            for j, (t, _, v) in enumerate(events)
            if v and (j == 0 or not events[j - 1][2])
        ] == [2 + 150 * i for i in range(8)]
    # First falling SCL command at slot 42, first release at 66.
    for ack in (0, 1):
        for stretch in (0, 1, 30, 100):

            def peer(t, stretch=stretch, ack=ack):
                scl = not (67 <= t < 67 + stretch)
                return int(scl) << 1 | (1 if t < 60 else ack)

            events, rx = run("i2c_probe", 0xA0, peer)
            assert rx == [ack]
            assert [t for t, p, v in events if p == 1 and v == 0] == [
                42 + i * 38 + (stretch if i else 0) for i in range(10)
            ]
            assert [v for _, p, v in events if p == 0] == [
                0,
                1,
                0,
                1,
                0,
                0,
                0,
                0,
                0,
                1,
                0,
                1,
            ]
    print("PASS: 256 bytes each UART TX/RX, SPI mode 0 and pulse. 8 I2C probe cases.")
    print({k: len(v) for k, v in sorted(programs.items())})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check()
