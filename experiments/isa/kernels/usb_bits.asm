# LSB first. P0 initially J. Preload FIFO. Stop externally after payload.
LDI Y 6
BR AL load
pad: DELAY 0
BR AL bit
tail: LOOP X pad
load: PULL
LDI X 8
bit: BR TXBIT one
BIT P0 XNORPOP 3
LDI Y 6
BR AL tail
one: BIT P0 XNORPOP 2
LOOP Y normal
DELAY 5
BIT P0 TOGGLE 3
LDI Y 6
BR AL tail
normal: DELAY 0
BR AL tail
