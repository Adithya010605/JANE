`default_nettype none
// FWFT queue. Accept each operation using pre-edge occupancy, no bypass.
module jane_fifo (
    input wire clk, clear, push, pop,
    input wire [7:0] din,
    output wire [7:0] head,
    output wire empty, full
);
    reg [7:0] mem [0:3];
    reg [2:0] rd, wr;
    assign empty = rd == wr;
    assign full = (rd ^ wr) == 3'b100;
    assign head = empty ? 8'd0 : mem[rd[1:0]];
    always @(posedge clk) begin
        if (clear) begin
            rd <= 0;
            wr <= 0;
        end else begin
            if (push && !full) begin
                mem[wr[1:0]] <= din;
                wr <= wr + 3'd1;
            end
            if (pop && !empty) rd <= rd + 3'd1;
        end
    end
endmodule
`default_nettype wire
