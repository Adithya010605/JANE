# 8E1. Return data, status (0 OK, 1 parity, 2 framing). Host drains pairs.
arm: WAIT P0 1 0
start: WAIT P0 0 64
BR P0H start
LDI X 8
LDI Y 0
DELAY 126
bit: IN P0 - 126
FOLD Y LAST 1
MOV TX RX
LOOP X bit
IN P0 - 126
FOLD Y LAST 1
MOV RX TX
PUSH
BR P0L frame
MOV RX Y
PUSH
BR AL start
frame: LDI RX 2
PUSH
BR AL arm
