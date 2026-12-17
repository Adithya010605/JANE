"""Generate reproducible single-opportunity vectors for jane_execute."""

from random import Random

from engine import Engine


def pack(*fields):
    result = 0
    for value, width in fields:
        if not 0 <= value < 1 << width:
            raise ValueError((value, width))
        result = (result << width) | value
    return result


def vectors():
    rng = Random(0x1A11)
    for w in range(65536):
        for lsb in (0, 1):
            pc = 255 if lsb else rng.randrange(256)
            regs, state, taps, seed = (rng.getrandbits(32) for _ in range(4))
            pins, latch, drive = (rng.getrandbits(4) for _ in range(3))
            head = rng.getrandbits(8)
            empty, full = lsb, 1 - lsb
            # For LOOP explicitly exercise both zero wrap and final iteration.
            if w >> 12 == 8:
                regs = 0x0101 if lsb else 0
            stimulus = pack(
                (w, 16),
                (pc, 8),
                (regs, 32),
                (state, 32),
                (taps, 32),
                (seed, 32),
                (pins, 4),
                (latch, 4),
                (drive, 4),
                (lsb, 1),
                (empty, 1),
                (full, 1),
                (head, 8),
            )
            # Initialize idle to latch to check the raw datapath before pad overrides.
            m = Engine(
                [0] * pc + [w],
                [] if empty else [head],
                lsb,
                latch,
                drive,
                taps=taps,
                seed=seed,
            )
            m.pc = pc
            m.state = state
            m.reg = list(regs.to_bytes(4, "little"))
            if full:
                m.rx.extend(range(4))
            m.step(pins)
            stalled = w >> 12 in (3, 9, 10) and m.stop is None and m.pc == pc
            expected = pack(
                (m.pc, 9),
                (int.from_bytes(m.reg, "little"), 32),
                (m.state, 32),
                (m.out, 4),
                (m.enable, 4),
                (m.delay, 12),
                (m.stop == "fault", 1),
                (m.stop == "halt", 1),
                (stalled, 1),
                (not empty and not m.tx, 1),
                (not full and bool(m.rx), 1),
                (regs >> 24, 8),
            )
            yield stimulus, expected


if __name__ == "__main__":
    for inputs, outputs in vectors():
        print(f"{inputs:044x} {outputs:027x}")
