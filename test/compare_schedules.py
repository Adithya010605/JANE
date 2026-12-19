"""Same binaries, same clock, independent of pad and host transport latency."""
from pathlib import Path

from draft import assemble
from machine import Machine


def words(program):
    return [word for word, _ in assemble(program)]


def echo(dual, period, fast=False):
    # Unbounded external producer/consumer with a fixed per-context service rate.
    m = Machine([0x9000, 0xBE00, 0xA000, 0x7000], (0,) * (1 if fast else 4),
                dual=dual, fast=fast)
    received = [0] * len(m.ctx)
    sent = received.copy()
    for edge in range(12100):
        if edge % period == 0:
            for i, c in m.ctx.items():
                if c.rx:
                    assert c.rx.popleft() == (received[i] + i * 67) % 256
                    received[i] += 1
                if len(c.tx) < 4:
                    c.tx.append((sent[i] + i * 67) % 256)
                    sent[i] += 1
        m.tick()
        if edge == 99:
            start = sum(received)
    return sum(received) - start


def response(dual):
    program = words("WAIT P0 1 0\nSET P1 1 0\nHALT")
    delays = set()
    for arrival in range(16, 20):
        m = Machine(program, (0,) * 4, dual=dual)
        for edge in range(40):
            m.tick((int(edge >= arrival),) * 4)
        assert {i for _, i, pin, value in m.events if pin == value == 1} == set(range(4))
        delays.update(edge - arrival for edge, _, _, _ in m.events)
    return sorted(delays)


for dual in (False, True):
    name = "V2-A" if dual else "V1"
    dense, limited, fast = echo(dual, 1), echo(dual, 100), echo(dual, 1, True)
    latency = response(dual)
    print(name, "echo bytes per 12000 clocks (dense, limited, fast):",
          dense, limited, fast, "WAIT-to-SET cycles:", latency)
    assert dense == (6000 if dual else 3000)
    assert limited == 480 and fast == 3000
    assert latency == ([4, 5] if dual else [6, 7, 8, 9])


def uart_links(dual):
    directory = Path("experiments/isa")
    if dual:
        directory /= "v2a"
    tx = (directory / "uart_tx.asm").read_text()
    rx = (directory / "uart_rx.asm").read_text()
    # Relocate RX branches in the combined program, including its bit loop.
    image = words(tx + "\n" + rx.replace("start", "rx_start").replace("bit", "rx_bit"))
    offset = len(words(tx))
    configs = {i: dict(lsb=True, idle=1, enable=int(i < 2)) for i in range(4)}
    m = Machine(image, (0, 0, offset, offset), dual=dual, configs=configs)
    a, b, c, d = m.ctx.values()
    for byte in range(256):
        a.tx.append(byte)
        b.tx.append(byte ^ 255)
        for _ in range(5400):
            m.tick((0, 0, a.out, b.out))
            if c.rx and d.rx:
                break
        assert list(c.rx) == [byte] and list(d.rx) == [byte ^ 255], byte
        c.rx.clear()
        d.rx.clear()
    for i in (0, 1):
        edges = [edge for edge, context, pin, _ in m.events if context == i and pin == 0]
        assert len(edges) == 2560
        assert all(t - edges[j - j % 10] == 520 * (j % 10) for j, t in enumerate(edges))
    print("V2-A" if dual else "V1", "two simultaneous UART links, 256 bytes each, 520 clocks/bit")


uart_links(False)
uart_links(True)
