# Inject a programmable delay on the third trigger then pulse for 3 slots.
LDI X 3
again: WAIT P1 0 0
WAIT P1 1 0
LOOP X again
DELAY 9
SET P0 1 2
SET P0 0 0
HALT
