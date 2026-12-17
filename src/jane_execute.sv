`default_nettype none
// One execution opportunity. Register bytes from low to high are X, Y, TX, RX.
// The scheduler owns valid, delay countdown, address bounds, abort and reset.
// The pin wrapper applies ownership/open drain and idle overrides on halt/fault.
module jane_execute (
    input wire [15:0] insn,
    input wire [7:0] pc,
    input wire [31:0] regs, state, taps, seed,
    input wire [3:0] pins, latch, drive,
    input wire lsb, tx_empty, rx_full,
    input wire [7:0] tx_head,
    output reg [8:0] next_pc,
    output reg [31:0] next_regs, next_state,
    output reg [3:0] next_latch, next_drive,
    output reg [11:0] delay_slots,
    output wire fault, halt, stall, tx_pop, rx_push,
    output wire [7:0] rx_byte
);
    wire [3:0] op;
    wire [1:0] sel, side;
    wire [7:0] imm;
    wire [11:0] delay_raw;
    wire legal;
    jane_decode decode(.insn(insn), .op(op), .sel(sel), .side(side),
                       .imm(imm), .delay_slots(delay_raw), .legal(legal));

    wire [7:0] x = regs[7:0];
    wire [7:0] y = regs[15:8];
    wire [7:0] tx = regs[23:16];
    wire [7:0] rx = regs[31:24];
    wire [7:0] dst = regs[sel*8 +: 8];
    wire first = lsb ? tx[0] : tx[7];
    wire last = lsb ? rx[7] : rx[0];
    wire [7:0] shifted = lsb ? tx >> 1 : tx << 1;
    wire [3:0] sources = {2'b10, last, first};
    wire [15:0] conditions = {
        rx == y, rx == x, rx_full, tx_empty,
        pins[3], ~pins[3], pins[2], ~pins[2],
        pins[1], ~pins[1], pins[0], ~pins[0],
        first, y == 0, x == 0, 1'b1
    };
    wire [7:0] decrement = (insn[8] ? y : x) - 8'd1;
    wire fold_feedback = (lsb ? dst[0] : dst[7]) ^ sources[side];
    wire feedback = state[31] ^ sources[imm[1:0]];

    assign fault = !legal;
    assign halt = legal && op == 4'hc;
    assign stall = legal && ((op == 3 && pins[sel] != insn[9]) ||
                             (op == 9 && tx_empty) || (op == 10 && rx_full));
    assign tx_pop = legal && op == 9 && !tx_empty;
    assign rx_push = legal && op == 10 && !rx_full;
    assign rx_byte = rx;

    always @* begin
        next_regs = regs;
        next_state = state;
        next_latch = latch;
        next_drive = drive;
        delay_slots = 0;
        next_pc = {1'b0,pc};
        if (legal && !stall) begin
            // Carry is intentional: PC=255 must fault on fall-through.
            next_pc = {1'b0,pc} + 9'd1;
            delay_slots = delay_raw;
            case (op)
                4'h1: next_latch[sel] = insn[9];
                4'h2: next_drive[sel] = insn[9];
                4'h4, 4'h5: begin
                    if (op == 4) begin
                        next_latch[sel] = first;
                        next_regs[23:16] = shifted;
                    end else begin
                        next_regs[31:24] = lsb ? {pins[sel],rx[7:1]} : {rx[6:0],pins[sel]};
                    end
                    if (side != 0) next_latch[3] = side[1];
                end
                4'h6: next_regs[sel*8 +: 8] = imm;
                4'h7: if (conditions[insn[11:8]]) next_pc = {1'b0,imm};
                4'h8: begin
                    if (insn[8]) next_regs[15:8] = decrement;
                    else next_regs[7:0] = decrement;
                    if (decrement != 0) next_pc = {1'b0,imm};
                end
                4'h9: next_regs[23:16] = tx_head;
                4'hb: next_regs[sel*8 +: 8] = regs[side*8 +: 8];
                4'hd: case (insn[9:7])
                    0: next_latch[sel] = ~first;
                    1: begin
                        next_latch[sel] = latch[sel] ~^ first;
                        next_regs[23:16] = shifted;
                    end
                    default: next_latch[sel] = ~latch[sel];
                endcase
                4'he: next_regs[sel*8 +: 8] = (lsb ? dst >> 1 : dst << 1)
                                                ^ (fold_feedback ? imm : 8'b0);
                4'hf: begin
                    if (imm <= 4) begin
                        next_state = {state[30:0],1'b0} ^ (feedback ? taps : 32'b0);
                        if (imm == 4) next_regs[23:16] = shifted;
                    end else if (imm == 5) next_state = seed;
                    else next_regs[31:24] = state[(9-imm)*8 +: 8];
                end
                default: ; // DELAY, successful WAIT, PUSH and HALT
            endcase
        end
    end
endmodule
`default_nettype wire
