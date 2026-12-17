"""Executable resource and service model. The CPU consumes fixed slot opportunities."""

from engine import Engine
from link_model import binary

# 8 bits per loop. Three slot half-cells including loop and FIFO operations.
TX = binary(
    "next: PULL\n"
    + "BIT P0 INV 2\nOUT P0 - 2\n" * 7
    + "BIT P0 INV 2\nOUT P0 - 0\nBR AL next"
)
RX = binary("next: IN P0 - 5\n" + "IN P0 - 5\n" * 6 + "IN P0 - 3\nPUSH\nBR AL next")


def link(frame, stride=1, depth=32, source_period=48, sink_period=48, latency=0):
    """Two chips. RX phase set by harness, each clock 1/60 MHz."""
    if max(len(TX), len(RX)) > depth:
        raise ValueError("working set exceeds store")
    tx = Engine(TX, frame[:4], lsb=True)
    rx = Engine(RX, lsb=True)
    cursor = 4
    result = []
    history = [0] * (latency + 1)
    spacing = 6 * stride
    phase = 5 * stride + latency
    for t in range(len(frame) * 48 * stride + phase):
        if t % stride == 0 and t < len(frame) * 48 * stride:
            tx.step()
        history.append(tx.out & 1)
        level = history.pop(0)
        if t >= phase and (t - phase) % stride == 0:
            rx.step(level)
        if t % source_period == 0 and cursor < len(frame) and len(tx.tx) < 4:
            tx.tx.append(frame[cursor])
            cursor += 1
        if t % sink_period == 0 and rx.rx:
            result.append(rx.rx.popleft())
    result.extend(rx.rx)
    return bytes(result), len(tx.events), 60 / spacing


def gpio_response(stride, phase, pad_ns, stages=2):
    # Asynchronous transition just after clock zero. Two capture edges,
    # then WAIT samples the synchronized level at the next eligible edge.
    m = Engine(binary("WAIT P0 1 0\nSET P1 1 0\nHALT"))
    for clk in range(1, 64):
        if clk % stride == phase:
            m.step(int(clk > stages))
            if m.events:
                return clk * (1000 / 60) + pad_ns
    raise TimeoutError
