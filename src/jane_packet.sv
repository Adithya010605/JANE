`default_nettype none
// One burst at a time. Configuration remains stable until busy falls.
// Synchronous RAM holds its output while the source queue applies backpressure.
module jane_packet (
    input wire clk, rst_n, abort_i, start, capture,
    input wire [11:0] size,
    input wire stopped, fault, tx_full, rx_empty,
    input wire [7:0] rx_head,
    output wire tx_push, rx_pop,
    output wire [7:0] tx_byte,
    output wire mem_en, mem_we,
    output wire [9:0] mem_addr,
    output wire [15:0] mem_din,
    input wire [15:0] mem_dout,
    output reg busy, done, short_transfer,
    output reg [11:0] count
);
    reg fetched;
    reg [7:0] low_byte;
    wire last = count + 12'd1 == size;
    wire active = busy && rst_n && !abort_i && !fault;
    wire request = active && !capture && !stopped && !fetched;
    assign tx_push = active && !capture && !stopped && fetched && !tx_full;
    assign tx_byte = count[0] ? mem_dout[15:8] : mem_dout[7:0];
    assign rx_pop = active && capture && !rx_empty;
    assign mem_addr = count[10:1];
    assign mem_we = rx_pop && (count[0] || last);
    assign mem_en = request || mem_we;
    assign mem_din = count[0] ? {rx_head,low_byte} : {8'd0,rx_head};

    always @(posedge clk) begin
        if (!rst_n || abort_i || start) begin
            busy <= rst_n && !abort_i && start && size != 0;
            done <= 0;
            short_transfer <= 0;
            count <= 0;
            fetched <= 0;
            low_byte <= 0;
        end else if (busy) begin
            if (fault || (stopped && (!capture || rx_empty))) begin
                busy <= 0;
                short_transfer <= 1;
            end else if (request) begin
                fetched <= 1;
            end else if (tx_push || rx_pop) begin
                if (count[0]) fetched <= 0;
                if (rx_pop && !count[0]) low_byte <= rx_head;
                count <= count + 12'd1;
                if (last) begin
                    busy <= 0;
                    done <= 1;
                end
            end
        end
    end
endmodule
`default_nettype wire
