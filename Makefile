.PHONY: verify models experiments verify-staged
verify: models experiments

models:
	python3 -B -m unittest discover -s experiments/isa -v
	python3 -B experiments/isa/check.py
	python3 -B experiments/isa/stress.py
	python3 -B experiments/schedules.py

experiments:
	verilator --lint-only -Wall experiments/feedback.sv
	verilator --lint-only -Wall experiments/word_store.sv
	yosys -q experiments/prove_feedback.ys
	bash -n experiments/map_store.sh
	bash -n experiments/map_feedback.sh

verify-staged:
	./scripts/verify-staged

RTL := src/jane_decode.sv src/jane_execute.sv

.PHONY: rtl
verify: rtl
rtl:
	mkdir -p build
	verilator --lint-only -Wall --top-module jane_execute $(RTL)
	yosys -q -p 'read_verilog -sv $(RTL); synth -top jane_execute; check -assert'
	yosys -q formal/execute.ys
	iverilog -g2012 -Wall -s execute_tb -o build/execute $(RTL) test/execute_tb.sv
	PYTHONPATH=experiments/isa python3 -B test/vectors.py > build/execute.vec
	vvp build/execute

.PHONY: core
verify: core
core:
	mkdir -p build
	verilator --lint-only -Wall --top-module jane_core $(RTL) src/jane_pair.sv src/jane_core.sv
	yosys -q -p 'read_verilog -sv $(RTL) src/jane_pair.sv src/jane_core.sv; synth -top jane_core; check -assert'
	iverilog -g2012 -Wall -s core_tb -o build/core $(RTL) src/jane_pair.sv src/jane_core.sv test/core_tb.sv
	PYTHONPATH=experiments/isa python3 -B test/core_vectors.py > build/core.vec
	vvp build/core

SYSTEM := $(RTL) src/jane_pair.sv src/jane_core.sv src/jane_fifo.sv src/jane_packet.sv src/jane_sram.sv src/jane_system.sv
IHP_MODELS ?= $(CURDIR)/build/ihp
IHP_RAM := $(addprefix $(IHP_MODELS)/RM_IHPSG13_1P_,256x16_c2_bm_bist.v 1024x16_c2_bm_bist.v)
.PHONY: memory images ihp
verify: memory

images:
	mkdir -p build
	PYTHONPATH=experiments/isa python3 -B test/system_images.py

memory: images
	verilator --lint-only -Wall --top-module jane_system $(SYSTEM)
	yosys -q -p 'read_verilog -sv $(SYSTEM); hierarchy -check -top jane_system; proc; memory -nomap; check -assert'
	iverilog -g2012 -Wall -s fifo_tb -o build/fifo src/jane_fifo.sv test/fifo_tb.sv
	vvp -N build/fifo
	iverilog -g2012 -s system_tb -o build/system $(SYSTEM) test/system_tb.sv
	vvp -N build/system

ihp: images host-image
	./scripts/ihp-models "$(IHP_MODELS)"
	iverilog -g2012 -DJANE_IHP -DFUNCTIONAL -DSIM -s system_tb -o build/system-ihp $(SYSTEM) test/system_tb.sv $(IHP_RAM) $(IHP_MODELS)/RM_IHPSG13_1P_core_behavioral_bm_bist.v
	vvp -N build/system-ihp
	yosys -q -p 'read_verilog -lib -DSYNTHESIS -DFUNCTIONAL -DSIM $(IHP_RAM); read_verilog -sv -DJANE_IHP $(SYSTEM); synth -top jane_system; check -assert'
	iverilog -g2012 -DJANE_IHP -DFUNCTIONAL -DSIM -s host_tb -o build/host-ihp $(BOARD) test/host_tb.sv $(IHP_RAM) $(IHP_MODELS)/RM_IHPSG13_1P_core_behavioral_bm_bist.v
	vvp -N build/host-ihp

BOARD := $(SYSTEM) src/jane_host.sv src/tt_um_jane.sv
.PHONY: host
verify: host
.PHONY: host-image
host-image:
	mkdir -p build
	PYTHONPATH=experiments/isa:host python3 -B test/host_image.py

host: host-image
	verilator --lint-only -Wall --top-module tt_um_jane $(BOARD)
	iverilog -g2012 -s host_tb -o build/host $(BOARD) test/host_tb.sv
	vvp -N build/host
	yosys -q -p 'read_verilog -sv $(BOARD); hierarchy -check -top tt_um_jane; proc; memory -nomap; check -assert'

.PHONY: layout-check
verify: layout-check
layout-check:
	python3 -B scripts/check-layout.py

.PHONY: compare-schedules
verify: compare-schedules
compare-schedules:
	PYTHONPATH=experiments/isa python3 -B test/compare_schedules.py
