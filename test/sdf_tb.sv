`timescale 1ns/1ps
`default_nettype none
module sdf_tb;
    reg clk=0, rst_n=0, cs=1, sck=0, mosi=0;
    wire [7:0] out, pad, oe;
    tt_um_jane dut(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in({5'd0,mosi,sck,cs}),
        .uio_in(8'd0),.uo_out(out),.uio_out(pad),.uio_oe(oe));
    always #8.333 clk=~clk;
    string filename;
    realtime edge_time;
    initial begin
        @(posedge clk); edge_time=$realtime;
        @(posedge dut.clk_regs);
        $display("Root clock delay %0.3f ns", $realtime-edge_time);
        if ($realtime-edge_time <= 0 || $realtime-edge_time > 2)
            $fatal(1,"missing or unexpected root clock delay");
    end
    reg [31:0] result;
    task frame(input [31:0] value);
        integer i;
        begin
            cs=0; #160;
            for (i=31;i>=0;i=i-1) begin
                mosi=value[i]; #150; sck=1;
                result={result[30:0],out[0]};
                #160; sck=0; #10;
            end
            #150; cs=1; #175;
        end
    endtask
    task check(input [31:0] value, expected);
        begin
            frame(value); frame(0);
            if (result!==expected) $fatal(1,"%h got %h expected %h",value,result,expected);
        end
    endtask
    initial begin
        if (!$value$plusargs("sdf=%s",filename)) $fatal(1,"missing SDF");
        $sdf_annotate(filename,dut);
        #200; rst_n=1; #400;
        if (oe!==0 || out!==2) $fatal(1,"reset %h %h",oe,out);
        check(32'h30000101,0);
        check(32'h90000000,32'h101);
        check(32'h301f0010,0);
        check(32'h14001200,0);
        check(32'h14017001,0);
        check(32'h40000000,0);
        if (out[2:1]!==2'b10) $fatal(1,"fast GPIO");
        check(32'h50000000,0);
        if (out[2:1]!==2'b01) $fatal(1,"abort");
        $display("PASS: SDF host and fast GPIO at 16.666 ns");
        $finish;
    end
endmodule
`default_nettype wire
