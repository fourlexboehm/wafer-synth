# Offline transistor audio rendering

Run `make render-six-pilot` in `wafer-synth` for the 40 ms smoke test, then
`make render-six` for the 650 ms chord with a 250 ms attack and filtered voices.
These require a C compiler, Icarus Verilog, ngspice with KLU, uv and the shared
GF180 PDK. Transistor transient analysis can take substantial wall time.

The renderer compiles `mcu/spi_chord_demo.c`, checks its recorded transactions
against the Python protocol reference, and replays them through the actual SPI
receiver, registers and six ADSRs. Their control traces drive physical DACs,
six simultaneous MOS oscillators, transistor waveform selectors, separate
two-pole filters, VCAs and the physical `synth_common`: master bias from a
390 kΩ IREF resistor, vref-derived VCO thresholds shared by all six voices,
and the stereo mixer's line amplifiers into 10 kΩ loads. Only the completed
circuit output is resampled into a 48 kHz stereo WAV. `result.json` reports
the ripple on the shared `low`/`high` threshold lines.

Each output directory contains the command tape, RTL trace, generated SPICE
deck, ngspice log and, on success, `six_voice.wav` and `result.json`.
A running or failed analysis is not an audio result. The renderer rejects
truncated/nonfinite data, silent audio, rail violations and WAV clipping.

This is firmware transaction replay, not an MCU instruction emulator or a
live tuning bridge. No oscillator measurement is returned to firmware yet.
Supplies, the 2.5 V reference, the voices' own bias currents and digital rail
drivers are ideal fixtures.
Noise, mismatch, extracted parasitics and physical I/O drivers are not included.
The current master volume is fixed at full scale. Functional rendering settings
do not establish sub-cent pitch accuracy or audio distortion specifications.

For speed, staging derives the poly resistor model from the installed PDK,
removes its explicitly zero voltage-coefficient terms and substitutes the
fixed simulation temperature. Its terminal resistors, substrate capacitances,
temperature coefficients and geometry remain intact. MOS and MIM models remain
unchanged. `make render-poly-check` compares staged/original fast-edge RC
fixtures at 27°C and 70°C. Use `--original-poly` to bypass staging.

The default digital driver transition is 100 ns and the transient maximum step
is 1 µs. Each VCO's comparator/latch must regenerate at its thresholds: at
coarser steps the solver can hold comparator, latch and current switch at a
balance point, stalling triangles at a threshold or skipping periods. In a
two-VCO check, 8 µs stalled both oscillators (gear or trapezoidal), 4 µs and
2 µs gave errors of hundreds and ~10 cents, and 1 µs matched a 0.1 µs run to
0.1 cent. The renderer fails if any voice completes fewer than two periods
after the first quarter of the run, or if its periods vary by more than
`--max-period-cents` (default 5). The driver transition remains a simulation
fixture pending real driver design. Inspect the report before treating a WAV as a
qualified chip-performance result.
