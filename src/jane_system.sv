`default_nettype none
// Internal parallel management interface. The external host adapter and physical
// pin mapper are separate blocks. Hold configuration stable throughout a run.
module jane_system (
    input wire clk, rst_n, start, abort_i, fast, flush,
    input wire [3:0] contexts, lsb,
    input wire [31:0] entries,
    input wire [127:0] seeds, masks,
    input wire [15:0] idle, permissions, open_drain, pins,
    output wire [15:0] data, oe,
    output wire [3:0] running, faults,
    input wire mem_req, mem_write,
    input wire [1:0] bank,
    input wire [9:0] addr,
    input wire [15:0] wdata,
    output wire mem_ready,
    output reg rvalid,
    output wire [15:0] rdata,
    input wire [1:0] host_id,
    input wire host_push, host_pop,
    input wire [7:0] host_byte,
    output wire [7:0] host_head,
    output wire can_push, can_pop,
    input wire [1:0] owner,
    input wire capture,
    input wire [11:0] size,
    output wire packet_busy, packet_done, short_transfer,
    output wire [11:0] count,
    output wire start_ready
);
    wire dma_en, dma_we, dma_push, dma_pop;
    wire [9:0] dma_addr;
    wire [15:0] dma_word;
    wire [7:0] dma_byte;
    reg [8:0] normal_len, fast_len;
    reg [10:0] packet_words;
    wire [8:0] length = fast ? fast_len : normal_len;
    wire [3:0] bad_entry;
    wire stopped = !(|running) && !packet_busy;
    wire cfg_ok = rst_n && !abort_i && stopped;
    wire [3:0] tx_full, tx_empty, rx_full, rx_empty, tx_pop, rx_push;
    wire [31:0] tx_heads, rx_heads;
    wire [7:0] rx_byte;
    wire [11:0] available = {packet_words,1'b0};
    wire burst_ok = size == 0 || (contexts[owner] && size <= 2048 &&
        (capture ? rx_empty[owner] : (tx_empty[owner] && size <= available)));
    assign start_ready = cfg_ok && !flush && !mem_req && |contexts &&
        (!fast || contexts == 1) && !(|bad_entry) && burst_ok;
    wire launch = start && start_ready;

    // Each load starts at zero and appends contiguous words. Reads beyond
    // the initialized prefix are rejected even if SRAM contains old data.
    wire [10:0] prefix = bank == 0 ? {2'b0,normal_len} :
                         bank == 1 ? {2'b0,fast_len} : packet_words;
    wire in_range = bank == 0 ? addr < 256 : bank == 1 ? addr < 32 : bank == 2;
    assign mem_ready = cfg_ok && !start && in_range &&
        (mem_write ? (addr == 0 || {1'b0,addr} == prefix) : {1'b0,addr} < prefix);
    wire access_ok = mem_req && mem_ready;
    wire write_ok = access_ok && mem_write;
    wire [7:0] imem_addr;
    wire [4:0] local_addr;
    wire [15:0] imem_word, packet_word;
    reg [15:0] fast_mem [0:31];
    reg [15:0] fast_read;
    reg [1:0] read_bank;
    assign rdata = read_bank == 0 ? imem_word : read_bank == 1 ? fast_read : packet_word;
    always @(posedge clk) begin
        if (!rst_n) begin
            normal_len <= 0;
            fast_len <= 0;
            packet_words <= 0;
            rvalid <= 0;
            read_bank <= 0;
        end else begin
            rvalid <= access_ok && !mem_write;
            if (access_ok) read_bank <= bank;
            if (write_ok && bank == 0) normal_len <= {1'b0,addr[7:0]} + 9'd1;
            if (access_ok && bank == 1) begin
                if (mem_write) begin
                    fast_mem[addr[4:0]] <= wdata;
                    fast_len <= {4'b0,addr[4:0]} + 9'd1;
                end else fast_read <= fast_mem[addr[4:0]];
            end
            if (write_ok && bank == 2) packet_words <= {1'b0,addr} + 11'd1;
            if (launch && capture && size != 0) packet_words <= 0;
            if (dma_we) packet_words <= {1'b0,dma_addr} + 11'd1;
        end
    end
    jane_sram program_ram (
        .clk(clk), .en((!fast && |running) || (access_ok && bank == 0)),
        .we(write_ok && bank == 0), .addr(stopped ? addr[7:0] : imem_addr),
        .din(wdata), .dout(imem_word)
    );

    jane_sram #(.AW(10)) packet_ram (
        .clk(clk), .en(dma_en || (access_ok && bank == 2)),
        .we(dma_we || (write_ok && bank == 2)), .addr(packet_busy ? dma_addr : addr),
        .din(packet_busy ? dma_word : wdata), .dout(packet_word)
    );
    jane_packet transfer (
        .clk(clk), .rst_n(rst_n), .abort_i(abort_i), .start(launch), .capture(capture),
        .size(size), .stopped(!running[owner]), .fault(faults[owner]),
        .tx_full(tx_full[owner]), .rx_empty(rx_empty[owner]), .rx_head(rx_heads[owner*8 +: 8]),
        .tx_push(dma_push), .rx_pop(dma_pop), .tx_byte(dma_byte), .mem_en(dma_en),
        .mem_we(dma_we), .mem_addr(dma_addr), .mem_din(dma_word), .mem_dout(packet_word),
        .busy(packet_busy), .done(packet_done), .short_transfer(short_transfer), .count(count)
    );

    wire clear = !rst_n || (flush && stopped);
    wire host_ok = !clear && !abort_i && !start;
    wire owns = packet_busy && owner == host_id;
    assign can_push = host_ok && !tx_full[host_id] && !(owns && !capture);
    assign can_pop = host_ok && !rx_empty[host_id] && !(owns && capture);
    assign host_head = rx_heads[host_id*8 +: 8];
    for (genvar i=0; i<4; i=i+1) begin : queues
        assign bad_entry[i] = contexts[i] && {1'b0,entries[i*8 +: 8]} >= length;
        wire use_dma = dma_push && owner == i;
        jane_fifo tx (
            .clk(clk), .clear(clear), .push(use_dma || (host_push && can_push && host_id == i)),
            .pop(tx_pop[i]), .din(use_dma ? dma_byte : host_byte), .head(tx_heads[i*8 +: 8]),
            .empty(tx_empty[i]), .full(tx_full[i])
        );
        jane_fifo rx (
            .clk(clk), .clear(clear), .push(rx_push[i]),
            .pop((dma_pop && owner == i) || (host_pop && can_pop && host_id == i)),
            .din(rx_byte), .head(rx_heads[i*8 +: 8]), .empty(rx_empty[i]), .full(rx_full[i])
        );
    end

    jane_core core (
        .clk(clk), .rst_n(rst_n), .start(launch), .abort_i(abort_i), .fast(fast),
        .contexts(contexts), .lsb(lsb), .length(length), .entries(entries),
        .seeds(seeds), .masks(masks), .idle(idle), .permissions(permissions),
        .open_drain(open_drain), .pins(pins), .data(data), .oe(oe),
        .running(running), .faults(faults), .imem_addr(imem_addr), .imem_word(imem_word),
        .local_addr(local_addr), .local_word(fast_mem[local_addr]),
        .tx_empty(tx_empty), .rx_full(rx_full), .tx_heads(tx_heads),
        .tx_pop(tx_pop), .rx_push(rx_push), .rx_byte(rx_byte)
    );
endmodule
`default_nettype wire
