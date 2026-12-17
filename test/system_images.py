"""Use the exact model images for the two hardware endpoints."""
from pathlib import Path

from schedule import RX, TX

for name, image in (("tx", TX), ("rx", [2, *RX[:-1], 0x7001])):
    assert len(image) <= 32
    Path(f"build/{name}.hex").write_text(
        "".join(f"{word:04x}\n" for word in [*image, *([0xFFFF] * (32 - len(image)))])
    )
