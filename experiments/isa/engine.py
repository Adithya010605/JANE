"""Single-context ISA 1.1 reference. One step per opportunity, synchronized inputs."""

from collections import deque


def legal(w):
    op = w >> 12
    if op in (4, 5):
        return w >> 8 & 3 != 3 and not (w >> 10 & 3 == 3 and w & 0x300)
    if op == 6:
        return not w & 0x300
    if op == 8:
        return not w & 0xE00
    if op in (9, 10, 12):
        return not w & 0xFFF
    if op == 11:
        return not w & 255
    if op == 15:
        return w < 0xF00A
    if op == 13:
        return w >> 7 & 7 < 3
    return op in (0, 1, 2, 3, 7, 14)


class Engine:
    def __init__(
        self, words, tx=(), lsb=False, idle=0, enable=15, od=0, *, taps=0, seed=0
    ):
        if len(tx) > 4 or len(words) > 256:
            raise ValueError("capacity")
        self.words, self.lsb = words, lsb
        self.idle = self.out = idle
        self.enable, self.od = enable, od
        self.tx, self.rx = deque(tx), deque()
        self.taps = taps & 0xFFFFFFFF
        self.state = self.seed = seed & 0xFFFFFFFF
        self.reg = [0] * 4
        self.pc = self.t = self.delay = 0
        self.stop = None
        self.events = []

    @property
    def oe(self):
        return 0 if self.stop else self.enable & ~(self.od & self.out)

    @property
    def data(self):
        return self.out & ~self.od

    def write(self, pin, bit):
        self.out = (self.out & ~(1 << pin)) | (bit << pin)
        self.events.append((self.t, pin, bit))

    def step(self, pins=0):
        if self.stop:
            return
        if self.delay:
            self.delay -= 1
        elif self.pc >= len(self.words) or not legal(self.words[self.pc]):
            self.stop = "fault"
        else:
            self.execute(self.words[self.pc], pins)
        if self.stop:
            self.out = self.idle
        self.t += 1

    def execute(self, w, pins):
        op, pin, side = w >> 12, w >> 10 & 3, w >> 8 & 3
        cond, imm = w >> 8 & 15, w & 255
        v = w >> 9 & 1
        r = self.reg
        b = r[2] & 1 if self.lsb else r[2] >> 7
        nxt = self.pc + 1
        pop = False
        if op == 0:
            self.delay = w & 4095
        elif op in (1, 2, 3):
            if op == 1:
                self.write(pin, v)
            elif op == 2:
                self.enable = self.enable & ~(1 << pin) | v << pin
            elif pins >> pin & 1 != v:
                return
            self.delay = w & 511
        elif op in (4, 5):
            if op == 4:
                self.write(pin, b)
                pop = True
            else:
                sample = pins >> pin & 1
                r[3] = (
                    (r[3] >> 1 | sample << 7)
                    if self.lsb
                    else (r[3] << 1 | sample) & 255
                )
            if side:
                self.write(3, side - 1)
            self.delay = imm
        elif op == 6:
            r[pin] = imm
        elif op == 7:
            tests = [True, r[0] == 0, r[1] == 0, b]
            for i in range(4):
                tests.extend([not (pins >> i & 1), pins >> i & 1])
            tests.extend([not self.tx, len(self.rx) == 4, r[3] == r[0], r[3] == r[1]])
            if tests[cond]:
                nxt = imm
        elif op == 8:
            r[cond] = (r[cond] - 1) & 255
            if r[cond]:
                nxt = imm
        elif op == 9:
            if not self.tx:
                return
            r[2] = self.tx.popleft()
        elif op == 10:
            if len(self.rx) == 4:
                return
            self.rx.append(r[3])
        elif op == 11:
            r[pin] = r[side]
        elif op == 12:
            self.stop = "halt"
        elif op == 13:
            fn = w >> 7 & 7
            old = self.out >> pin & 1
            self.write(pin, [b ^ 1, old ^ b ^ 1, old ^ 1][fn])
            pop = fn == 1
            self.delay = w & 127
        elif op == 14:
            prev = r[pin]
            newest = r[3] >> 7 if self.lsb else r[3] & 1
            incoming = (b, newest, 0, 1)[side]
            outgoing = prev & 1 if self.lsb else prev >> 7
            shifted = prev >> 1 if self.lsb else (prev << 1) & 255
            r[pin] = shifted ^ (imm if incoming != outgoing else 0)
        elif op == 15:
            if imm < 5:
                sample = r[3] >> 7 if self.lsb else r[3] & 1
                incoming = (b, sample, 0, 1, b)[imm]
                feedback = (self.state >> 31) ^ incoming
                self.state = (self.state << 1 & 0xFFFFFFFF) ^ (
                    self.taps if feedback else 0
                )
                pop = imm == 4
            elif imm == 5:
                self.state = self.seed
            else:
                r[3] = self.state >> (8 * (9 - imm)) & 255
        self.pc = nxt
        if pop:
            r[2] = r[2] >> 1 if self.lsb else r[2] << 1 & 255
