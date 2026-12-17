"""Timing design space, not an instruction simulator or electrical compliance test.

One thread gets one opportunity per four core clocks. All intervals below
include the issuing opportunity. Run with Python 3.10+ (assertions enabled).
"""
from math import ceil
from itertools import product


def uart(rate, baud, fractional=False):
    ticks = round(rate / baud)
    # Worst error in a single 8N1 frame, including up to two ticks for
    # synchronizer + scheduling phase. This does not model noise or slew.
    worst = 0
    for mismatch, lag in product((-0.02, 0.02), (0, 2)):
        peer = rate / (baud * (1 + mismatch))
        for bit in range(10):  # start, eight data, stop
            center = round((bit + 0.5) * rate / baud) if fractional else round(ticks / 2) + bit * ticks
            sample = center + lag
            worst = max(worst, abs(sample / peer - (bit + 0.5)))

    return ticks, rate / ticks, worst


def spi(half, mode, data):
    # Unrolled OUT + side, IN + side, then restore idle for CPHA=0.
    idle, phase = divmod(mode, 2)
    sck = idle
    edges, samples = [], []
    for n in range(8):
        mosi = (data >> (7 - n)) & 1
        for step, level in enumerate((idle ^ phase, idle ^ phase ^ 1)):
            t = (2 * n + step) * half
            if step:
                samples.append(t)
            if sck != level:
                edges.append((t, level, mosi))
            sck = level
    if sck != idle:
        edges.append((16 * half, idle, mosi))
    # Independent ideal SPI receiver, selecting edges by mode.
    assert len(edges) == 16 and edges[-1][1] == idle
    assert all(b[0] - a[0] == half for a, b in zip(edges, edges[1:]))
    latch = edges[phase::2]
    assert samples == [edge[0] for edge in latch]
    assert sum(edge[2] << (7 - i) for i, edge in enumerate(latch)) == data


def i2c(rate, fast):
    # SCL-low command, SDA update, SCL release, WAIT high, then low.
    # Reserve 300 ns for fall. The high budget starts at observed high.
    hz, low_ns, high_ns = (400000, 1300, 600) if fast else (100000, 4700, 4000)
    low = ceil(rate * (low_ns + 300) / 1e9)
    high = max(ceil(rate / hz) - low, ceil(rate * high_ns / 1e9) + 1)
    for observed in (1, 2, 6, 100, 5000):
        falling = low + observed + high - 1
        assert falling * hz >= rate
        assert low * 10**9 >= (low_ns + 300) * rate
        assert (falling - low - observed) * 10**9 >= high_ns * rate
    return low, high, rate / (low + high)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable the checks")
    for mhz in (48, 50, 60):
        rate = mhz * 10**6 // 4
        print(f'{mhz} MHz, {rate / 1e6:g} Mslots/s per thread')
        for baud in (9600, 57600, 115200, 1000000):
            ticks, actual, error = uart(rate, baud)
            # Keep the known failing constant-period case as a negative control.
            assert (error >= 0.5) == (mhz == 50 and baud == 1_000_000)
            if error >= 0.5:
                _, _, fixed = uart(rate, baud, fractional=True)
                assert fixed < 0.5
                print(f'  UART {baud}: reject constant {ticks} slots ({error:.3f} bit), '
                      f'round each center instead ({fixed:.3f} bit)')
                continue
            print(f'  UART {baud:7}: {ticks:4} slots, {actual:10.2f} baud, '
                  f'{100*(actual/baud-1):+.3f}%, max sample offset {error:.3f} bit')
        half = ceil(rate / (2 * 1_250_000))
        for mode, data in product(range(4), range(256)):
            spi(half, mode, data)
        print(f'  SPI {half}+{half} slots, {rate/(2*half)/1e6:g} MHz')
        for fast in (False, True):
            low, high, actual = i2c(rate, fast)
            print(f'  I2C {low}+{high} slots, at most {actual/1000:.2f} kHz')


if __name__ == '__main__':
    main()
