`default_nettype none
// Hold configuration stable from start through halt/abort_i. Start is a one-cycle
// pulse while idle. Pin bundles are logical P0..P3 per context, before mapping.
// Program memory samples imem_addr at the next edge and returns registered data.
// Local fast memory must supply local_word combinationally from local_addr.
module jane_pair (
    input wire clk, rst_n, start, abort_i, fast,
    input wire [1:0] contexts, lsb,
    input wire [8:0] length,
    input wire [15:0] entries,
    input wire [63:0] seeds, masks,
    input wire [7:0] idle, permissions, open_drain, pins,
    output wire [7:0] data, oe,
    output reg [1:0] running, faults,
    output wire [7:0] imem_addr,
    input wire [15:0] imem_word,
    output wire [4:0] local_addr,
    input wire [15:0] local_word,
    input wire [1:0] tx_empty, rx_full,
    input wire [15:0] tx_heads,
    output wire [1:0] tx_pop, rx_push,
    output wire [7:0] rx_byte
);
    reg [8:0] pc [0:1];
    reg [31:0] regs [0:1], feedback [0:1];
    reg [11:0] countdown [0:1];
    reg [3:0] latch [0:1], drive [0:1];
    // Register effective enables so a simultaneous latch/direction update
    // cannot briefly pull a released open-drain bus low on launch.
    reg [3:0] enabled [0:1];
    reg [7:0] sync1, sync2;
    // At edge n SRAM samples PC[issue]. At n+1 execute its registered
    // word while sampling the other PC. Updated PC is visible at n+2.
    reg issue, valid;
    wire id = fast ? 1'b0 : ~issue;
    wire [1:0] onehot = 2'b01 << id;
    assign imem_addr = pc[issue][7:0];
    // SRAM outputs are unspecified before a read. Isolate unused fetches
    // before decode so mapped feedback logic sees a known NOP on reset.
    (* keep *) wire [15:0] instruction;
    assign instruction = !(rst_n && !start && !abort_i && running[id] &&
                           (fast || valid) && pc[id] < length) ? 16'b0 :
                         fast ? local_word : imem_word;
    wire [8:0] active_pc = pc[id];
    wire invalid_pc = active_pc >= length || (fast && active_pc >= 32);
    wire eligible = rst_n && !start && !abort_i && running[id] &&
                    (fast || valid) && countdown[id] == 0;
    wire [8:0] next_pc;
    wire [31:0] next_regs, next_state;
    wire [3:0] next_latch, next_drive;
    wire [11:0] delay_slots;
    wire fault, halt, stall, pop, push;
    assign local_addr = pc[0][4:0];
    assign tx_pop = eligible && !invalid_pc && pop ? onehot : 0;
    assign rx_push = eligible && !invalid_pc && push ? onehot : 0;

    jane_execute unit (
        .insn(instruction), .pc(active_pc[7:0]), .regs(regs[id]), .state(feedback[id]),
        .taps(masks[id*32 +: 32]), .seed(seeds[id*32 +: 32]),
        .pins(sync2[id*4 +: 4]), .latch(latch[id]), .drive(drive[id]), .lsb(lsb[id]),
        .tx_empty(tx_empty[id]), .rx_full(rx_full[id]), .tx_head(tx_heads[id*8 +: 8]),
        .next_pc(next_pc), .next_regs(next_regs), .next_state(next_state),
        .next_latch(next_latch), .next_drive(next_drive), .delay_slots(delay_slots),
        .fault(fault), .halt(halt), .stall(stall), .tx_pop(pop), .rx_push(push),
        .rx_byte(rx_byte)
    );

    for (genvar g=0; g<2; g=g+1) begin : outputs
        wire [3:0] od = open_drain[g*4 +: 4];
        assign data[g*4 +: 4] = (running[g] ? latch[g] : idle[g*4 +: 4]) & ~od;
        assign oe[g*4 +: 4] = enabled[g];
    end

    // Use explicit per-context counters. Clear inactive timers independently of decode.
    for (genvar c=0; c<2; c=c+1) begin : timers
        always @(posedge clk) begin
            if (!rst_n) countdown[c] <= 0;
            else if (start || abort_i || !running[c]) countdown[c] <= 0;
            else if (id == c && (fast || valid)) begin
                if (countdown[c] != 0) countdown[c] <= countdown[c] - 12'd1;
                else if (!invalid_pc && !fault && !stall) countdown[c] <= delay_slots;
            end
        end
    end

    integer i;
    always @(posedge clk) begin
        if (!rst_n || abort_i || start) begin
            running <= (rst_n && start && !abort_i) ? contexts & (fast ? 2'b01 : 2'b11) : 0;
            faults <= 0;
            valid <= 0;
            issue <= 0;
            sync1 <= 0;
            sync2 <= 0;
            for (i=0; i<2; i=i+1) begin
                pc[i] <= rst_n ? {1'b0,entries[i*8 +: 8]} : 0;
                regs[i] <= 0;
                feedback[i] <= rst_n ? seeds[i*32 +: 32] : 0;
                latch[i] <= rst_n ? idle[i*4 +: 4] : 0;
                drive[i] <= rst_n ? permissions[i*4 +: 4] : 0;
                enabled[i] <= (rst_n && !abort_i && start && contexts[i] && (!fast || i==0))
                    ? permissions[i*4 +: 4] & ~(idle[i*4 +: 4] & open_drain[i*4 +: 4]) : 0;
            end
        end else begin
            sync1 <= pins;
            sync2 <= sync1;
            if (!fast) begin
                valid <= running[issue];
                issue <= ~issue;
            end
            if (running[id] && (fast || valid) && countdown[id] == 0) begin
                if (invalid_pc || fault) begin
                    enabled[id] <= 0;
                    faults[id] <= 1;
                    running[id] <= 0;
                end else if (!stall) begin
                    running[id] <= !halt;
                    pc[id] <= next_pc;
                    regs[id] <= next_regs;
                    feedback[id] <= next_state;
                    latch[id] <= next_latch;
                    drive[id] <= next_drive;
                    enabled[id] <= halt ? 0 : next_drive & ~(next_latch & open_drain[id*4 +: 4]);
                end
            end
        end
    end
endmodule
`default_nettype wire
