#!/bin/sh
set -eu
cd "$(dirname "$0")"
ADSR_TEST_DIR=$(mktemp -d)
trap 'rm -rf "$ADSR_TEST_DIR"' EXIT HUP INT TERM
iverilog -g2012 -s adsr_tb -o "$ADSR_TEST_DIR/sim.vvp" ../src/voice_adsr.sv adsr_tb.sv
vvp "$ADSR_TEST_DIR/sim.vvp"
