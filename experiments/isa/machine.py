"""Core-edge model of the selected A/C hybrid. Reuse ISA execution semantics."""

from engine import Engine, legal


class Packet:
    """One burst, one context. 1024 x 16 single port, little-endian bytes."""

    def __init__(self, context, *, source=None, capture=None):
        if (source is None) == (capture is None):
            raise ValueError("choose one direction")
        self.cid = context
        self.send = source is not None
        self.size = len(source) if self.send else capture
        if not 1 <= self.size <= 2048:
            raise ValueError("packet length")
        raw = bytes(source or b"").ljust(2048, b"\0")
        self.mem = [int.from_bytes(raw[i : i + 2], "little") for i in range(0, 2048, 2)]
        self.count = 0
        self.pending = False
        self.half = None

    @property
    def done(self):
        return self.count == self.size

    def contents(self):
        return b"".join(w.to_bytes(2, "little") for w in self.mem)[: self.size]

    def tick(self, ctx, tx_space, rx_ready):
        if self.done:
            return
        index = self.count // 2
        if self.send:
            # Issue synchronous word read, then feed low and high on separate edges.
            if self.pending:
                self.half = self.mem[index]
                self.pending = False
            if self.half is None:
                self.pending = True
            elif tx_space:
                ctx.tx.append(self.half & 255)
                self.half = None if self.count % 2 else self.half >> 8
                self.count += 1
        elif rx_ready:
            byte = ctx.rx.popleft()
            if self.half is None and self.count + 1 < self.size:
                self.half = byte
            else:
                self.mem[index] = byte if self.half is None else self.half | byte << 8
                self.half = None
            self.count += 1


class Machine:
    """Construct a stopped, preloaded image. tick() starts at edge zero.

    Entries are absolute word addresses. Inputs are four already-mapped logical
    pin bundles, before synchronization. Output events use core-edge timestamps.
    """

    def __init__(self, image, entries=(0,), *, fast=False, configs=None, packet=None, dual=False,
                 fast_image=None):
        # V2-B mixed mode takes a normal image and a separate local image.
        self.mixed = fast_image is not None
        if self.mixed:
            if fast or not dual or not 1 <= len(fast_image) <= 32:
                raise ValueError("invalid mixed mode")
            if any(not 0 <= w <= 65535 for w in fast_image):
                raise ValueError("invalid fast word")
            if len(entries) < 3 or entries[1] is not None:
                raise ValueError("context one is reserved in mixed mode")
        self.dual = dual
        if not 1 <= len(image) <= (32 if fast else 256):
            raise ValueError("instruction store capacity")
        if not 1 <= len(entries) <= (1 if fast else 4):
            raise ValueError("context count")
        if any(not 0 <= w <= 65535 for w in image):
            raise ValueError("invalid word")
        self.image = tuple(image)
        self.fast = fast
        self.ctx = {}
        for i, start in enumerate(entries):
            program = tuple(fast_image) if self.mixed and i == 0 else self.image
            if not (self.mixed and start is None) and not 0 <= start < len(program):
                raise ValueError("entry")
            self.ctx[i] = Engine(program, **(configs or {}).get(i, {}))
            if start is None:
                if i == 0:
                    raise ValueError("fast context required")
                self.ctx[i].stop = "disabled"
            else:
                self.ctx[i].pc = start
        if packet and (packet.cid not in self.ctx or self.ctx[packet.cid].stop):
            raise ValueError("packet owner")
        self.packet = packet
        self.edge = 0
        self.s1 = self.s2 = (0,) * 4
        self.addr = self.read = self.ir = None
        self.events = []
        self.stalls = []
        self.aborted = False

    def fetch(self, tag):
        if tag is None:
            return None
        i, pc = tag
        image = self.ctx[i].words
        return i, pc, image[pc] if pc < len(image) else None

    def tick(self, pins=(0, 0, 0, 0), *, abort=False):
        if abort:
            self.aborted = True
            self.addr = self.read = self.ir = None
            for c in self.ctx.values():
                c.stop, c.out = "abort", c.idle
        if self.aborted:
            self.edge += 1
            return None
        if self.dual and not self.fast:
            # Each engine samples a PC one edge before retirement. Its other
            # context executes in between, so that PC cannot change.
            pending = []
            if self.mixed and not self.ctx[0].stop:
                pending.append(self.fetch((0, self.ctx[0].pc)))
            if self.edge:
                phase = (self.edge - 1) % 2
                for i in ((phase + 2,) if self.mixed else (phase, phase + 2)):
                    c = self.ctx.get(i)
                    if c and not c.stop:
                        pending.append(self.fetch((i, c.pc)))
        else:
            i = 0 if self.fast else self.edge % 4
            c = self.ctx.get(i)
            tag = (i, c.pc) if c and not c.stop else None
            if self.fast:
                retiring = self.fetch(tag)
            else:
                retiring = self.ir
                self.ir, self.read, self.addr = self.read, self.fetch(self.addr), tag
            pending = [retiring] if retiring else []
        if self.packet:
            owner = self.ctx[self.packet.cid]
            space, ready = len(owner.tx) < 4, bool(owner.rx)
        for item in pending:
            i, pc, w = item
            c = self.ctx[i]
            assert c.pc == pc and not c.stop
            before = len(c.events)
            if c.delay:
                c.delay -= 1
            elif w is None or not legal(w):
                c.stop, c.out = "fault", c.idle
            else:
                if (w == 0x9000 and not c.tx) or (w == 0xA000 and len(c.rx) == 4):
                    self.stalls.append((self.edge, i, pc))
                c.execute(w, self.s2[i])
                if c.stop:
                    c.out = c.idle
            c.t += 1
            for _, pin, value in c.events[before:]:
                self.events.append((self.edge, i, pin, value))
        if self.packet and owner.stop != "fault":
            self.packet.tick(owner, space, ready)
        self.s2, self.s1 = self.s1, tuple(pins)
        self.edge += 1
        return tuple(pending) if self.dual else retiring
