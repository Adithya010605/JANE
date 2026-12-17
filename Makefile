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
	verilator --lint-only -Wall --top-module jane_core $(RTL) src/jane_core.sv
	yosys -q -p 'read_verilog -sv $(RTL) src/jane_core.sv; synth -top jane_core; check -assert'
	iverilog -g2012 -Wall -s core_tb -o build/core $(RTL) src/jane_core.sv test/core_tb.sv
	PYTHONPATH=experiments/isa python3 -B test/core_vectors.py > build/core.vec
	vvp build/core
