# zwafersynth — Zig software twin of the wafer-synth voice chip

Realtime-validated copy of the circuit schematic for pre-tapeout sound checks.
Same digital sources as the chip (Verilated `src/*.sv`), same MCU application
(`mcu/synth_firmware.cpp`, including note allocation, CC ramps and tuning), twin analog voice modeled on
`analog/voice/synth_voice.spice` + `synth_common.spice` (render core:
four-pole OTA ladder, wave selector, sublinear VCA, dual-mono mixer).

## Layout

- `rtl/` — Verilator wrapper around `composed_control` (same `.sv`, ClockHz
  is an elaboration parameter only; ADSR tick stays 10µs, SPI scales
  proportionally, tuning math divides by `clock_hz` so Hz is unchanged).
  Realtime model runs `CLOCK_HZ=2000000`; offline conformance uses
  `CLOCK_HZ=10000000`.
- `src/spi.zig` — Zig port of `host/spi_patch.py` frame helpers (protocol v5:
  shared envelope sets on page 2, voice-set mask, live timbre).
- `src/tuning.zig` — Zig port of `host/tuning.py` (nominal pitch, measurement
  decode, correction, protocol gate: `0x57530500` / caps / host).
- `src/envelope.zig` — Zig port of `src/voice_adsr.sv` (12-voice amp+filter EG,
  same algorithm and 10µs tick). Filter levels stay inside
  `composed_control`, so the renderer runs this twin from page-2 rates + gate.
- `src/voice.zig` — twin analog voice (VCO → wave blend → 4-pole ladder → VCA
  → mix), modeled on `synth_voice.spice` / `synth_common.spice` with the
  `voice_filter` ladder (bass-compensated, saturating resonance),
  `wave_selector` and one-hot LP/BP/HP tap mux.
- `src/render.zig` — shared MCU firmware render/integration check. MIDI events
  enter the C ABI, the native HAL sends its actual SPI frames to the Verilated
  receiver, and the twin reads live pitch, waveform, cutoff and amp-envelope
  outputs. Filter modulation comes from the RTL, without a second envelope copy.
- `mcu/synth_firmware.cpp` — the same application compiled for both the twin and
  embedded adapters; no Zig port of note/CC/tuning application behavior.
- `rtl/zw_rtl.cpp` — native HAL and cycle callback. Firmware virtual time, SPI,
  short delays, oscillator feedback and audio share one reference-cycle timeline.
- `src/envelope.zig`, `src/spi.zig`, `src/tuning.zig` — retained helper/conformance
  tests; the MCU render does not use them to duplicate application behavior.

This is native execution of the MCU application with a simulated HAL, not an
emulator of Teensy CPU instructions, USB traffic, ISR latency or physical GPIO.
The analog twin still uses nominal code-to-Hz/Q curves and a functional ladder/VCA;
sharing firmware does not validate transistor mismatch, supply noise or parasitics.
Comparator feedback advances at the RTL clock rate, while audio is sampled at
48 kHz. Pitch changes enter that feedback model at audio-sample boundaries.

## Register map (current)

Page 0: cutoff 8–13 (staged), gate 16, volume 17, live timbre 68/69 per voice
(waveform+mode / resonance), staged raw pitch + measurement control 70/71,
measurement snapshot 176–181, protocol 240 (`0x57530500`), controller 241,
generation 242, capabilities 243 (`7 | 0x38`). Page 1: signed filter amounts
(`0x100+8*v+4`, live). Page 2: shared envelope sets (`0x200+8*s`, amp 0–3 +
filter 4–7, live) and voice-set mask `0x210`. `vcf_cv` is already modulated
(base + amount*filter_level/4096, clamped); the damping DAC takes resonance
scaled by that modulated cutoff, so the resonance code is a cutoff-independent
current ratio (3.5 * code/4096). Envelope writes are live (cap bit3), timbre live (bit4),
sets shared (bit5).

## Phase 0 result (2026-10-06, M4 Pro, Verilator 5.052, protocol 0x57530500)

Full-rate 10MHz stepping: ~3.4M clocks/s, need 10M/s → misses 128-sample budget
(8.1ms vs 2.67ms). Realtime model at 2MHz needs 2M/s, measured 3.22M/s → fits
with ~1.6x margin. ADSR engine requires `CLOCK_HZ >= 1.2MHz` (12 envelopes ×
100kHz tick), so 2MHz is the round sweet spot. Same logic, different `CLOCK_HZ`
— both supported by the RTL generics. Wrapper check passes: envelope-set +
voice-sets staging, single-word frames, burst write-commit (cmd 4),
waveform+HPF mode readback, raw pitch, measurement via SPI (valid, phase 1,
~446Hz on crude 440Hz stimulus), protocol/caps/host/generation readback.

## Build and listen

Requires Zig 0.17.0 and Verilator (see `build.zig.zon`). From `zig-plugin/`:

```sh
zig build                       # unit tests
zig build render-mcu -Doptimize=ReleaseFast
zig build render-mcu -Doptimize=ReleaseFast -Dsolo=true
zig build render-mcu -Doptimize=ReleaseFast -Dclock-hz=2000000
```

`render` remains an alias for the MCU render. The build automatically generates
and links the RTL library and shared firmware; a separate `build_lib.sh` invocation
is unnecessary. Output is `mcu_six_voice.wav` or `mcu_solo.wav` in this directory.
The default render uses the board's 10 MHz reference; 2 MHz remains available
for faster exploratory runs. The clock option is passed to both RTL elaboration
and the firmware HAL; the
wrapper rejects a reference-rate mismatch.

The four-second demo plays six triangle notes, holds them with sustain, releases
them, plays them again with live CC edits and opt-in tuning, then releases to
silence. Assertions check MIDI gate behavior, live per-voice tuning-cache completion,
finite nonzero audio and the quiet release tail. After the recorded demo, it also
checks seven-note voice stealing and panic against actual RTL gates/envelopes.
The solo option exercises one C4 note instead of the six-note chord.

The exact Teensy application tests remain available from the repository root:

```sh
make sim-mcu-firmware sim-smoothing
pio run -d mcu/teensy36
```

Board layout is the next phase after this shared-firmware/twin behavior is accepted.
The current board files remain a hookup concept.

## Standalone wrapper check

From the repository root:

```sh
verilator --cc --exe --build --top-module composed_control -Mdir /tmp/zw_obj \
  zig-plugin/rtl/bench.cpp zig-plugin/rtl/zw_rtl.cpp mcu/synth_firmware.cpp \
  src/composed_control.sv src/spi_control.sv src/voice_registers.sv \
  src/voice_tuning.sv src/osc_measure.sv src/voice_adsr.sv \
  -GCLOCK_HZ=2000000 -O3 \
  -CFLAGS "-O3 -DZW_CLOCK_HZ=2000000 -I$PWD/zig-plugin/rtl -I$PWD/mcu" \
  -Wno-DECLFILENAME -Wno-UNUSEDPARAM -Wno-UNUSEDSIGNAL -Wno-SYNCASYNCNET \
  && /tmp/zw_obj/Vcomposed_control
```
