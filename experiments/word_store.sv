// Isolated area experiment. A single synchronous port, no reset on storage.
module word_store #(parameter integer AW = 8) (
    input wire clk, we,
    input wire [AW-1:0] addr,
    input wire [15:0] din,
    output reg [15:0] dout
);
    reg [15:0] words [0:(1 << AW)-1];
    always @(posedge clk) begin
        if (we) words[addr] <= din;
        else dout <= words[addr];
    end
endmodule
