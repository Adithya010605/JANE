# 15 MHz slots. P0 idle high, LSB first.
start: PULL
       LDI X 8
       SET P0 0 129
bit:   OUT P0 - 128
       LOOP X bit
       SET P0 1 129
       BR AL start
