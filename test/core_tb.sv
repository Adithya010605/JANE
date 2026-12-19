`default_nettype none
module core_tb;
    reg clk=0, rst_n=0, start=0, fast;
    reg [8:0] length;
    reg [31:0] entries;
    reg [3:0] contexts;
    reg [56:0] stim=0;
    reg [23:0] expected_fifo;
    reg [39:0] expected_status;
    reg [15:0] mem [0:255];
    reg [31:0] imem_word;
    wire [15:0] imem_addr, rx_byte;
    wire [4:0] local_addr;
    wire [3:0] running, faults, tx_pop, rx_push;
    wire [15:0] data, oe;
    wire [39:0] status = {running,faults,data,oe};
    wire [23:0] fifo = {tx_pop,rx_push,|rx_push[3:2] ? rx_byte[15:8] : 8'b0,
                        |rx_push[1:0] ? rx_byte[7:0] : 8'b0};
    always @(posedge clk) imem_word <= {mem[imem_addr[15:8]],mem[imem_addr[7:0]]};

    jane_core dut(
        .clk(clk), .rst_n(rst_n), .start(start), .abort_i(stim[56]), .fast(fast),
        .length(length), .fast_length(length), .entries(entries), .contexts(contexts), .lsb(fast ? 4'hf : 4'ha),
        .idle(16'd0), .permissions(16'hffff), .open_drain(16'h3210),
        .seeds({4{32'h89abcdef}}), .masks({4{32'h04c11db7}}),
        .imem_addr(imem_addr), .imem_word(imem_word),
        .local_addr(local_addr), .local_word(mem[local_addr]),
        .pins(stim[55:40]), .tx_empty(stim[39:36]), .rx_full(stim[35:32]),
        .tx_heads(stim[31:0]), .tx_pop(tx_pop), .rx_push(rx_push), .rx_byte(rx_byte),
        .running(running), .faults(faults), .data(data), .oe(oe)
    );

    task tick;
        begin #1 clk=1; #1 clk=0; end
    endtask
    integer fd, cycles, n, t, i, count=0, total=0;
    initial begin
        fd=$fopen("build/core.vec","r");
        if (!fd) $fatal(1,"missing vectors");
        forever begin
            if ($fscanf(fd,"%d %d %d %d %h",cycles,fast,length,n,entries)!=5)
                $fatal(1,"bad header");
            if (cycles==0) begin
                if (!count) $fatal(1,"no tests");
                $display("PASS: %0d core scenarios, %0d clock edges",count,total);
                $finish;
            end
            count=count+1;
            contexts=fast && n==4 ? 4'hd : (1<<n)-1;
            for (i=0;i<length;i=i+1)
                if ($fscanf(fd,"%h",mem[i])!=1) $fatal(1,"bad image");
            stim=0; rst_n=0; tick();
            if (status!==0) $fatal(1,"unsafe reset");
            rst_n=1; start=1; tick(); start=0;
            for (t=0;t<cycles;t=t+1) begin
                if ($fscanf(fd,"%h %h %h",stim,expected_fifo,expected_status)!=3)
                    $fatal(1,"bad cycle");
                #1;
                if (fifo!==expected_fifo)
                    $fatal(1,"case %d edge %d fifo %h expected %h",count,t,fifo,expected_fifo);
                tick();
                if (status!==expected_status)
                    $fatal(1,"case %d edge %d status %h expected %h",count,t,status,expected_status);
                total=total+1;
            end
        end
    end
endmodule
`default_nettype wire
