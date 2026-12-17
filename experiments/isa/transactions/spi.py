"""Generate four-byte full-duplex SPI images. P3 clock, P2 active-low select."""


def pair(mode):
    idle, phase = divmod(mode, 2)
    active = idle ^ 1
    first = idle ^ phase
    # End each byte at idle. Leave a gap for the two FIFO operations.
    controller = f"""
    LDI Y 4
    SET P2 0 10
    byte: PULL
    LDI X 8
    bit: OUT P0 {first} 7
    IN P1 {first ^ 1} 6
    LOOP X bit
    SET P3 {idle} 7
    PUSH
    LOOP Y byte
    SET P2 1 4
    HALT"""
    if phase:
        transfer = f"""
        bit: WAIT P3 {active} 0
        OUT P0 - 0
        WAIT P3 {idle} 0
        IN P1 - 0"""
    else:
        transfer = f"""
        bit: OUT P0 - 0
        WAIT P3 {active} 0
        IN P1 - 0
        WAIT P3 {idle} 0"""
    target = f"""
    LDI Y 4
    WAIT P2 0 0
    DIR P0 1 0
    byte: PULL
    LDI X 8
    {transfer}
    LOOP X bit
    PUSH
    LOOP Y byte
    WAIT P2 1 0
    DIR P0 0 0
    HALT"""
    return controller, target
