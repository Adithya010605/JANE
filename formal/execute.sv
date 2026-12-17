module execute_properties(
    input wire [15:0] insn,
    input wire [7:0] pc, tx_head,
    input wire [31:0] regs, state, taps, seed,
    input wire [3:0] pins, latch, drive,
    input wire lsb, tx_empty, rx_full
);
    wire [31:0] next_regs, next_state;
    wire [3:0] next_latch, next_drive;
    wire [8:0] next_pc;
    wire [11:0] delay_slots;
    wire [7:0] rx_byte;
    wire fault, halt, stall, tx_pop, rx_push;
    jane_execute dut(.*);
    always @* begin
        assert(tx_pop == (insn == 16'h9000 && !tx_empty));
        assert(rx_push == (insn == 16'ha000 && !rx_full));
        assert(halt == (insn == 16'hc000));
        assert(stall == ((insn == 16'h9000 && tx_empty) ||
                         (insn == 16'ha000 && rx_full) ||
                         (insn[15:12] == 3 && pins[insn[11:10]] != insn[9])));
        if (stall || fault) begin
            assert(!tx_pop && !rx_push && !halt);
            assert(next_regs == regs && next_state == state);
            assert(next_latch == latch && next_drive == drive);
            assert(next_pc == {1'b0,pc} && delay_slots == 0);
        end
        if (!fault && !stall && insn[15:12] != 7 && insn[15:12] != 8)
            assert(next_pc == {1'b0,pc} + 9'd1);
    end
endmodule
