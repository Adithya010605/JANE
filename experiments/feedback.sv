// Isolated variable-polynomial serial recurrence. State/seed/taps supplied by context.
module feedback #(parameter W=32)(
 input wire clk, load, step, incoming,
 input wire [W-1:0] seed, taps,
 output reg [W-1:0] state
);
 always @(posedge clk)
   if(load) state <= seed;
   else if(step) state <= (state << 1) ^ ({W{state[W-1]^incoming}} & taps);
endmodule
