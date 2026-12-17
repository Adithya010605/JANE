`default_nettype none
module execute_tb;
    reg [174:0] stimulus;
    reg [105:0] expected;
    wire [15:0] insn;
    wire [7:0] pc, tx_head, rx_byte;
    wire [31:0] regs, state, taps, seed, next_regs, next_state;
    wire [3:0] pins, latch, drive, next_latch, next_drive;
    wire [8:0] next_pc;
    wire [11:0] delay_slots;
    wire lsb, tx_empty, rx_full, fault, halt, stall, tx_pop, rx_push;
    assign {insn,pc,regs,state,taps,seed,pins,latch,drive,lsb,tx_empty,rx_full,tx_head} = stimulus;
    jane_execute dut(.*);
    wire [105:0] actual = {next_pc,next_regs,next_state,next_latch,next_drive,
                           delay_slots,fault,halt,stall,tx_pop,rx_push,rx_byte};
    integer fd, i;
    initial begin
        fd = $fopen("build/execute.vec","r");
        if (!fd) $fatal(1,"missing input vectors");
        for (i=0; i<131072; i=i+1) begin
            if ($fscanf(fd,"%h %h",stimulus,expected) != 2)
                $fatal(1,"invalid vector %0d",i);
            #1;
            if (actual !== expected)
                $fatal(1,"insn=%h lsb=%b got=%h expected=%h",insn,lsb,actual,expected);
        end
        $fclose(fd);
        $display("PASS: %0d execution vectors", i);
    end
endmodule
`default_nettype wire
