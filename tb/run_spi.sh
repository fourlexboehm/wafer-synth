#!/bin/sh
set -eu
cd "$(dirname "$0")"
SPI_TEST_DIR=$(mktemp -d)
trap 'rm -rf "$SPI_TEST_DIR"' EXIT HUP INT TERM
# No CPU, MIDI or firmware sources: host variant must elaborate independently.
iverilog -g2012 -s spi_tb -o "$SPI_TEST_DIR/spi.vvp" \
  ../src/chip_core.sv ../src/composed_control.sv ../src/spi_control.sv \
  ../src/voice_registers.sv ../src/voice_tuning.sv ../src/osc_measure.sv ../src/voice_adsr.sv voice6_analog_model.sv spi_tb.sv
vvp "$SPI_TEST_DIR/spi.vvp"
