`default_nettype none
// Synchronous single-port word store. The read output holds on writes and idle.
// Define JANE_IHP for the hard macros. Behavioral arrays are for simulation/FPGA.
module jane_sram #(parameter integer AW=8) (
    input wire clk, en, we,
    input wire [AW-1:0] addr,
    input wire [15:0] din,
    output wire [15:0] dout
);
`ifdef JANE_IHP
`define JANE_RAM_PORTS \
    .A_CLK(clk), .A_MEN(en), .A_WEN(we), .A_REN(!we), .A_ADDR(addr), \
    .A_DIN(din), .A_DLY(1'b1), .A_DOUT(dout), .A_BM(16'hffff), \
    .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0), \
    .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR({AW{1'b0}}), \
    .A_BIST_DIN(16'b0), .A_BIST_BM(16'b0)
    if (AW == 8) begin : program_store
        RM_IHPSG13_1P_256x16_c2_bm_bist ram (`JANE_RAM_PORTS);
    end else if (AW == 10) begin : packet_store
        RM_IHPSG13_1P_1024x16_c2_bm_bist ram (`JANE_RAM_PORTS);
    end
`undef JANE_RAM_PORTS
`else
    reg [15:0] mem [0:(1<<AW)-1];
    reg [15:0] q;
    assign dout = q;
    always @(posedge clk) begin
        if (en) begin
            if (we) mem[addr] <= din;
            else q <= mem[addr];
        end
    end
`endif
endmodule
`default_nettype wire
