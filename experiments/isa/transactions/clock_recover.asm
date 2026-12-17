# 40x oversampling. Pack raw levels LSB first. Sample transition at +10,12,...28.
LDI X 8
WAIT P0 0 19
mid: IN P0 - 0
LDI Y 10
BR P0H high
DELAY 6
lowpoll: BR P0H edge
LOOP Y lowpoll
BR AL settled
high: DELAY 6
highpoll: BR P0L edge
LOOP Y highpoll
timeout: DELAY 0
settled: DELAY 4
BR AL count
edge: DELAY 13
count: LOOP X same
PUSH
LDI X 8
BR AL mid
same: DELAY 1
BR AL mid
