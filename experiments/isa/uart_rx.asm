# P0 synchronized input. Reject false starts and discard bad stops.
arm:   WAIT P0 1 0
start: WAIT P0 0 64
       BR P0H start
       LDI X 8
       DELAY 127
bit:   IN P0 - 128
       LOOP X bit
       BR P0L arm
       PUSH
       BR AL start
