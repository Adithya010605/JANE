read_liberty typ.lib
read_liberty 256.lib
read_liberty 1024.lib
read_verilog board.v
link_design tt_um_jane
create_clock -name core -period 16.666 [get_ports clk]
set_input_delay 2 -clock core [get_ports {ui_in* uio_in* rst_n ena}]
set_output_delay 2 -clock core [all_outputs]
check_setup -verbose
report_checks -path_delay max -digits 3
report_checks -path_delay min -digits 3
report_tns
report_wns
