`timescale 1ns/1ps
`default_nettype none
module host_tb;
    reg clk=0, rst_n=0, ena=1, cs=1, sck=0, mosi=0;
    reg [7:0] external_pins=0;
    wire [7:0] out, pad, oe;
    always #5 clk=~clk;
    tt_um_jane dut(.clk(clk),.rst_n(rst_n),.ena(ena),
        .ui_in({5'b0,mosi,sck,cs}),.uo_out(out),.uio_in(external_pins),
        .uio_out(pad),.uio_oe(oe));
    reg [31:0] response;
    task frame(input [31:0] word, input integer bits);
        integer j;
        begin
            cs=0; #83;
            for (j=bits-1;j>=0;j=j-1) begin
                mosi=word[j%32]; #57;
                sck=1; response={response[30:0],out[0]}; #91;
                sck=0; #53;
            end
            #56; cs=1; #107;
        end
    endtask
    task check_cmd(input [31:0] word, input [31:0] expected);
        begin
            frame(word,32); frame(0,32);
            if (response!==expected)
                $fatal(1,"%h got %h expected %h",word,response,expected);
        end
    endtask
    localparam [31:0] ERR=32'h80000000;
    integer fd, compare, bit_id, cycle;
    reg [31:0] request, expected;
    initial begin
        #3000000;
        $fatal(1,"host timeout");
    end
    initial begin
        #52; rst_n=1; #100;
        if (oe!==0 || out!==2) $fatal(1,"reset");
        check_cmd(32'h40000000,ERR);
        check_cmd(32'h30000001,0);
        frame(32'h300000ff,31); frame(0,32);
        if (response!==32'hc0000000) $fatal(1,"short frame");
        frame(32'h300000ff,97); frame(0,32);
        if (response!==32'hc0000000) $fatal(1,"long frame");
        check_cmd(32'h90000000,1);
        check_cmd(32'h30220000,ERR);
        check_cmd(32'h10019000,ERR);
        check_cmd(32'h10009000,0);
        check_cmd(32'h1001be00,0);
        check_cmd(32'h1002a000,0);
        check_cmd(32'h10037000,0);
        check_cmd(32'h20010000,16'hbe00);
        check_cmd(32'h40000000,0);
        check_cmd(32'h30000000,ERR);
        check_cmd(32'h10000000,ERR);
        check_cmd(32'h60000000,ERR);
        check_cmd(32'h70040033,ERR);
        check_cmd(32'h700000a5,0);
        check_cmd(32'h80000000,32'ha5);
        check_cmd(32'h80000000,ERR);
        check_cmd(32'h50000000,0);
        check_cmd(32'h60000000,0);
        $display("PASS: SPI framing, program readback, FIFO echo and runtime locks");
        // Fast mode. P0 reads uio[6], drives open drain on uio[1].
        // P1 mirrors a SET on dedicated output 2.
        check_cmd(32'h30000101,0);
        check_cmd(32'h30040001,0);
        check_cmd(32'h30050001,0);
        check_cmd(32'h30170006,0);
        check_cmd(32'h301b1000,0);
        check_cmd(32'h301f0011,0);
        check_cmd(32'h14001600,0);
        check_cmd(32'h14013200,0);
        check_cmd(32'h14021200,0);
        check_cmd(32'h14033000,0);
        check_cmd(32'h14047000,0);
        check_cmd(32'h40000000,0);
        if (out[7:1]!==2 || oe!==2 || pad!==0) $fatal(1,"drive");
        external_pins=64; #100;
        if (oe!==0 || pad!==0) $fatal(1,"release");
        check_cmd(32'h50000000,0);
        if (out!==2 || oe!==0) $fatal(1,"abort");
        external_pins=0;
        check_cmd(32'h40000000,0);
        if (oe!==2) $fatal(1,"restart");
        ena=0; #2;
        if (oe!==0 || out!==0) $fatal(1,"deselect");
        #100; ena=1; #101;
        check_cmd(32'h90000000,0);
        check_cmd(32'h20000000,ERR);
        $display("PASS: fast GPIO, open drain, abort and deselection");
        fd=$fopen("build/uart.spi","r");
        if (!fd) $fatal(1,"no host transcript");
        fork
            begin
                while ($fscanf(fd,"%h %h %d",request,expected,compare)==3) begin
                    frame(request,32);
                    if (compare==1 && response!==expected)
                        $fatal(1,"driver expected %h got %h",expected,response);
                end
                $fclose(fd);
            end
            begin
                @(posedge out[2]); // configured idle
                @(negedge out[2]); // start bit
                for (bit_id=0;bit_id<10;bit_id=bit_id+1)
                    for (cycle=0;cycle<520;cycle=cycle+1) begin
                        @(negedge clk);
                        if (out[2]!==bit_id[0])
                            $fatal(1,"UART bit %d cycle %d",bit_id,cycle);
                    end
            end
        join
        $display("PASS: host driver transcript and 5200 UART pin cycles");
        $finish;
    end
endmodule
`default_nettype wire
