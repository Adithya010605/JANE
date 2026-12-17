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
