`timescale 1ns/1ps
`default_nettype none
module system_tb;
    reg clk=0, rst_n=0, abort_i=0, fast=0, flush=0;
    reg [1:0] start=0, req=0, bank=0, host_id=0;
    reg [3:0] contexts=1;
    reg [31:0] entries=0;
    reg [11:0] size=0;
    reg mem_write=0, host_push=0, host_pop=0;
    reg [9:0] addr=0;
    reg [15:0] wdata=0;
    reg [7:0] host_byte=0;
    wire [1:0] ready, rvalid, can_push, can_pop, busy, done, short_xfer, start_ready;
    wire [15:0] data[0:1], oe[0:1], rdata[0:1];
    wire [3:0] running[0:1], faults[0:1];
    wire [7:0] head[0:1];
    wire [11:0] count[0:1];
    reg [15:0] tx[0:31], rx[0:31];
    for (genvar g=0;g<2;g=g+1) begin : endpoint
        jane_system dut (
            .clk(clk), .rst_n(rst_n), .start(start[g]), .abort_i(abort_i),
            .fast(fast), .flush(flush), .contexts(contexts), .lsb(4'hf),
            .entries(entries), .seeds(128'd0), .masks(128'd0), .idle(16'd0),
            .permissions(g==0 ? 16'h0001 : 16'd0), .open_drain(16'd0),
            .pins(g==0 ? 16'd0 : {15'd0,data[0][0]}), .data(data[g]), .oe(oe[g]),
            .running(running[g]), .faults(faults[g]), .mem_req(req[g]), .mem_write(mem_write),
            .bank(bank), .addr(addr), .wdata(wdata), .mem_ready(ready[g]),
            .rvalid(rvalid[g]), .rdata(rdata[g]), .host_id(host_id),
            .host_push(host_push && g==0), .host_pop(host_pop && g==0),
            .host_byte(host_byte), .host_head(head[g]), .can_push(can_push[g]),
            .can_pop(can_pop[g]), .owner(2'd0), .capture(g==1), .size(size),
            .packet_busy(busy[g]), .packet_done(done[g]), .short_transfer(short_xfer[g]),
            .count(count[g]), .start_ready(start_ready[g])
        );
    end
    task tick;
        begin #5 clk=1; #5 clk=0; end
    endtask
    task access_word(input integer id, input [1:0] b, input [9:0] a,
                     input wr, input [15:0] word);
        begin
            req=1<<id; bank=b; addr=a; mem_write=wr; wdata=word;
            #1;
            if (ready[id]!==1) $fatal(1,"unexpected reject bank %d addr %d",b,a);
            tick();
            if (!wr && (rvalid[id]!==1 || rdata[id]!==word))
                $fatal(1,"readback bank %d addr %d got %h want %h",b,a,rdata[id],word);
            req=0;
        end
    endtask
    function automatic [7:0] pattern(input integer n);
        pattern=(n*37+83)^(n>>4);
    endfunction
    task loopback(input integer n);
        integer j;
        begin
            size=n; flush=1; tick(); flush=0;
            for (j=0;j<n;j=j+2)
                access_word(0,2,j/2,1,{pattern(j+1),pattern(j)});
            start=1; #1;
            if (start_ready[0]!==1) $fatal(1,"TX not ready");
            tick(); start=0;
            // Attempt a conflicting host push and a packet overwrite.
            host_id=0; host_push=1; req=1; addr=0; wdata=0; #1;
            if (can_push[0]!==0 || ready[0]!==0) $fatal(1,"TX ownership");
            tick(); host_push=0; req=0;
            host_id=1; #1;
            if (can_push[0]!==1) $fatal(1,"unrelated queue blocked");
            if (contexts[2]) begin
                host_id=2; host_byte=8'hc7; host_push=1;
                if (!can_push[0]) $fatal(1,"background blocked");
            end
            tick(); host_push=0; host_id=0;
            repeat(4) tick();
            start=2; tick(); start=0;
            // RX runs three startup slots to fill its synchronizer.
            for (j=0;j<48*n+3;j=j+1) begin
                if (faults[0]!==0 || faults[1]!==0 || short_xfer!==0)
                    $fatal(1,"burst fault at %d",j);
                if (busy[1] && can_pop[1]!==0) $fatal(1,"RX ownership");
                if (ready!==0) $fatal(1,"memory exposed during execution");
                tick();
            end
            if (done!==3 || busy!==0 || count[0]!==n || count[1]!==n)
                $fatal(1,"incomplete burst %d tx %d rx %d",n,count[0],count[1]);
            if (contexts[2]) begin
                host_id=2; #1;
                if (!can_pop[0] || head[0]!==8'hc7) $fatal(1,"background during DMA");
                host_id=0;
            end
            abort_i=1; tick(); abort_i=0;
            if (oe[0]!==0 || oe[1]!==0) $fatal(1,"abort left driver enabled");
            for (j=0;j<n;j=j+2)
                access_word(1,2,j/2,0,{j+1<n ? pattern(j+1) : 8'd0,pattern(j)});
            $display("PASS: %0d byte Manchester loopback",n);
        end
    endtask
    integer i;
    initial begin
        $readmemh("build/tx.hex",tx);
        $readmemh("build/rx.hex",rx);
        tick(); rst_n=1; #1;
        if (start_ready!==0) $fatal(1,"uninitialized image accepted");
        mem_write=1; bank=0; addr=1; req=1; #1;
        if (ready[0]!==0) $fatal(1,"skipped address");
        tick(); req=0;
        for (i=0;i<256;i=i+1) access_word(0,0,i,1,i^16'hac45);
        for (i=0;i<256;i=i+1) access_word(0,0,i,0,i^16'hac45);
        for (i=0;i<256;i=i+1) access_word(0,3,i,0,i^16'hac45);
        // Four independent echo loops. Fill both FIFO banks through the host.
        access_word(0,0,0,1,16'h9000);
        req=1; bank=3; addr=0; mem_write=1; #1;
        if (ready[0]!==0) $fatal(1,"replica accepted write");
        addr=1; mem_write=0; #1;
        if (ready[0]!==0) $fatal(1,"stale replica tail accessible");
        req=0;
        access_word(0,0,1,1,16'hbe00);
        access_word(0,0,2,1,16'ha000);
        access_word(0,0,3,1,16'h7000);
        entries=4; #1;
        if (start_ready[0]!==0) $fatal(1,"entry beyond shortened image");
        entries=0; contexts=15;
        for (i=0;i<16;i=i+1) begin
            host_id=i%4; host_push=1; host_byte=pattern(i); #1;
            if (!can_push[0]) $fatal(1,"early full");
            tick();
        end
        if (can_push[0]!==0) $fatal(1,"full not asserted");
        host_push=0; start=1; tick(); start=0;
        repeat(84) tick();
        for (i=0;i<16;i=i+1) begin
            host_id=i%4; host_pop=1; #1;
            if (can_pop[0]!==1 || head[0]!==pattern(i)) $fatal(1,"echo %d",i);
            tick();
        end
        host_pop=0; abort_i=1; tick(); abort_i=0;
        $display("PASS: 256-word store and four concurrent echo contexts");
        // A one-word fast program branches out of range. Both background
        // contexts must continue to use the full four-word SRAM program.
        fast=1; contexts=13;
        access_word(0,1,0,1,16'h7001);
        for (i=0;i<16;i=i+1) begin
            contexts=i; #1;
            if (start_ready[0] !== ((i & 3)==1)) $fatal(1,"fast mask %d",i);
        end
        contexts=13; entries=1; #1;
        if (start_ready[0]!==0) $fatal(1,"invalid fast entry");
        entries=32'h04000000; #1;
        if (start_ready[0]!==0) $fatal(1,"invalid background entry");
        entries=0;
        for (i=2;i<4;i=i+1) begin
            host_id=i; host_byte=pattern(i); host_push=1; tick();
        end
        host_push=0; start=1; tick(); start=0;
        repeat(12) tick();
        if (faults[0]!==1 || running[0]!==12) $fatal(1,"fault isolation");
        for (i=2;i<4;i=i+1) begin
            host_id=i; host_pop=1; #1;
            if (can_pop[0]!==1 || head[0]!==pattern(i)) $fatal(1,"mixed echo");
            tick();
        end
        host_pop=0; abort_i=1; tick(); abort_i=0;
        $display("PASS: all mixed masks, independent lengths and fault isolation");
        contexts=1;
        for (i=0;i<32;i=i+1) begin
            access_word(0,1,i,1,tx[i]);
            access_word(1,1,i,1,rx[i]);
            access_word(0,1,i,0,tx[i]);
            access_word(1,1,i,0,rx[i]);
        end
        size=2049; #1;
        if (start_ready!==0) $fatal(1,"oversize burst");
        size=1; #1;
        if (start_ready[0]!==0) $fatal(1,"uninitialized packet");
        loopback(1); loopback(2); loopback(3); loopback(65); loopback(1526); loopback(2048);
        access_word(1,0,0,1,16'h7000);
        contexts=13; loopback(128); contexts=1;
        // Capture halts after one byte of a two-byte request.
        access_word(1,1,0,1,16'ha000);
        access_word(1,1,1,1,16'hc000);
        flush=1; tick(); flush=0; size=2; start=2; tick(); start=0;
        repeat(6) tick();
        if (short_xfer[1]!==1 || busy[1]!==0 || count[1]!==1)
            $fatal(1,"short transfer not reported");
        rst_n=0; tick(); rst_n=1; size=0; #1;
        if (start_ready!==0) $fatal(1,"reset did not invalidate stores");
        $display("PASS: short transfer and reset");
        $finish;
    end
endmodule
`default_nettype wire
