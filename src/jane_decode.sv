`default_nettype none
// ISA 1.1. All reserved encodings fault, even if a branch would not be taken.
module jane_decode (
    input  wire [15:0] insn,
    output wire [3:0]  op,
    output wire [1:0]  sel,
    output wire [1:0]  side,
    output wire [7:0]  imm,
    output reg  [11:0] delay_slots,
    output reg         legal
);
    assign op   = insn[15:12];
    assign sel  = insn[11:10];
    assign side = insn[9:8];
    assign imm  = insn[7:0];

    always @* begin
        legal = 1'b1;
        delay_slots = 12'd0;
        case (op)
            4'h0: delay_slots = insn[11:0];
            4'h1, 4'h2, 4'h3: delay_slots = {3'b0, insn[8:0]};
            4'h4, 4'h5: begin
                legal = side != 3 && (sel != 3 || side == 0);
                delay_slots = {4'b0, imm};
            end
            4'h6: legal = side == 0;
            4'h7: legal = 1'b1;
            4'h8: legal = insn[11:9] == 0;
            4'h9, 4'ha, 4'hc: legal = insn[11:0] == 0;
            4'hb: legal = imm == 0;
            4'hd: begin
                legal = insn[9:7] < 3;
                delay_slots = {5'b0, insn[6:0]};
            end
            4'he: legal = 1'b1;
            4'hf: legal = insn[11:0] <= 12'd9;
            default: legal = 1'b0;
        endcase
    end
endmodule
`default_nettype wire
