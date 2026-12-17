"""Exercise the entire encoding space and state/queue boundary behavior."""

import hashlib
import unittest
from itertools import product
from random import Random

from draft import CONDS, FUNCS, PINS, REGS, assemble
from engine import Engine, legal
from stress import bits, code, run, writes


def sources():
    for n in range(4096):
        yield f"DELAY {n}"
    for op, p, b, n in product(("SET", "DIR", "WAIT"), PINS, range(2), range(512)):
        yield f"{op} {p} {b} {n}"
    for op, p, s, n in product(("IN", "OUT"), PINS, "-01", range(256)):
        if s == "-" or p != "P3":
            yield f"{op} {p} {s} {n}"
    for reg, n in product(REGS, range(256)):
        yield f"LDI {reg} {n}"
    for a, b in product(REGS, repeat=2):
        yield f"MOV {a} {b}"
    for op, conds in (("BR", CONDS), ("LOOP", REGS[:2])):
        for c in conds:
            for n in range(256):
                yield f"{op} {c} L{n}"
    for p, f, d in product(PINS, FUNCS, range(128)):
        yield f"BIT {p} {f} {d}"
    for r, source, mask in product(REGS, ("NEXT", "LAST", "ZERO", "ONE"), range(256)):
        yield f"FOLD {r} {source} {mask}"
    yield from ("HALT", "PULL", "PUSH")


class ISA(unittest.TestCase):
    def test_space(self):
        from draft import encode

        labels = {f"L{i}": i for i in range(256)}
        encoded = [encode(s.split(), labels) for s in sources()]
        self.assertEqual(len(encoded), len(set(encoded)))
        # Freeze the entire legal mnemonic-to-word mapping, including all targets.
        mapping = "".join(
            sorted(f"{w:04x} {name}\n" for w, name in zip(encoded, sources()))
        )
        self.assertEqual(
            hashlib.sha256(mapping.encode()).hexdigest(),
            "3fce952c71deac29ac74f4e0963520ebcc90e00cfa17cd04c6f3d64ea7e511d5",
        )
        expected = set(encoded)
        for i, fn in enumerate(
            [
                "NEXT",
                "LAST",
                "ZERO",
                "ONE",
                "SHIFT",
                "RESET",
                "BYTE0",
                "BYTE1",
                "BYTE2",
                "BYTE3",
            ]
        ):
            self.assertEqual(encode(["LFSR", fn], {}), 0xF000 + i)
            expected.add(0xF000 + i)
        for w in range(65536):
            self.assertEqual(legal(w), w in expected, hex(w))
            m = Engine([w])
            m.step()
            self.assertEqual(m.stop == "fault", w not in expected)
            if w not in expected:
                self.assertEqual((m.oe, m.events), (0, []))

    def test_branch(self):
        for pins, x, y, b, empty, full in product(
            range(16), range(2), range(2), range(2), range(2), range(2)
        ):
            flags = (
                [True, x == 0, y == 0, b]
                + [
                    int(bool(pins & (1 << i))) == level
                    for i in range(4)
                    for level in range(2)
                ]
                + [empty, full, x == 1, y == 1]
            )
            for i, flag in enumerate(flags):
                m = Engine([0x7002 + (i << 8)], [] if empty else [0])
                m.reg = [x, y, b * 128, 1]
                if full:
                    m.rx.extend(range(4))
                m.step(pins)
                self.assertEqual(m.pc, 2 if flag else 1)

    def test_queue_and_wait(self):
        m = Engine([0x9000, 0xBE00, 0xA000, 0x3201, 0xC000])
        for _ in range(30):
            m.step()
        self.assertEqual(m.pc, 0)
        m.tx.append(137)
        m.step()
        m.step()
        m.rx.extend(range(4))
        for _ in range(100):
            m.step()
        self.assertEqual((m.pc, list(m.rx)), (2, [0, 1, 2, 3]))
        m.rx.popleft()
        for _ in range(10):
            m.step()
        self.assertEqual((m.pc, list(m.rx)), (3, [1, 2, 3, 137]))
        m.step(1)
        m.step()
        self.assertIsNone(m.stop)
        m.step()
        self.assertEqual(m.stop, "halt")

    def test_counters(self):
        for count in range(256):
            m = Engine([0x6000 + count, 0x8001, 0xFFF, 0xC000])
            for _ in range(1 + (count or 256)):
                m.step()
            self.assertEqual((m.pc, m.reg[0]), (2, 0))
            for _ in range(4096):
                m.step()
            self.assertEqual((m.pc, m.delay, m.stop), (3, 0, None))
        m = Engine([0] * 256)
        for _ in range(257):
            m.step()
        self.assertEqual(m.stop, "fault")

    def test_spi_modes(self):
        rng = Random(25)
        for idle, phase, lsb, b in product(range(2), range(2), range(2), range(256)):
            first = idle ^ phase
            src = f"""PULL
LDI X 8
SET P2 0 5
bit: OUT P0 {first} 5
IN P1 {1 - first} 4
LOOP X bit
SET P3 {idle} 5
SET P2 1 0
PUSH
HALT"""
            code["mode"] = [w for w, _ in assemble(src)]
            incoming = rng.randrange(256)
            samples = bits(incoming, lsb)
            m = run(
                "mode",
                [b],
                lambda t, samples=samples: samples[min(7, max(0, (t - 8) // 12))] << 1,
                idle=4 + 8 * idle,
                lsb=lsb,
            )
            self.assertEqual(list(m.rx), [incoming])
            clk = idle
            transitions = []
            for t, v in writes(m, 3):
                if v != clk:
                    transitions.append(t)
                    clk = v
            self.assertEqual(transitions, [8 + 6 * (1 - phase + i) for i in range(16)])
            self.assertEqual(
                [t for t in transitions[phase::2]], list(range(14, 110, 12))
            )
            self.assertEqual(
                writes(m), [(8 + 12 * i, v) for i, v in enumerate(bits(b, lsb))]
            )

    def test_target_limit(self):
        # Change MISO at least one slot before the peer samples it.
        for half in range(2, 9):
            m = Engine(code["spi_target"], [0x55])
            for t in range(200):
                if m.stop:
                    break
                m.step(4 if t < 6 else 8 * ((t - 6) // half % 2))
            valid = len(writes(m)) == 8 and all(
                t < 6 + (2 * i + 1) * half for i, (t, _) in enumerate(writes(m))
            )
            self.assertEqual(valid, half >= 3)

    def test_uart_phase(self):
        for b, ppm, offset in product(range(256), (-20000, 0, 20000), (0, 0.5, 1.9)):
            frame = [0] + bits(b, True) + [1]

            def peer(t, frame=frame, ppm=ppm, offset=offset):
                i = int((t - 5 + offset) * 115200 * (1 + ppm / 1e6) / 15e6)
                return 1 if t < 5 or i >= 10 else frame[i]

            m = run("uart_rx", peer=peer, lsb=True, until=1290)
            self.assertEqual(list(m.rx), [b])
        for peer in (lambda t: int(t < 5), lambda t: int(t != 5)):
            self.assertFalse(run("uart_rx", peer=peer, lsb=True, until=1500).rx)


if __name__ == "__main__":
    unittest.main()
