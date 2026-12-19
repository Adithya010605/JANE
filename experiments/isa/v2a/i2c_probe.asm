# One address byte from FIFO, ACK in RX bit 0. MSB first.
# P0 SDA, P1 SCL, both open drain, initially released. Assume a free bus.
      PULL
      LDI RX 0
      LDI X 8
      WAIT P0 1 0
      WAIT P1 1 47
      SET P0 0 27
bit:  SET P1 0 11
      OUT P0 - 35
      SET P1 1 0
      WAIT P1 1 25
      LOOP X bit
      SET P1 0 11
      SET P0 1 35
      SET P1 1 0
      WAIT P1 1 13
      IN P0 - 11
      SET P1 0 11
      SET P0 0 35
      SET P1 1 0
      WAIT P1 1 27
      SET P0 1 47
      PUSH
      HALT
