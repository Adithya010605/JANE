# CPHA=0, CPOL=0. Preloaded, CS=P2. One complete frame.
PULL
LDI X 8
WAIT P2 0 0
bit: OUT P0 - 0
WAIT P3 1 0
IN P1 - 0
WAIT P3 0 0
LOOP X bit
PUSH
HALT
