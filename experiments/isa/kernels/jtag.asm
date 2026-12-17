# Already in Shift-DR. TMS=P2 initially 0, TCK=P3.
PULL
LDI X 7
bit: OUT P0 0 4
IN P1 1 3
LOOP X bit
OUT P0 0 3
SET P2 1 0
IN P1 1 4
SET P3 0 1
PUSH
HALT
