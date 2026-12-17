import unittest
from random import Random

from engine import Engine
from link_model import (
    Peripheral,
    binary,
    bits,
    can_frame,
    can_rx,
    can_send,
    ethernet,
    ethernet_rx,
    manchester,
    manchester_rx,
    recover,
    recurrence,
    sample_usb,
    scan,
    usb_data,
    usb_token,
    usb_wire,
    value,
)


class Links(unittest.TestCase):
    def test_widths(self):
        rng = Random(719)
        for width in range(1, 33):
            for length in [0, 1, 7, 8, 9, 64, 193, 711]:
                seq = [rng.getrandbits(1) for _ in range(length)]
                taps = rng.getrandbits(width) | 1
                seed = rng.getrandbits(width)
                num = (seed << length) ^ ((value(seq) if seq else 0) << width)
                while num.bit_length() > width:
                    num ^= ((1 << width) | taps) << (num.bit_length() - width - 1)
                self.assertEqual(recurrence(seq, width, taps, seed), num)
        for lsb in (False, True):
            for i in range(5):
                for b in (0, 1):
                    m = Engine([0xF000 + i, 0xF005], lsb=lsb, seed=0x80000001, taps=7)
                    m.reg[2:] = [255 * b] * 2
                    m.step()
                    self.assertEqual(m.state, 2 ^ (0 if [b, b, 0, 1, b][i] else 7))
                    m.step()
                    self.assertEqual(m.state, 0x80000001)

    def test_eth(self):
        # Broadcast ARP query and unicast response.
        a, b = bytes.fromhex("020000000001"), bytes.fromhex("020000000002")
        ip1, ip2 = bytes([10, 0, 0, 1]), bytes([10, 0, 0, 2])
        arp = bytes.fromhex("00010800060400")
        query = ethernet(b"\xff" * 6, a, 0x806, arp + b"\1" + a + ip1 + bytes(6) + ip2)
        _, sender, kind, request = ethernet_rx(manchester_rx(manchester(query)))
        self.assertEqual((kind, request[24:28]), (0x806, ip2))
        reply = ethernet(
            sender, b, kind, arp + b"\2" + b + ip2 + sender + request[14:18]
        )
        self.assertEqual(
            ethernet_rx(manchester_rx(manchester(reply)))[3][:28],
            arp + b"\2" + b + ip2 + a + ip1,
        )
        for n in (0, 1, 45, 46, 47, 1499, 1500):
            payload = Random(n).randbytes(n)
            frame = ethernet(a, b, 0x88B5, payload)
            self.assertEqual(
                ethernet_rx(manchester_rx(manchester(frame)))[3],
                payload.ljust(46, b"\0"),
            )
        for i in range(len(query) * 8):
            corrupted = bytearray(query)
            corrupted[i // 8] ^= 1 << (i % 8)
            with self.assertRaises(ValueError):
                ethernet_rx(corrupted)
        with self.assertRaises(ValueError):
            ethernet(a, b, 0x800, bytes(1501))

    def test_service(self):
        frame = ethernet(bytes(6), bytes(6), 0x800, bytes(1500))
        for period in (24, 47, 48, 49, 64, 480):
            events = manchester(frame, period)
            self.assertEqual(len(events) == 16 * len(frame), period <= 48)
        # Continuous RX generation at one byte per 48 slots. Four-byte backpressure.
        for period in (47, 48, 49, 480):
            m = Engine(binary("next: PUSH\nDELAY 45\nBR AL next"))
            for t in range(48000):
                if t % period == 0 and m.rx:
                    m.rx.popleft()
                m.step()
            self.assertEqual(m.pc == 0 and m.delay == 0 and len(m.rx) < 4, period <= 48)

    def test_can(self):
        self.assertEqual(
            recurrence([bit for x in b"123456789" for bit in bits(x, 8)], 15, 0x4599),
            0x059E,
        )
        for ident in range(2048):
            w = can_frame(ident, b"")
            self.assertEqual(can_rx(w), (ident, b"", 0, 0))
        for ext in (False, True):
            for remote in (False, True):
                for n in range(9):
                    for byte in (0, 255, 0x55):
                        data = bytes([byte]) * n
                        ident = 0x1ABCDEF if ext else 123
                        wire = can_frame(ident, data, ext, remote)
                        self.assertEqual(
                            can_rx(wire),
                            (ident, b"" if remote else data, int(remote), n),
                        )
                        m = can_send(wire)
                        self.assertEqual(list(m.rx), [0])
                        self.assertEqual(
                            m.events,
                            [(4 + 30 * i, 0, v) for i, v in enumerate(wire[:-11])],
                        )
        w = can_frame(0, b"\0" * 8)
        self.assertEqual(list(can_send(w, ack=False).rx), [1])
        for i in range(11):
            loser = can_frame(1 << i, b"")
            self.assertEqual(list(can_send(loser, w).rx), [2])
        for j in range(len(w) - 13):
            corrupt = w.copy()
            corrupt[j] ^= 1
            with self.assertRaises(ValueError):
                can_rx(corrupt)

    def test_contention(self):
        from link_model import contend

        for bit in range(29):
            a = can_frame(0, b"winner", True)
            b = can_frame(1 << bit, b"lost", True)
            win, heard, status = contend(b, a)
            self.assertEqual((win, status), (1, [2, 0]))
            self.assertEqual(heard, a[:-12] + [0] + [1] * 11)
        normal = can_frame(0x121, b"a")
        for other in (
            can_frame(0x121, b"a", remote=True),
            can_frame(0x121 << 18, b"b", True),
        ):
            self.assertEqual(contend(normal, other)[0], 0)

    def test_enum(self):
        p = Peripheral()
        self.assertEqual(p.control(128, 6, 256, 8)[7], 8)
        p.control(0, 5, 37, 0)
        self.assertEqual(p.address, 37)
        self.assertEqual(len(p.control(128, 6, 256, 18)), 18)
        hdr = p.control(128, 6, 512, 9)
        cfg = p.control(128, 6, 512, int.from_bytes(hdr[2:4], "little"))
        self.assertEqual((len(cfg), cfg[29]), (34, 0x81))
        p.control(0, 9, 1, 0)
        self.assertEqual(p.config, 1)
        self.assertEqual(p.control(129, 6, 0x2200, 21), p.report)
        self.assertEqual(p.control(128, 6, 0xFF00, 1), b"\x1e")
        for pkt in set(p.trace):
            wire = usb_wire(pkt)
            for ppm in (-15000, 0, 15000):
                for i in range(10):
                    self.assertEqual(recover(wire, ppm, i / 10), pkt)
        for pkt in (usb_token(0x69, 37), usb_data(0xC3, b"abcdefgh")):
            for i in range(len(pkt) * 8):
                bad = bytearray(pkt)
                bad[i // 8] ^= 1 << (i % 8)
                with self.assertRaises(ValueError):
                    recover(usb_wire(bad))

    def test_cdr(self):
        wire = usb_wire(usb_data(0xC3, b"\xff" * 8))
        misses = sum(
            sample_usb(wire, 15000, i / 10, False) != wire[:-3] for i in range(10)
        )
        self.assertEqual(misses, 4)
        for b in range(256):
            wire = usb_wire(usb_data(0xC3, bytes([b]) * 8))
            for ppm in (-15000, 0, 15000):
                for phase in (0, 0.5, 0.99):
                    self.assertEqual(
                        sample_usb(wire, ppm, phase), wire[:-3], (b, ppm, phase)
                    )

    def test_tap(self):
        # Reset, scan ID, pause and resume DR, load BYPASS via IR pause, then shift known pattern.
        seq = []

        def send(s):
            seq.extend((int(c), 0) for c in s)

        send("111110100")
        start = len(seq)
        send("00000001")
        send("010")
        second = len(seq)
        send("0" * 23 + "110")
        send("1100")
        seq.extend([(0, 1), (1, 1)])
        send("010")
        seq.extend([(0, 1), (1, 1)])
        send("10100")
        pos = len(seq)
        pattern = [1, 0, 1, 1, 0, 1, 0, 0]
        seq.extend((int(i == 7), v) for i, v in enumerate(pattern))
        send("10")
        state, ir, seen, rx = scan(seq)
        self.assertEqual((state, ir, seen), (1, 15, set(range(16))))
        self.assertEqual(
            rx[start : start + 8] + rx[second : second + 24], bits(0x12345679, 32)[::-1]
        )
        self.assertEqual(rx[pos : pos + 8], [0] + pattern[:-1])


if __name__ == "__main__":
    unittest.main()
