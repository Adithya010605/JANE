# Same wire format without opcode D
PULL
LDI X 8
bit: BR TXBIT one
SET P0 1 4
OUT P0 - 1
BR AL tail
one: SET P0 0 4
OUT P0 - 2
tail: LOOP X bit
HALT
