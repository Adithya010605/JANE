`default_nettype none
// Hold configuration stable from start through halt/abort_i. Start is a one-cycle
// pulse while idle. Pin bundles are logical P0..P3 per context, before mapping.
// Program memory samples imem_addr at the next edge and returns registered data.
// Local fast memory must supply local_word combinationally from local_addr.
module jane_core (
    input wire clk, rst_n, start, abort_i, fast,
    input wire [3:0] contexts, lsb,
    input wire [8:0] length, fast_length,
    input wire [31:0] entries,
    input wire [127:0] seeds, masks,
    input wire [15:0] idle, permissions, open_drain, pins,
    output wire [15:0] data, oe,
    output wire [3:0] running, faults,
    output wire [15:0] imem_addr,
    input wire [31:0] imem_word,
    output wire [4:0] local_addr,
    input wire [15:0] local_word,
    input wire [3:0] tx_empty, rx_full,
    input wire [31:0] tx_heads,
    output wire [3:0] tx_pop, rx_push,
    output wire [15:0] rx_byte
);
    for (genvar e=0; e<2; e=e+1) begin : engines
        wire [4:0] pc_low;
        if (e==0) begin : fast_pc
            assign local_addr = pc_low;
        end else begin : normal_only
            wire _unused = &{1'b0,pc_low};
        end
        jane_pair engine (
            .clk(clk), .rst_n(rst_n), .start(start), .abort_i(abort_i),
            .fast(fast && e==0), .length(fast && e==0 ? fast_length : length),
            .contexts(contexts[e*2+:2]), .lsb(lsb[e*2+:2]),
            .entries(entries[e*16+:16]), .seeds(seeds[e*64+:64]), .masks(masks[e*64+:64]),
            .idle(idle[e*8+:8]), .permissions(permissions[e*8+:8]),
            .open_drain(open_drain[e*8+:8]), .pins(pins[e*8+:8]),
            .data(data[e*8+:8]), .oe(oe[e*8+:8]),
            .running(running[e*2+:2]), .faults(faults[e*2+:2]),
            .imem_addr(imem_addr[e*8+:8]), .imem_word(imem_word[e*16+:16]),
            .local_addr(pc_low), .local_word(local_word),
            .tx_empty(tx_empty[e*2+:2]), .rx_full(rx_full[e*2+:2]),
            .tx_heads(tx_heads[e*16+:16]), .tx_pop(tx_pop[e*2+:2]),
            .rx_push(rx_push[e*2+:2]), .rx_byte(rx_byte[e*8+:8])
        );
    end
endmodule
`default_nettype wire
