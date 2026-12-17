# Capture 8 LSB-first data bits following start. Report parity and stop separately.
WAIT P1 0 0
BR P0H end
LDI X 8
bits: WAIT P1 1 0
WAIT P1 0 0
IN P0 - 0
LOOP X bits
PUSH
LDI RX 0
LDI X 2
extra: WAIT P1 1 0
WAIT P1 0 0
IN P0 - 0
LOOP X extra
PUSH
end: HALT
