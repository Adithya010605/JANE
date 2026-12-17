"""ISA 1.1. Assemble a single zero-based example and print its listing."""

import sys
from pathlib import Path

OPS = [
    "DELAY",
    "SET",
    "DIR",
    "WAIT",
    "OUT",
    "IN",
    "LDI",
    "BR",
    "LOOP",
    "PULL",
    "PUSH",
    "MOV",
    "HALT",
    "BIT",
    "FOLD",
    "LFSR",
]
CONDS = [
    "AL",
    "XZ",
    "YZ",
    "TXBIT",
    "P0L",
    "P0H",
    "P1L",
    "P1H",
    "P2L",
    "P2H",
    "P3L",
    "P3H",
    "TXEMPTY",
    "RXFULL",
    "RXEQX",
    "RXEQY",
]
PINS = ["P0", "P1", "P2", "P3"]
REGS = ["X", "Y", "TX", "RX"]
SOURCES = ["NEXT", "LAST", "ZERO", "ONE"]
FUNCS = ["INV", "XNORPOP", "TOGGLE"]


def num(s, width):
    value = int(s, 0)
    if not 0 <= value < 1 << width:
        raise ValueError(f"{s} does not fit {width} bits")
    return value


def encode(tokens, labels):
    op, *args = tokens
    word = OPS.index(op) << 12
    if op == "LFSR":
        (fn,) = args
        return word | (
            SOURCES + ["SHIFT", "RESET", "BYTE0", "BYTE1", "BYTE2", "BYTE3"]
        ).index(fn)
    if op == "FOLD":
        dst, src, mask = args
        return word | REGS.index(dst) << 10 | SOURCES.index(src) << 8 | num(mask, 8)
    if op == "BIT":
        pin, fn, d = args
        return word | PINS.index(pin) << 10 | FUNCS.index(fn) << 7 | num(d, 7)
    if op == "DELAY":
        (d,) = args
        return word | num(d, 12)
    if op in ("SET", "WAIT", "DIR"):
        p, level, d = args
        return word | PINS.index(p) << 10 | num(level, 1) << 9 | num(d, 9)
    if op in ("IN", "OUT"):
        p, side, d = args
        if p == "P3" and side != "-":
            raise ValueError("primary and side alias conflict")
        return word | PINS.index(p) << 10 | ["-", "0", "1"].index(side) << 8 | num(d, 8)
    if op == "LDI":
        reg, imm = args
        return word | REGS.index(reg) << 10 | num(imm, 8)
    if op in ("BR", "LOOP"):
        cond, target = args
        return (
            word | (CONDS if op == "BR" else REGS[:2]).index(cond) << 8 | labels[target]
        )
    if op == "MOV":
        dst, src = args
        return word | REGS.index(dst) << 10 | REGS.index(src) << 8
    if args:
        raise ValueError("unexpected operands")
    return word


def assemble(source, limit=256):
    labels, lines = {}, []
    for line in source.splitlines():
        line = line.partition("#")[0].strip().upper()
        if ":" in line:
            label, line = line.split(":", 1)
            if not label.isidentifier() or label in labels:
                raise ValueError(f"invalid or duplicate label {label}")
            labels[label] = len(lines)
        if line.strip():
            lines.append(line.split())
    if not 1 <= len(lines) <= min(limit, 256) or len(lines) in labels.values():
        raise ValueError("empty, oversize or dangling label")
    return [(encode(tokens, labels), " ".join(tokens)) for tokens in lines]


if __name__ == "__main__":
    for name in sys.argv[1:]:
        listing = assemble(Path(name).read_text())
        print(f"{name} ({len(listing)} words)")
        for pc, (word, source) in enumerate(listing):
            print(f"{pc:02x}  {word:04x}  {source}")
