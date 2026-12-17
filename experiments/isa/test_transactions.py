"""End-to-end digital peers. Both ends see the previous slot's bus."""

import unittest
from random import Random

from draft import assemble
from engine import Engine
from stress import bits, code
from transactions.spi import pair


def crc(data, reflected):
    # Independent polynomial long division, reverse each Dallas byte.
    n = 0
    for byte in data:
        n = n * 256 + (int(f"{byte:08b}"[::-1], 2) if reflected else byte)
    n <<= 8
    while n >= 256:
        n ^= (0x131 if reflected else 0x107) << (n.bit_length() - 9)
    return int(f"{n:08b}"[::-1], 2) if reflected else n


def wire(master, slave=None, stretch=0, nack=-1):
    previous = 3
    ack = False
    events = []
    rises = []
    for t in range(10000):
        bus = 3 & ~master.oe
        if slave:
            bus &= ~slave.oe
        elif not (bus & 2):
            ack = len(rises) % 9 == 8 and len(rises) // 9 != nack
        if ack:
            bus &= ~1
        if stretch and 145 <= t < 145 + stretch:
            bus &= ~2
        if bus & previous & 2 and (bus ^ previous) & 1:
            events.append("stop" if bus & 1 else "start")
        if (bus & 2) and not (previous & 2):
            rises.append(bus & 1)
        previous = bus
        master.step(bus)
        if slave:
            slave.step(bus)
        if master.stop:
            assert master.stop == "halt"
            return events, rises
    raise AssertionError((master.pc, slave and slave.pc))


class Transactions(unittest.TestCase):
    def test_i2c(self):
        for i in range(256):
            m = Engine(code["i2c_read"], [160, 49, 161], idle=3, od=3, enable=3)
            s = Engine(code["i2c_memory"], [i], idle=3, od=3, enable=1)
            events, r = wire(m, s, stretch=(i % 4) * 31)
            self.assertEqual(events, ["start", "start", "stop"])
            self.assertEqual(
                r,
                bits(160)
                + [0]
                + bits(49)
                + [0, 1]
                + bits(161)
                + [0]
                + bits(i)
                + [1, 0],
            )
            self.assertEqual(list(m.rx), [i, 0])
            self.assertEqual(s.stop, "halt")
        for stage in range(3):
            tx = [160, 49, 161]
            tx[stage] ^= 2
            m = Engine(code["i2c_read"], tx, idle=3, od=3, enable=3)
            s = Engine(code["i2c_memory"], [0], idle=3, od=3, enable=1)
            self.assertEqual(wire(m, s)[0][-1], "stop")
            self.assertEqual(list(m.rx), [0, 1])

    def test_uart(self):
        for b in range(256):
            for error in (0, 1, 2):
                tx = Engine(code["uart_even_tx"], [b], lsb=True, idle=1)
                rx = Engine(code["uart_even_rx"], lsb=True)
                for t in range(3100):
                    if t == 1500:
                        tx.tx.append(b ^ 255)
                    pin = tx.out & 1
                    if error and 4 + (8 + error) * 130 <= t < 4 + (9 + error) * 130:
                        pin ^= 1
                    rx.step(pin)
                    tx.step()
                self.assertEqual(list(rx.rx), [b, error, b ^ 255, 0])
                self.assertEqual(tx.events[9][2], b.bit_count() % 2)

    def test_pec(self):
        self.assertEqual(crc(b"123456789", False), 0xF4)
        for i in range(260):
            data = [0x54, 0x37, i & 255]
            m = Engine(code["smbus_write"], data, od=3, idle=3, enable=3)
            fail = i - 256 if i >= 256 else -1
            ev, r = wire(m, nack=fail)
            self.assertEqual(ev, ["start", "stop"])
            expected = []
            for j, b in enumerate(data + [crc(data, False)]):
                expected += bits(b) + [int(j == fail)]
                if j == fail:
                    break
            self.assertEqual(r, expected + [0])
            self.assertEqual(list(m.rx), [int(i >= 256)])

    def test_rom(self):
        self.assertEqual(crc(b"123456789", True), 0xA1)
        rng = Random(13)
        for n in range(33):
            rom = [0x28] + [rng.randrange(256) for _ in range(6)]
            rom.append(crc(rom, True) ^ (n % 2))
            stream = [v for b in rom for v in bits(b, True)]
            m = Engine(code["read_rom"], idle=1, enable=1, od=1, lsb=True)
            starts = []
            received = []
            while not m.stop and m.t < 100000:
                low = n != 32 and 7650 <= m.t < 9150
                if len(starts) >= 10 and m.t - starts[-1] < 600:
                    low |= not stream[len(starts) - 10]
                before = m.oe
                m.step(int(not (low or m.oe)))
                if not before and m.oe:
                    starts.append(m.t - 1)
                if m.rx:
                    received.append(m.rx.popleft())
            self.assertEqual(m.stop, "halt")
            if n == 32:
                self.assertEqual(received, [255])
                continue
            releases = [t for t, p, v in m.events if v]
            self.assertEqual(releases[0], 7200)
            self.assertEqual(
                [int(b - a < 450) for a, b in zip(starts[1:9], releases[1:9])],
                bits(0x33, True),
            )
            self.assertEqual(received, rom + [crc(rom, True)])
            self.assertEqual(received[-1] != 0, bool(n % 2))

    def test_duplex(self):
        rng = Random(55)
        for mode in range(4):
            master, target = ([w for w, _ in assemble(src, 64)] for src in pair(mode))
            for lsb in [True, False]:
                for _ in range(32):
                    a, b = ([rng.randrange(256) for _ in range(4)] for _ in range(2))
                    m = Engine(master, a, lsb, idle=4 + 8 * (mode // 2))
                    s = Engine(target, b, lsb, enable=0)
                    samples = []
                    for t in range(800):
                        bus = m.out
                        ms = s.out & 1
                        m.step(ms << 1)
                        s.step((bus & 12) | ((bus & 1) << 1))
                        if (bus ^ m.out) & 8 and (m.out >> 3 & 1) == (
                            1 ^ (mode // 2) ^ (mode % 2)
                        ):
                            self.assertFalse(bus & 4)
                            self.assertEqual(s.oe, 1)
                            samples.append((bus & 1, ms))
                        if m.stop and s.stop:
                            break
                    self.assertEqual((m.stop, s.stop), ("halt", "halt"))
                    self.assertEqual(list(m.rx), b)
                    self.assertEqual(list(s.rx), a)
                    self.assertEqual(
                        samples,
                        list(
                            zip(
                                *[
                                    [bit for v in seq for bit in bits(v, lsb)]
                                    for seq in (a, b)
                                ]
                            )
                        ),
                    )

    def test_ps2(self):
        for b in range(256):
            for status in range(3):
                frame = (
                    [0]
                    + bits(b, True)
                    + [1 ^ (b.bit_count() % 2) ^ int(status == 1), int(status != 2)]
                )
                m = Engine(code["ps2_frame"], lsb=True)
                for t in range(220):
                    m.step(frame[t // 20] + 2 * ((t // 10) % 2))
                self.assertEqual(list(m.rx), [b, status])

    def test_jtag(self):
        # Independent TAP transition table, start in Run-Test/Idle.
        states = {
            "idle": ("idle", "select"),
            "select": ("capture", "ir"),
            "ir": ("ic", "reset"),
            "reset": ("idle", "reset"),
            "capture": ("shift", "exit"),
            "shift": ("shift", "exit"),
            "exit": ("pause", "update"),
            "update": ("idle", "select"),
        }
        for ident in [1, 0x12345679, 0xABCDEF01, 0xFFFFFFFF]:
            state = "idle"
            m = Engine(code["jtag_id"], lsb=True)
            count = 0
            for _ in range(600):
                old = m.out
                m.step(((ident >> count) & 1) << 1)
                if not old & 8 and m.out & 8:
                    if state == "shift":
                        count += 1
                    state = states[state][(m.out >> 2) & 1]
            self.assertEqual((state, count, m.stop), ("idle", 32, "halt"))
            self.assertEqual(bytes(m.rx), ident.to_bytes(4, "little"))

    def test_missing_stop(self):
        # With no idle gap the following start is indistinguishable from break.
        tx = Engine(code["uart_even_tx"], [0, 255], lsb=True, idle=1)
        rx = Engine(code["uart_even_rx"], lsb=True)
        for t in range(3000):
            rx.step(0 if 1304 <= t < 1434 else tx.out & 1)
            tx.step()
        self.assertEqual(list(rx.rx), [0, 2])

    def test_swd(self):
        for ack in (1, 2, 4):
            for bad in (0, 1):
                for value in (0, 0x2BA01477, 0xFFFFFFFF, 0x01234567):
                    response = [(ack >> i) & 1 for i in range(3)]
                    if ack == 1:
                        response += [(value >> i) & 1 for i in range(32)]
                        response.append((value.bit_count() ^ bad) & 1)
                    m = Engine(code["swd_read"], lsb=True, enable=9)
                    sent = []
                    out = []
                    clocks = 0
                    for _ in range(1000):
                        if m.stop:
                            break
                        prev = m.out
                        idx = clocks - 9
                        if 0 <= idx < len(response) and not prev & 8:
                            self.assertFalse(m.oe & 1)
                        m.step(response[idx] if 0 <= idx < len(response) else 0)
                        if m.rx:
                            out.append(m.rx.popleft())
                        if not prev & 8 and m.out & 8:
                            if clocks < 8 or clocks >= 10 + len(response):
                                self.assertTrue(m.oe & 1)
                                sent.append(m.out & 1)
                            else:
                                self.assertFalse(m.oe & 1)
                            clocks += 1
                    self.assertEqual(m.stop, "halt")
                    self.assertEqual(sent, bits(0xA5, True) + [0] * 8)
                    self.assertEqual(
                        out,
                        list(value.to_bytes(4, "little")) + [bad]
                        if ack == 1
                        else [ack << 5],
                    )

    def test_fold(self):
        for lsb in (False, True):
            for dest in range(4):
                for src in range(4):
                    for mask in range(256):
                        m = Engine([0xE000 | dest << 10 | src << 8 | mask], lsb=lsb)
                        m.reg = [mask, 255 - mask, mask ^ 55, mask ^ 128]
                        old = m.reg.copy()
                        seq = bits(old[dest], lsb)
                        inc = (bits(old[2], lsb)[0], bits(old[3], lsb)[-1], 0, 1)[src]
                        expected = seq[1:] + [0]
                        if inc != seq[0]:
                            expected = [
                                x ^ y for x, y in zip(expected, bits(mask, lsb))
                            ]
                        m.step()
                        old[dest] = int(
                            "".join(map(str, expected[::-1] if lsb else expected)), 2
                        )
                        self.assertEqual(m.reg, old)


if __name__ == "__main__":
    unittest.main()
