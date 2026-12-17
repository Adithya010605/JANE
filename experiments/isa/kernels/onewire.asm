# Open drain, low pulse 6 or 60 us. LSB first.
PULL
LDI X 8
bit: SET P0 0 0
BR TXBIT one
DELAY 896
OUT P0 - 0
SET P0 1 147
BR AL tail
one: DELAY 87
OUT P0 - 0
DELAY 957
tail: LOOP X bit
HALT
