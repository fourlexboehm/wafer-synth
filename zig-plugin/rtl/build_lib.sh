#!/bin/sh
# Build the Verilated digital static lib for the Zig renderer.
# Usage: sh rtl/build_lib.sh   (run from zig-plugin/)
set -eu
cd "$(dirname "$0")/.."

INC="${VERILATOR_INC:-$(verilator-config --includedir 2>/dev/null || echo /opt/homebrew/Cellar/verilator/5.052/share/verilator/include)}"
CLOCK_HZ="${CLOCK_HZ:-2000000}"

mkdir -p build/gen/rtl build/lib
verilator --cc --top-module composed_control -Mdir build/gen/rtl \
  -GCLOCK_HZ="$CLOCK_HZ" -O3 \
  -Wno-DECLFILENAME -Wno-UNUSEDPARAM -Wno-UNUSEDSIGNAL -Wno-SYNCASYNCNET \
  ../src/composed_control.sv ../src/spi_control.sv ../src/voice_registers.sv \
  ../src/voice_tuning.sv ../src/osc_measure.sv ../src/voice_adsr.sv

CXX="${CXX:-c++}"
"$CXX" -O3 -std=c++17 -DZW_CLOCK_HZ="$CLOCK_HZ" -I../mcu -Ibuild/gen/rtl -Irtl -I"$INC" -c rtl/zw_rtl.cpp -o build/gen/zw_rtl.o
"$CXX" -O3 -std=c++17 -I../mcu -c ../mcu/synth_firmware.cpp -o build/gen/synth_firmware.o
for f in build/gen/rtl/*.cpp; do
  "$CXX" -O3 -std=c++17 -Ibuild/gen/rtl -I"$INC" -c "$f" -o "build/gen/$(basename "$f" .cpp).o"
done
"$CXX" -O3 -std=c++17 -I"$INC" -c "$INC/verilated.cpp" -o build/gen/verilated.o
"$CXX" -O3 -std=c++17 -I"$INC" -c "$INC/verilated_threads.cpp" -o build/gen/verilated_threads.o
ar rcs build/lib/libzwrtl.a build/gen/*.o
echo "built build/lib/libzwrtl.a (CLOCK_HZ=$CLOCK_HZ)"
