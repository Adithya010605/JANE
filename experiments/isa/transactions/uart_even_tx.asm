# P0 8E1, LSB first. 130 slots/bit. Y holds parity in bit zero.
next: PULL
LDI X 8
LDI Y 0
SET P0 0 128
bit: FOLD Y NEXT 1
OUT P0 - 127
LOOP X bit
MOV TX Y
OUT P0 - 129
SET P0 1 125
BR AL next
