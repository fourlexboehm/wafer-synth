#!/bin/sh
set -eu
cd "$(dirname "$0")"
MEASURE_TEST_DIR=$(mktemp -d)
trap 'rm -rf "$MEASURE_TEST_DIR"' EXIT HUP INT TERM
iverilog -g2012 -s osc_measure_tb -o "$MEASURE_TEST_DIR/sim.vvp" ../src/osc_measure.sv osc_measure_tb.sv
vvp "$MEASURE_TEST_DIR/sim.vvp"
