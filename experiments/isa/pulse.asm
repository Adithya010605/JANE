# 2 us or 6 us high within a 10 us symbol. P0 idle low.
      PULL
      LDI X 8
bit:  SET P0 1 0
      BR TXBIT one
      DELAY 27
      OUT P0 - 117
      BR AL endbit
one:  OUT P0 - 87
      SET P0 0 58
endbit: LOOP X bit
      HALT
