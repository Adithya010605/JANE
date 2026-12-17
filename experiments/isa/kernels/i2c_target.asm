# Single address + direction match, open drain. Start in idle.
LDI X 8
LDI Y 0xa0
WAIT P0 0 0
BR P1L done
bit: WAIT P1 0 0
WAIT P1 1 0
IN P0 - 0
LOOP X bit
WAIT P1 0 0
BR RXEQY ack
BR AL done
ack: SET P0 0 0
WAIT P1 1 0
WAIT P1 0 0
SET P0 1 0
done: PUSH
HALT
