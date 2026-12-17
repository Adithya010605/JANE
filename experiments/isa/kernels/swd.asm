# LSB first request, release for one clock then capture three ACK bits.
PULL
LDI X 8
bit: OUT P0 0 5
SET P3 1 4
LOOP X bit
SET P3 0 0
DIR P0 0 4
SET P3 1 4
LDI X 3
ack: SET P3 0 5
IN P0 1 4
LOOP X ack
SET P3 0 0
PUSH
HALT
