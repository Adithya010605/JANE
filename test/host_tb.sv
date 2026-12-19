`timescale 1ns/1ps
`default_nettype none
module host_tb;
    reg clk=0, rst_n=0, ena=1, cs=1, sck=0, mosi=0;
    reg [7:0] external_pins=0;
    wire [7:0] out, pad, oe;
    always #5 clk=~clk;
    reg buses=0, ack_low=0, stretch=0, miso=0;
    wire sda = !(oe[0] || ack_low);
    wire scl = !(oe[1] || stretch);
    wire [7:0] inputs = buses ? {5'b0,miso,scl,sda} : external_pins;
    always @(negedge clk)
        if (buses && (pad[1:0] !== 0 || oe[7:2] !== 0)) $fatal(1,"unsafe bus drive");
    tt_um_jane dut(.clk(clk),.rst_n(rst_n),.ena(ena),
        .ui_in({5'b0,mosi,sck,cs}),.uo_out(out),.uio_in(inputs),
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
    integer i, j;
    reg [7:0] spi_rx, address;
    reg [7:0] spi_reply=8'h39;
    integer mixed;
    time last_edge;
    time i2c_start, sample_offset[0:7], stop_offset;
    integer fd, compare, bit_id, cycle;
    reg [31:0] request, expected;
    initial begin
        #6000000;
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
        for (mixed=0; mixed<2; mixed=mixed+1) begin
            rst_n=0; #100; rst_n=1; #100; buses=1;
            if (mixed) fd=$fopen("build/mixed.spi","r");
            else fd=$fopen("build/buses.spi","r");
            if (!fd) $fatal(1,"no bus transcript");
            while ($fscanf(fd,"%h %h %d",request,expected,compare)==3) begin
                frame(request,32);
                if (compare==1 && response!==expected) $fatal(1,"bus setup");
            end
            $fclose(fd);
            fork
                check_cmd(32'h40000000,0);
                begin
                    @(negedge out[3]);
                    if (out[4]!==0) $fatal(1,"SPI polarity");
                    for (i=7;i>=0;i=i-1) begin
                        miso=spi_reply[i];
                        @(posedge out[4]);
                        if (i<7 && $time-last_edge != (mixed ? 240 : 480))
                            $fatal(1,"SPI period %t",$time-last_edge);
                        last_edge=$time;
                        if (out[3]!==0) $fatal(1,"SPI select");
                        spi_rx[i]=out[2];
                        @(negedge out[4]);
                    end
                    @(posedge out[3]);
                    if (spi_rx!==8'h96) $fatal(1,"SPI MOSI %h",spi_rx);
                end
                begin
                    @(negedge sda);
                    i2c_start=$time;
                    if (!scl || out[3]!==0) $fatal(1,"expected concurrent START scl=%b out=%h oe=%h",scl,out,oe);
                    for (j=7;j>=0;j=j-1) begin
                        @(negedge scl);
                        if (j==5) begin
                            stretch=1;
                            wait (!oe[1]);
                            repeat (96) begin
                                @(negedge clk);
                                if (oe[1]) $fatal(1,"ignored stretch");
                            end
                            stretch=0;
                        end
                        @(posedge scl); address[j]=sda;
                        if (!mixed) sample_offset[j]=$time-i2c_start;
                        else if ($time-i2c_start !== sample_offset[j])
                            $fatal(1,"background I2C sample moved at bit %d",j);
                    end
                    if (address!==8'ha4) $fatal(1,"I2C address %h",address);
                    @(negedge scl); ack_low=1;
                    @(posedge scl);
                    if (oe[0]!==0) $fatal(1,"SDA driven during ACK");
                    @(negedge scl); ack_low=0;
                    @(posedge scl);
                    if (sda!==0) $fatal(1,"STOP setup");
                    @(posedge sda);
                    if (!mixed) stop_offset=$time-i2c_start;
                    else if ($time-i2c_start !== stop_offset) $fatal(1,"background STOP moved");
                    if (!scl) $fatal(1,"STOP");
                end
            join
            check_cmd(32'h80000000,32'h39);
            check_cmd(32'h80020000,0);
            check_cmd(32'h50000000,0);
            $display("PASS: concurrent SPI full duplex and I2C address, stretch, ACK, STOP mixed=%d",mixed);
        end
        $finish;
    end
endmodule
`default_nettype wire
