# Controller, 7-bit 0x50 register read. FIFO = addressW, register, addressR.
# Push data, status 0 on success. On NACK push 0, status 1.
LDI Y 2
WAIT P0 1 0
WAIT P1 1 24
start: SET P0 0 13
send: PULL
LDI X 8
bit: SET P1 0 5
OUT P0 - 17
SET P1 1 0
WAIT P1 1 11
LOOP X bit
SET P1 0 5
SET P0 1 17
SET P1 1 0
WAIT P1 1 10
BR P0H bad
BR YZ read
LOOP Y send
# repeated START
SET P1 0 5
SET P0 1 17
SET P1 1 0
WAIT P1 1 13
BR AL start
read: LDI X 8
get: SET P1 0 23
SET P1 1 0
WAIT P1 1 5
IN P0 - 5
LOOP X get
# NACK
SET P1 0 23
SET P1 1 0
WAIT P1 1 12
LDI Y 0
BR AL stop
bad: LDI RX 0
LDI Y 1
stop: SET P1 0 5
SET P0 0 17
SET P1 1 0
WAIT P1 1 12
SET P0 1 24
PUSH
MOV RX Y
PUSH
HALT
