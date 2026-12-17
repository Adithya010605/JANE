module feedback_formal(input wire clk, load, step, incoming,
                       input wire [31:0] seed, taps);
    wire [31:0] state;
    feedback dut(.*);
    reg valid = 0;
    always @(posedge clk) begin
        valid <= 1;
        if (valid) begin
            if ($past(load))
                assert(state == $past(seed));
            else if (!$past(step))
                assert(state == $past(state));
            else if ($past(state[31]) == $past(incoming))
                assert(state == {$past(state[30:0]), 1'b0});
            else
                assert((state ^ $past(taps)) == {$past(state[30:0]), 1'b0});
        end
    end
endmodule
