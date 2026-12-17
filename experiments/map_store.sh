#!/usr/bin/env bash
# Run from repository root. Requires Yosys with ABC and a local Liberty file.
set -euo pipefail
lib=$(realpath "${1:?provide a CMOS5L Liberty file}")
rtl=$(realpath experiments/word_store.sv)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
for aw in 5 6 7 8; do
    echo "$((1 << aw)) x 16"
    yosys -p "
        read_verilog -sv \"$rtl\"
        chparam -set AW $aw word_store
        synth -top word_store -noabc
        dfflibmap -liberty \"$lib\"
        abc -liberty \"$lib\"
        clean
        stat -liberty \"$lib\"
    " | awk '/Executing DFFLIBMAP/{p=1} p && / cells$|Chip area|unknown area/{print}'
done
