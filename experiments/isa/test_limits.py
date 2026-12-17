import unittest

from draft import assemble
from engine import Engine
from stress import code


def words(src):
    return [w for w, _ in assemble(src)]


def race(a, b):
    both = [Engine(code["arbitrate"], [x], idle=3, enable=3, od=3) for x in (a, b)]
    prev = 3
    samples = []
    for _ in range(200):
        bus = 3 & ~both[0].oe & ~both[1].oe
        if bus & 2 and not prev & 2:
            samples.append(bus & 1)
        prev = bus
        for m in both:
            m.step(bus)
        live = [m for m in both if not m.stop]
        if not live:
            break
        # Skip only shared intervals where no pin or machine can change.
        skip = min(m.delay for m in live)
        for m in live:
            m.delay -= skip
            m.t += skip
    return [list(m.rx) for m in both], samples


class Limits(unittest.TestCase):
    def test_race(self):
        # Exhaust all ordered first bytes via symmetry of the same two engines.
        for a in range(256):
            for b in range(a, 256):
                result, samples = race(a, b)
                self.assertEqual(result, [[1], [2 if a != b else 1]], (a, b))
                self.assertEqual(samples, [int(v) for v in f"{a:08b}10"])

    def test_profiles(self):
        from schedule import gpio_response, link

        frame = bytes(range(256)) * 5 + bytes(range(246))
        for depth in (8, 16):
            with self.assertRaises(ValueError):
                link(frame, depth=depth)
        for stride in (1, 2, 4):
            received, count, speed = link(frame, stride, latency=2)
            self.assertEqual(received, frame)
            self.assertEqual(count, len(frame) * 16)
            self.assertEqual(speed, 10 / stride)
        for source, sink in [(49, 48), (48, 49), (480, 480)]:
            self.assertNotEqual(link(frame, 1, 32, source, sink)[0], frame)
        for stride in (1, 2, 4):
            delays = [gpio_response(stride, p, 10) for p in range(stride)]
            self.assertAlmostEqual(max(delays), (2 + 2 * stride) * 1000 / 60 + 10)
