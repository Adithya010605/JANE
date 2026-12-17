"""Digital wire experiments. Functions using Engine execute real encoded instructions."""

import struct
import zlib
from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from draft import assemble
from engine import Engine


@lru_cache(maxsize=512)
def binary(src):
    return tuple(w for w, _ in assemble(src))


def bits(n, width):
    return [int(x) for x in f"{n:0{width}b}"]


def value(seq):
    return int("".join(map(str, seq)), 2)


def pack(seq):
    return bytes(value((seq[i : i + 8] + [0] * 7)[:8]) for i in range(0, len(seq), 8))


def stream(m, data=(), period=1, limit=100000):
    """Bounded host service. At most one byte per direction each service."""
    i = 0
    rx = []
    for t in range(limit):
        if t % period == 0:
            if i < len(data) and len(m.tx) < 4:
                m.tx.append(data[i])
                i += 1
            if m.rx:
                rx.append(m.rx.popleft())
        m.step()
        if m.stop:
            if m.stop != "halt":
                raise ValueError(m.stop)
            return bytes(rx + list(m.rx))
    raise TimeoutError


def recurrence(seq, width, poly, seed=0):
    """Unrolled LFSR SHIFT on TX, packed in wire order. Return through PUSH."""
    prefix = [f"LFSR BYTE{i}\nPUSH" for i in range(4)]
    pad = 32 - width
    if not 0 <= pad < 32 or max(poly, seed) >= 1 << width:
        raise ValueError
    kw = {"taps": poly << pad, "seed": seed << pad}
    for pos in range(0, len(seq) or 1, 192):
        part = seq[pos : pos + 192]
        ops = []
        for i in range(len(part)):
            if i % 8 == 0:
                ops.append("PULL")
            ops.append("LFSR SHIFT")
        m = Engine(binary("\n".join(ops + prefix + ["HALT"])), **kw)
        kw["seed"] = int.from_bytes(stream(m, pack(part)), "big")
    return kw["seed"] >> pad


def reflected(data, width, poly):
    seq = [b for x in data for b in bits(x, 8)[::-1]]
    state = recurrence(seq, width, poly, (1 << width) - 1)
    return value(bits(state, width)[::-1]) ^ ((1 << width) - 1)


def ethernet(dst, src, kind, payload):
    if (
        len(dst) != 6
        or len(src) != 6
        or len(payload) > 1500
        or not 0x600 <= kind <= 65535
    ):
        raise ValueError
    mac = dst + src + struct.pack(">H", kind) + payload.ljust(46, b"\0")
    fcs = reflected(mac, 32, 0x04C11DB7)
    return b"\x55" * 7 + b"\xd5" + mac + struct.pack("<I", fcs)


def ethernet_rx(frame):
    if (
        not 72 <= len(frame) <= 1526
        or frame[:8] != b"\x55" * 7 + b"\xd5"
        or zlib.crc32(frame[8:-4]) != int.from_bytes(frame[-4:], "little")
    ):
        raise ValueError("frame/FCS")
    return frame[8:14], frame[14:20], int.from_bytes(frame[20:22], "big"), frame[22:-4]


def manchester(frame, period=48):
    # Three slots per half-symbol. The external burst counter stops on the last bit.
    src = (
        "next: PULL\n"
        + "BIT P0 INV 2\nOUT P0 - 2\n" * 7
        + "BIT P0 INV 2\nOUT P0 - 0\nBR AL next"
    )
    m = Engine(binary(src), frame[:4], lsb=True)
    i = 4
    for t in range(48 * len(frame) + 1):
        if t and t % period == 0 and i < len(frame) and len(m.tx) < 4:
            m.tx.append(frame[i])
            i += 1
        m.step()
    return m.events


def manchester_rx(events):
    if len(events) % 16 or any(t != 1 + 3 * i for i, (t, _, _) in enumerate(events)):
        raise ValueError("missing edge opportunity")
    levels = [v for _, _, v in events]
    if any(a == b for a, b in zip(levels[::2], levels[1::2])):
        raise ValueError("bad symbol")
    return bytes(
        value(levels[i + 1 : i + 16 : 2][::-1]) for i in range(0, len(levels), 16)
    )


def can_frame(identifier, payload, extended=False, remote=False):
    if not 0 <= identifier < 1 << (29 if extended else 11) or len(payload) > 8:
        raise ValueError
    arb = bits(identifier, 29 if extended else 11)
    if extended:
        arb = arb[:11] + [1, 1] + arb[11:] + [int(remote), 0, 0]
    else:
        arb += [int(remote), 0, 0]
    raw = [0] + arb + bits(len(payload), 4)
    if not remote:
        raw += [b for x in payload for b in bits(x, 8)]
    raw += bits(recurrence(raw, 15, 0x4599), 15)
    wire = []
    for x in raw:
        wire.append(x)
        if wire[-5:] == [x] * 5:
            wire.append(1 - x)
    return wire + [1] * 13  # CRC delimiter, ACK, delimiter, EOF, intermission


def can_rx(wire):
    if len(wire) < 47 or wire[0] or wire[-13] != 1 or wire[-11:] != [1] * 11:
        raise ValueError("form")
    raw = []
    last = None
    count = 0
    for x in wire[:-13]:
        if count == 5:
            if x == last:
                raise ValueError("stuff")
        else:
            raw.append(x)
        count = count + 1 if x == last else 1
        last = x
    if count == 5 or len(raw) < 34:
        raise ValueError("truncated")
    ext = raw[13]
    if ext and (len(raw) < 54 or not raw[12]):
        raise ValueError("SRR")
    rtr = raw[32 if ext else 12]
    p = 35 if ext else 15
    if len(raw) < p + 19:
        raise ValueError("short")
    n = value(raw[p : p + 4])
    if n > 8 or len(raw) != p + 4 + (0 if rtr else 8 * n) + 15:
        raise ValueError("length")
    rem = value(raw)
    while rem.bit_length() > 15:
        rem ^= 0xC599 << (rem.bit_length() - 16)
    if rem:
        raise ValueError("CRC")
    return (
        value(raw[1:12] + (raw[14:32] if ext else [])),
        pack(raw[p + 4 : -15]),
        rtr,
        n,
    )


def can_node(wire):
    # Generic dominant-low streamer. Losing on any recessive mismatch releases the bus.
    # Restrict ACK exemption to ACK slot by separately clocking the trailer.
    n = len(wire) - 12
    src = f"""LDI Y {n}
byte: PULL
LDI X 8
bit: BR TXBIT high
OUT P0 - 21
BR AL tail
high: OUT P0 - 20
BR P0L lost
DELAY 0
tail: LOOP Y more
DELAY 4
BR AL trailer
more: LOOP X pad
BR AL reload
reload: BR AL byte
pad: DELAY 2
BR AL bit
trailer: SET P0 1 20
IN P0 - 0
DELAY 337
PUSH
HALT
lost: LDI RX 2
PUSH
HALT"""
    # Equalize byte boundaries and the final transition into ACK.
    data = pack(wire[:n])
    m = Engine(binary(src), data[:4], od=1, idle=1)
    return m, data


def can_send(wire, other=(), ack=True):
    n = len(wire) - 12
    m, data = can_node(wire)
    i = 4
    while not m.stop and m.t < 5000:
        if i < len(data) and len(m.tx) < 4:
            m.tx.append(data[i])
            i += 1
        ix = len(m.events) - 1
        peer = other[ix] if 0 <= ix < len(other) else 1
        if ix == n and ack:
            peer = 0
        m.step(m.out & peer)
    return m


USB_SRC = (Path(__file__).parent / "kernels/usb_bits.asm").read_text()


def usb_data(pid, data):
    if len(data) > 8:
        raise ValueError("low-speed EP0")
    return bytes([pid]) + data + struct.pack("<H", reflected(data, 16, 0x8005))


def usb_token(pid, address, ep=0):
    field = address | (ep << 7)
    crc = recurrence(bits(field, 11)[::-1], 5, 5, 31)
    return bytes([pid]) + struct.pack(
        "<H", field | ((value(bits(crc, 5)[::-1]) ^ 31) << 11)
    )


def usb_wire(packet):
    # SYNC is 0x80 LSB first. Its final one counts toward stuffing.
    data = b"\x80" + packet
    m = Engine(binary(USB_SRC), data[:4], idle=1, lsb=True)
    i = 4
    for t in range(1600):
        if i < len(data) and len(m.tx) < 4:
            m.tx.append(data[i])
            i += 1
        if i == len(data) and not m.tx and m.words[m.pc] == 0x9000 and not m.delay:
            break
        m.step()
    if not m.events or any(t != 5 + 10 * j for j, (t, _, _) in enumerate(m.events)):
        raise ValueError("spacing")
    return [v for _, _, v in m.events] + [2, 2, 1]  # external SE0 driver


def recover(symbols, ppm=0, phase=0):
    # Sample at 10x with independent receiver clock. Resync at each transition.
    period = 10 * (1 + ppm / 1e6)
    samples = [
        symbols[int((t + phase) / period)] for t in range(int(len(symbols) * period))
    ]
    decoded = []
    start = 0
    for i in range(1, len(samples) + 1):
        if i == len(samples) or samples[i] != samples[start]:
            length = round((i - start) / 10)
            if not 1 <= length <= 7:
                raise ValueError("run")
            decoded.extend([samples[start]] * length)
            start = i
    if decoded[-3:] != [2, 2, 1]:
        raise ValueError("EOP")
    raw = []
    prev = 1
    ones = 0
    for level in decoded[:-3]:
        if level not in (0, 1):
            raise ValueError("line")
        b = int(prev == level)
        prev = level
        if ones == 6:
            if b:
                raise ValueError("stuff")
        else:
            raw.append(b)
        ones = ones + 1 if b else 0
    if ones == 6 or len(raw) % 8 or raw[:8] != [0] * 7 + [1]:
        raise ValueError("SYNC")
    packet = bytes(value(raw[i : i + 8][::-1]) for i in range(8, len(raw), 8))
    if not packet or packet[0] >> 4 ^ packet[0] & 15 != 15:
        raise ValueError("PID")
    pid = packet[0]
    if pid in (0xC3, 0x4B, 0xE1, 0x69, 0x2D):
        token = pid not in (0xC3, 0x4B)
        if token and len(packet) != 3 or not token and not 3 <= len(packet) <= 11:
            raise ValueError("length")
        crc, poly, residue = (31, 0x14, 6) if token else (65535, 0xA001, 0xB001)
        for x in packet[1:]:
            for j in range(8):
                crc = (crc >> 1) ^ (poly if (crc ^ x >> j) & 1 else 0)
        if crc != residue:
            raise ValueError("CRC")
    elif len(packet) != 1 or pid not in (0xD2, 0x5A, 0x1E):
        raise ValueError("handshake")
    return packet


class Peripheral:
    """Reference low-speed HID endpoint zero. The host clocks each transaction."""

    report = bytes.fromhex(
        "06 00 ff 09 01 a1 01 15 00 26 ff 00 75 08 95 01 09 01 81 02 c0"
    )
    descriptors: ClassVar[dict[int, bytes]] = {
        1: bytes.fromhex("12 01 10 01 00 00 00 08 09 12 01 00 00 01 00 00 00 01"),
        2: bytes.fromhex(
            "09 02 22 00 01 01 00 80 19 09 04 00 00 01 03 00 00 00 09 21 11 01 00 01 22 15 00 07 05 81 03 01 00 0a"
        ),
        0x22: report,
    }

    def __init__(self):
        self.address = self.config = 0
        self.trace = []

    def packet(self, p):
        received = recover(usb_wire(p))
        self.trace.append(received)
        return received

    def control(self, bm, req, val, length):
        self.packet(usb_token(0x2D, self.address))
        setup = self.packet(
            usb_data(0xC3, struct.pack("<BBHHH", bm, req, val, 0, length))
        )
        bm, req, val, _index, length = struct.unpack("<BBHHH", setup[1:-2])
        self.packet(b"\xd2")
        if req == 6 and val >> 8 in self.descriptors and bm in (128, 129):
            data = self.descriptors[val >> 8][:length]
            received = b""
            toggle = 0x4B
            for off in range(
                0, len(data) + int(len(data) < length and len(data) % 8 == 0), 8
            ):
                self.packet(usb_token(0x69, self.address))
                received += self.packet(usb_data(toggle, data[off : off + 8]))[1:-2]
                self.packet(b"\xd2")
                toggle ^= 0x88
            self.packet(usb_token(0xE1, self.address))
            self.packet(usb_data(0x4B, b""))
            self.packet(b"\xd2")
            return received
        self.packet(usb_token(0x69, self.address))
        if bm or length or not (req == 5 and val < 128 or req == 9 and val < 2):
            return self.packet(b"\x1e")
        self.packet(usb_data(0x4B, b""))
        self.packet(b"\xd2")
        if req == 5:
            self.address = val
        else:
            self.config = val


# IEEE 1149.1 states, indexed by TMS=0,1.
TAP = [
    (1, 0),
    (1, 2),
    (3, 9),
    (4, 5),
    (4, 5),
    (6, 8),
    (6, 7),
    (4, 8),
    (1, 2),
    (10, 0),
    (11, 12),
    (11, 12),
    (13, 15),
    (13, 14),
    (11, 15),
    (1, 2),
]


def scan(sequence, ident=0x12345679):
    """Run arbitrary (TMS,TDI) edges via a single fixed ISA image."""
    # Host streams two bits per cycle in the top of each byte.
    src = """again: PULL
OUT P2 0 0
OUT P0 - 2
IN P1 1 2
PUSH
BR AL again"""
    m = Engine(binary(src))
    state = 0
    ir = 1
    shift = 0
    seen = {0}
    captured = []
    for tms, tdi in sequence:
        m.tx.append((tms << 7) | (tdi << 6))
        for _ in range(20):
            old = m.out
            m.step((shift & 1) << 1)
            if not old & 8 and m.out & 8:
                if state in (4, 11):
                    width = 4 if state == 11 else (32 if ir == 1 else 1)
                    shift = (shift >> 1) | ((m.out & 1) << (width - 1))
                state = TAP[state][(m.out >> 2) & 1]
                seen.add(state)
                if state == 0:
                    ir = 1
                if state == 3:
                    shift = ident if ir == 1 else 0
                if state == 10:
                    shift = 1
                if state == 15:
                    ir = shift
            if m.rx:
                captured.append(m.rx.popleft() & 1)
                break
        else:
            raise TimeoutError
    return state, ir, seen, captured


CDR = binary((Path(__file__).parent / "transactions/clock_recover.asm").read_text())


def sample_usb(symbols, ppm, phase, fast=True):
    # External SE0 indication delimits raw data. Feed the actual sampled input into IN.
    m = Engine(
        CDR
        if fast
        else binary((Path(__file__).parent / "transactions/clock_10x.asm").read_text()),
        lsb=True,
    )
    samples = []
    period = (40 if fast else 10) * (1 + ppm / 1e6)
    for t in range(3 + int(period * (len(symbols) - 3))):
        level = 1 if t < 3 else symbols[int((t - 3 + phase) / period)]
        if not m.delay and m.words[m.pc] >> 12 == 5:
            samples.append(level)
        m.step(level)
        if m.rx:
            m.rx.popleft()
    return samples


def contend(first, second):
    """Two aligned controllers, plus a listening peer driving a valid-frame ACK."""
    nodes = [can_node(first), can_node(second)]
    cursors = [4, 4]
    heard = []
    ack = False
    winner = None
    for t in range(5100):
        live = [j for j, (m, _) in enumerate(nodes) if not m.stop]
        if not live:
            break
        if len(live) == 1 and winner is None:
            winner = live[0]
        bus = int(not any(m.oe & 1 for m, _ in nodes))
        if winner is not None and len(heard) == len((first, second)[winner]) - 12:
            if not ack:
                can_rx(heard + [1] * 12)
                ack = True
            bus = 0
        if t >= 25 and (t - 25) % 30 == 0:
            heard.append(bus)
        for j in live:
            m, data = nodes[j]
            if cursors[j] < len(data) and len(m.tx) < 4:
                m.tx.append(data[cursors[j]])
                cursors[j] += 1
            m.step(bus)
    if winner is None or not ack or not all(m.stop == "halt" for m, _ in nodes):
        raise ValueError("expected distinct arbitration fields")
    return winner, heard, [m.rx[0] for m, _ in nodes]
