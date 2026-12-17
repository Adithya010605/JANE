`default_nettype none
module fifo_tb;
    reg clk=0, clear, push, pop;
    reg [7:0] din;
    wire [7:0] head;
    wire full, empty;
    jane_fifo dut(.*);
    integer i, n=0, j;
    reg [7:0] model[0:3];
    reg [31:0] rng=32'h1a113c01;
    initial begin
        for (i=0;i<50000;i=i+1) begin
            rng = rng ^ (rng << 13);
            rng = rng ^ (rng >> 17);
            rng = rng ^ (rng << 5);
            {push,pop,din}=rng[9:0];
            clear=(i%503)==0;
            #1 clk=1; #1 clk=0;
            if (clear) n=0;
            else begin
                // Decide acceptance from the old size, including at 0 and 4.
                if (push && n<4) model[n]=din;
                if (pop && n>0)
                    for (j=0;j<3;j=j+1) model[j]=model[j+1];
                n=n+((push && n<4)?1:0)-((pop && n>0)?1:0);
            end
            if (empty!==(n==0) || full!==(n==4) || head!==(n==0 ? 8'd0 : model[0]))
                $fatal(1,"FIFO mismatch at edge %d",i);
        end
        $display("PASS: 50000 FIFO transitions");
        $finish;
    end
endmodule
`default_nettype wire
