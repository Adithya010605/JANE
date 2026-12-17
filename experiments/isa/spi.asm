# Mode 0, MSB first. P0 MOSI, P1 MISO, P2 CS_n idle high, P3 SCK idle low.
next: PULL
      LDI X 8
      SET P2 0 5
bit:  OUT P0 0 5
      IN P1 1 4
      LOOP X bit
      SET P3 0 5
      SET P2 1 0
      PUSH
      BR AL next
