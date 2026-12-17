`default_nettype none
module tt_um_jane (
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire selected = ena && rst_n;
    reg [1:0] reset_pipe;
    always @(posedge clk or negedge selected)
        if (!selected) reset_pipe <= 0;
        else reset_pipe <= {reset_pipe[0],1'b1};
    wire live = reset_pipe[1];
    wire [31:0] req;
    reg [31:0] reply;
    wire command, malformed, miso;
    jane_host host (.clk(clk),.rst_n(live),.cs_n(ui_in[0]),.sck(ui_in[1]),
        .mosi(ui_in[2]),.reply(reply),.miso(miso),.command(command),
        .malformed(malformed),.request(req));

    wire [3:0] op = req[31:28];
    wire [11:0] index = req[27:16];
    wire [15:0] value = req[15:0];
    wire [3:0] running, faults;
    wire busy, done, short_xfer, ready, valid, can_push, can_pop, start_ready;
    wire [11:0] count;
    wire [15:0] rdata, pins, data, oe;
    wire [7:0] head;
    wire stopped = !(|running) && !busy;
    // 0 mode, 1..2 entry PCs, 3..5 pad defaults, 6 burst,
    // 7..14 seeds, 15..22 taps, 23..26 input maps, 27..33 output maps.
    reg [15:0] cfg [0:33];
    wire [127:0] seeds, masks;
    for (genvar k=0;k<8;k=k+1) begin : feedback
        assign seeds[k*16+:16] = cfg[7+k];
        assign masks[k*16+:16] = cfg[15+k];
    end
    wire [15:0] sources = {3'b0,ui_in[7:3],uio_in};
    for (genvar k=0;k<16;k=k+1) begin : readers
        assign pins[k] = sources[cfg[23+k/4][(k%4)*4+:4]];
    end
    wire [13:0] pads;
    for (genvar k=0;k<14;k=k+1) begin : writers
        wire [3:0] source = cfg[27+k/2][(k%2)*8+:4];
        wire enabled = live && cfg[27+k/2][(k%2)*8+4];
        assign pads[k] = enabled && data[source];
        if (k<8) begin : bidirectional
            assign uio_oe[k] = enabled && oe[source];
        end
    end
    assign uio_out = pads[7:0];
    assign uo_out = live ? {pads[13:8],stopped,miso} : 8'b0;

    wire fifo_ok = index < 4;
    wire control = command && index == 0;
    jane_system system_i (
        .clk(clk),.rst_n(live),.start(control && op==4),
        .abort_i(control && op==5),.flush(control && op==6),
        .fast(cfg[0][8]),.contexts(cfg[0][3:0]),.lsb(cfg[0][7:4]),
        .entries({cfg[2],cfg[1]}),.idle(cfg[3]),.permissions(cfg[4]),
        .open_drain(cfg[5]),.seeds(seeds),.masks(masks),
        .pins(pins),.data(data),.oe(oe),.running(running),.faults(faults),
        .mem_req(command && (op==1 || op==2)),.mem_write(op==1),
        .bank(index[11:10]),.addr(index[9:0]),.wdata(value),
        .mem_ready(ready),.rvalid(valid),.rdata(rdata),
        .host_id(index[1:0]),.host_push(command && fifo_ok && op==7),
        .host_pop(command && fifo_ok && op==8),.host_byte(value[7:0]),
        .host_head(head),.can_push(can_push),.can_pop(can_pop),
        .owner(cfg[6][13:12]),.capture(cfg[6][14]),.size(cfg[6][11:0]),
        .packet_busy(busy),.packet_done(done),.short_transfer(short_xfer),
        .count(count),.start_ready(start_ready)
    );

    localparam [31:0] REJECT=32'h80000000, BAD_FRAME=32'hc0000000;
    integer i;
    always @(posedge clk) begin
        if (!live) begin
            reply <= 0;
            for (i=0;i<34;i=i+1) cfg[i] <= 0;
        end else if (malformed) reply <= BAD_FRAME;
        else if (valid) reply <= {16'b0,rdata};
        else if (command) begin
            reply <= REJECT;
            case (op)
                0: reply <= {8'b0,count,start_ready,short_xfer,done,busy,faults,running};
                1,2: if (ready) reply <= 0;
                3: if (stopped && index<34) begin
                    cfg[index[5:0]] <= value;
                    reply <= 0;
                end
                4: if (control && start_ready) reply <= 0;
                5: if (control) reply <= 0;
                6: if (control && stopped) reply <= 0;
                7: if (fifo_ok && can_push) reply <= 0;
                8: if (fifo_ok && can_pop) reply <= {24'b0,head};
                9: if (index<34) reply <= {16'b0,cfg[index[5:0]]};
                default: reply <= REJECT;
            endcase
        end
    end
endmodule
`default_nettype wire
