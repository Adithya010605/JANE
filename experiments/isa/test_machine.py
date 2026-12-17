import unittest

from engine import Engine
from link_model import binary
from machine import Machine, Packet
from schedule import RX, TX
from stress import code


class Pipeline(unittest.TestCase):
    def test_isolation(self):
        # Contexts 1–3 respectively block on input, empty TX and full RX.
        image = binary("""LDI X 3
loop: BIT P0 TOGGLE 1
LOOP X loop
HALT
WAIT P0 1 0
HALT
PULL
HALT
PUSH
BR AL  again
again: PUSH
BR AL again""")
        for entries in [(0,), (0, 4, 6, 8)]:
            m = Machine(image, entries)
            for _ in range(64):
                m.tick()
            self.assertEqual(m.events, [(7, 0, 0, 1), (19, 0, 0, 0), (31, 0, 0, 1)])
            self.assertEqual(m.ctx[0].stop, "halt")
            if len(entries) > 1:
                self.assertEqual(len(m.ctx[3].rx), 4)
                self.assertEqual({i for _, i, _ in m.stalls}, {2, 3})

    def test_cadence(self):
        for name, program in code.items():
            for fast in (False, True):
                if fast and len(program) > 32:
                    continue
                m = Machine(program, fast=fast, configs={0: {"tx": [0x55, 0xAA]}})
                ref = Engine(program, [0x55, 0xAA])
                for t in range(800):
                    sample = (t * 13) & 15
                    m.tick((sample, 0, 0, 0))
                    if fast or t % 4 == 3:
                        ref.step(((t - 2) * 13) & 15 if t >= 2 else 0)
                    c = m.ctx[0]
                    for attr in (
                        "reg",
                        "pc",
                        "delay",
                        "state",
                        "stop",
                        "oe",
                        "data",
                        "tx",
                        "rx",
                        "t",
                    ):
                        self.assertEqual(
                            getattr(c, attr), getattr(ref, attr), (name, t, attr)
                        )

    def test_abort_and_fault(self):
        for edge in range(4):
            m = Machine([0x1200])
            for _ in range(edge):
                m.tick()
            m.tick(abort=True)
            for _ in range(8):
                m.tick()
            self.assertEqual((m.ctx[0].oe, m.events), (0, []))
        for fast in [True, False]:
            m = Machine([0x1200], fast=fast)
            for _ in range(8):
                m.tick()
            self.assertEqual(m.ctx[0].stop, "fault")
        for image, entries in [([0] * 33, (0,)), ([0], (0, 0)), ([0], (1,))]:
            with self.assertRaises(ValueError):
                Machine(image, entries, fast=True)

    def test_packet_loopback(self):
        for size in (1, 2, 3, 65, 1526, 2048):
            data = bytes(i * 37 & 255 for i in range(size))
            tx = Machine(
                TX,
                fast=True,
                configs={0: {"lsb": True}},
                packet=Packet(0, source=data),
            )
            rx = Machine(
                [2, *RX[:-1], 0x7001],
                fast=True,
                configs={0: {"lsb": True}},
                packet=Packet(0, capture=size),
            )
            # TX stalls for the first word. Align RX to the second half of bit zero.
            for _ in range(7):
                tx.tick()
            for _ in range(size * 48 + 3):
                line = tx.ctx[0].out & 1
                tx.tick()
                rx.tick((line, 0, 0, 0))
            self.assertTrue(tx.packet.done and rx.packet.done)
            self.assertEqual(rx.packet.contents(), data)
            self.assertEqual(tx.stalls[:2], [(0, 0, 0), (1, 0, 0)])
            self.assertFalse([e for e in tx.stalls if 2 <= e[0] < 2 + 48 * size])
            self.assertFalse(rx.stalls)
