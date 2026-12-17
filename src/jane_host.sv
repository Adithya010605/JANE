`default_nettype none
// Oversampled mode 0. CS rising commits exactly 32 bits. The following
// frame shifts out the registered reply, MSB first. SCK is never a clock.
module jane_host (
    input wire clk, rst_n, cs_n, sck, mosi,
    input wire [31:0] reply,
    output wire miso, command, malformed,
    output reg [31:0] request
);
    (* async_reg = "true" *) reg [2:0] meta, sync;
    reg prev_cs, prev_sck;
    reg [5:0] bits;
    reg [31:0] tx;
    wire finish = sync[2] && !prev_cs;
    assign command = finish && bits == 32;
    assign malformed = finish && bits != 32;
    assign miso = !sync[2] && tx[31];
    always @(posedge clk) begin
        if (!rst_n) begin
            meta <= 3'b100;
            sync <= 3'b100;
            prev_cs <= 1;
            prev_sck <= 0;
            bits <= 0;
            request <= 0;
            tx <= 0;
        end else begin
            meta <= {cs_n,sck,mosi};
            sync <= meta;
            prev_cs <= sync[2];
            prev_sck <= sync[1];
            if (sync[2]) begin
                bits <= 0;
                tx <= reply;
            end else if (sync[1] && !prev_sck) begin
                if (bits < 33) bits <= bits + 1'b1;
                request <= {request[30:0],sync[0]};
            end else if (!sync[1] && prev_sck)
                tx <= {tx[30:0],1'b0};
        end
    end
endmodule
`default_nettype wire
