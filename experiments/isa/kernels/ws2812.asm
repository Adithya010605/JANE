# 3 bytes GRB, 19 slots per bit including byte boundaries.
LDI Y 3
load: PULL
LDI X 8
bit: SET P0 1 0
BR TXBIT one
DELAY 1
OUT P0 - 9
BR AL tail
one: OUT P0 - 7
SET P0 0 4
tail: LOOP X pad
LOOP Y load
DELAY 4095
DELAY 512
HALT
pad: DELAY 1
BR AL bit
