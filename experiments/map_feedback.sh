#!/usr/bin/env bash
# Run from repository root. Requires Yosys with ABC and a local Liberty file.
set -euo pipefail
lib=$(realpath "${1:?provide a CMOS5L Liberty file}")
rtl=$(realpath experiments/feedback.sv)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
for aw in 8 16 32 64; do
    echo "$aw bits"
    yosys -p "
        read_verilog -sv \"$rtl\"
        chparam -set W $aw feedback
        synth -top feedback -noabc
        dfflibmap -liberty \"$lib\"
        abc -liberty \"$lib\"
        clean
        stat -liberty \"$lib\"
    " | awk '/Executing DFFLIBMAP/{p=1} p && / cells$|Chip area|unknown area/{print}'
done
