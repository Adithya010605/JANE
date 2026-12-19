"""Jane mode-0 transport. exchange(bytes) performs one CS-framed transaction."""


class Jane:
    def __init__(self, exchange):
        self.exchange = exchange

    def command(self, op, index=0, value=0):
        if not (0 <= op < 16 and 0 <= index < 4096 and 0 <= value < 65536):
            raise ValueError("command field out of range")
        word = op << 28 | index << 16 | value
        self.exchange(word.to_bytes(4, "big"))
        response = self.exchange(bytes(4))
        if len(response) != 4:
            raise IOError("short SPI reply")
        result = int.from_bytes(response, "big")
        if result >> 31:
            raise IOError(f"request {word:08x} rejected with {result:08x}")
        return result

    def load(self, bank, image):
        words = list(image)
        if bank not in (0, 1, 2) or not 0 < len(words) <= (256, 32, 1024)[bank]:
            raise ValueError("invalid bank or image length")
        if any(not 0 <= w <= 65535 for w in words):
            raise ValueError("invalid word")
        for address, word in enumerate(words):
            self.command(1, bank << 10 | address, word)
        for address, word in enumerate(words):
            if self.command(2, bank << 10 | address) != word:
                raise IOError(f"bank {bank} word {address} readback failed")
            if bank == 0 and self.command(2, 3 << 10 | address) != word:
                raise IOError(f"replica word {address} readback failed")

    def configure(self, index, value):
        self.command(3, index, value)
        if self.command(9, index) != value:
            raise IOError(f"configuration {index} readback failed")


def uart_demo(device, image, byte=0x55):
    """After board reset, send one byte on uo[2] using uart_tx.asm."""
    if not 0 <= byte <= 255:
        raise ValueError("expected one byte")
    device.load(0, image)
    device.configure(0, 0x11)
    device.configure(3, 1)
    device.configure(31, 0x10)
    device.command(7, 0, byte)
    device.command(4)
