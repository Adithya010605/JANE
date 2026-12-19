# 30 MHz slots. P0 idle high, LSB first.
start: PULL
       LDI X 8
       SET P0 0 259
bit:   OUT P0 - 255
       DELAY 2
       LOOP X bit
       SET P0 1 259
       BR AL start
