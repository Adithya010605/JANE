# Start together on a free bus. One address byte. Release SDA for ACK.
PULL
LDI X 8
SET P0 0 14
bit: SET P1 0 5
BR TXBIT released
OUT P0 - 16
SET P1 1 0
WAIT P1 1 5
BR AL finish
released: OUT P0 - 16
SET P1 1 0
WAIT P1 1 5
BR P0L lost
finish: DELAY 4
LOOP X bit
SET P1 0 5
SET P0 1 17
SET P1 1 0
WAIT P1 1 6
IN P0 - 5
SET P1 0 5
SET P0 0 17
SET P1 1 0
WAIT P1 1 13
SET P0 1 24
PUSH
HALT
lost: LDI RX 2
PUSH
HALT
