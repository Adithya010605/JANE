# 10x oversampling. Enter on first low. Pack raw levels LSB first.
LDI X 8
WAIT P0 0 3
BR AL mid
normal: LOOP X direct
PUSH
LDI X 8
mid: IN P0 - 0
BR P0H high
DELAY 1
BR P0H count
BR P0H count
BR P0L normal
count: LOOP X same
PUSH
LDI X 8
BR AL mid
same: DELAY 1
BR AL mid
high: DELAY 1
BR P0L count
BR P0L count
BR P0H normal
LOOP X same
PUSH
LDI X 8
BR AL mid
direct: DELAY 0
BR AL mid
