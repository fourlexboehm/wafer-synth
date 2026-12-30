# SSI Eurorack RP2354A firmware

Initial buildable prototype firmware for the current Eurorack PCB. Uses Pico SDK
**2.3.1**, RP2350 ARM Secure, 2 MiB in-package flash, 12 MHz crystal and 125 MHz
system clock. Internal core regulator HIZ is set before SDK clock initialization
for the PCB's external 1.1 V supply. This build has not been flashed or bench-tested.

## Shared with the silicon target

- `../shared/voice_allocator.h`: six-voice allocation, stealing, retrigger gates,
  sustain and stolen-note note-off handling. The old `synth_notes.h` is now a
  silicon SPI adapter around that same policy. Legacy C ABI/storage retained.
- `../shared/midi_stream.h`: running-status/realtime/SysEx-safe byte parser,
  available to the silicon firmware through `synth_firmware_midi_byte()`.
- `../shared/patch_defaults.h`: common startup envelope values.

Software envelopes, exponential SSI pitch calibration and DAC refresh are
specific to this backend. The silicon target continues to use its hardware
ADSR engines and chip register protocol. Existing silicon firmware tests pass.

## Implemented

- USB MIDI and isolated UART MIDI (31250 baud), channel 1; separate parsers per
  transport. Notes, sustain, all-notes-off and panic.
- 24 held controls refreshed on core 1 at nominal 2 kHz, all mux banks disabled
  before DAC/address changes, 6 µs guard and acquisition through 20 µs per slot.
  The tested 24-channel order matches the board's three eight-way muxes.
- DAC80501 configured for **0–2.5 V** (GAIN register 0), SPI mode 1, 24-bit writes.
  Two 595 waveform registers use mode 0; latch updates occur between frames
  with every mux disabled. Changes add a short blank interval before the frame.
- Twelve software envelopes, logarithmic SSI2164 amplitude control, velocity,
  cutoff envelope and triangle cutoff LFO. Published frames are protected by a
  nonblocking read-side lock so DAC refresh never waits on the UI core.
- Six independent PIO period counters. Boot stays muted while measuring two
  pitch codes on all voices, fitting per-voice exponential slope and offset.
  Feedback timeout/invalid fit leaves audio muted. Held-note frequency correction
  uses fresh measurements after a settling delay.
- 16-pot scanner with filtering and movement threshold. Pots take control after
  movement, preserving defaults/MIDI until touched. Front SHIFT currently acts
  as panic; no shift-menu UI is implemented.
- Rack-powered USB attaches only when active-low GPIO24 indicates host VBUS;
  detaches/panics on loss. Refresh deadline or UI-heartbeat failure mutes audio;
  a refresh-core fault requires resetting the board.

| Pot | Function | Pot | Function |
|---|---|---|---|
| RV1 | Triangle/saw/pulse | RV9 | Filter attack |
| RV2 | Cutoff | RV10 | Filter decay |
| RV3 | Resonance | RV11 | Filter sustain |
| RV4 | Filter envelope amount | RV12 | Filter release |
| RV5 | Amp attack | RV13 | LFO rate |
| RV6 | Amp decay | RV14 | Cutoff LFO depth |
| RV7 | Amp sustain | RV15 | Velocity amount |
| RV8 | Amp release | RV16 | Volume |

MIDI CCs: 7 volume, 20 filter sustain, 21 signed filter-envelope amount,
23 held-note correction enable, 64 sustain, 70 amp sustain, 71 resonance,
72 release, 73 attack, 74 cutoff, 75 decay, 76 waveform. CC119=127 restarts
muted calibration; CC120 panic; CC123 all-notes-off. Pitch bend, aftertouch,
preset saving and calibration persistence are not implemented. Calibration is
RAM-only and repeated at boot; out-of-range notes are ignored, never clamped.
USB uses TinyUSB example VID/PID for local prototype development.

## Build and checks

Initialize `lib/tinyusb` in Pico SDK 2.3.1, then from the repository root:

```
PICO_SDK_PATH=/path/to/pico-sdk cmake -S mcu/ssi_rp2354 \
  -B build/ssi_rp2354 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/ssi_rp2354
make -C wafer-synth sim-ssi-firmware sim-ssi-pio sim-mcu-firmware sim-smoothing
```

An Arm GNU toolchain with newlib is required. This host used
`-DPICO_TOOLCHAIN_PATH=/opt/homebrew/opt/arm-gcc-bin` (GCC 10.3.1).
Build outputs are `build/ssi_rp2354/ssi_synth.{uf2,elf,bin}`.
They are generated artifacts, not committed firmware binaries.

Native tests cover the actual shared allocator/parser, refresh bank sequencing
and overrun behavior, calibration math, envelopes and panic. The PIO instruction
check verifies period counting across frequency/duty combinations. Cross-build
and UF2 inspection establish compilation/target format, not board operation.

Next validation is SWD/BOOTSEL bring-up, voltage and current checks, logic-analyzer
verification of slot timing/settling, actual feedback calibration, MIDI/USB/pots,
and measured six-voice tuning/noise/clicks. Analog SPICE results remain scoped
as documented in `../../analog/discrete_ssi/README.md`.
