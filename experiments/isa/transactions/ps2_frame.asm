# LSB-first odd parity. Return data and status 0 OK / 1 parity / 2 stop.
WAIT P1 0 0
BR P0H bad
LDI X 8
LDI Y 1
bit: WAIT P1 1 0
WAIT P1 0 0
IN P0 - 0
FOLD Y LAST 1
LOOP X bit
PUSH
WAIT P1 1 0
WAIT P1 0 0
IN P0 - 0
FOLD Y LAST 1
WAIT P1 1 0
WAIT P1 0 0
BR P0L bad
MOV RX Y
PUSH
HALT
bad: LDI RX 2
PUSH
HALT
