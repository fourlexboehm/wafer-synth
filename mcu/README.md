# MCU firmware

The discrete SSI2131/SSI2144/SSI2164 board now has an initial buildable RP2354A
target in [ssi_rp2354](ssi_rp2354/README.md), including a generated UF2. It has
not been flashed or bench-tested. Both targets share voice allocation, MIDI
byte-stream parsing and startup envelope defaults from `shared/`. The SSI
backend supplies its own software envelopes, DAC refresh and frequency feedback.

`synth_firmware.cpp` is the shared application: startup patch, six-voice MIDI
allocation, note-on/off, sustain/panic, CC smoothing and optional held-note tuning.
`synth_firmware.h` exposes a C ABI so embedded C++ and the Zig software twin call
that same implementation. `synth_notes.h`, `synth_smoothing.h` and `synth_spi.h`
provide portable helpers.

The HAL supplies SPI transfer, milliseconds, short microsecond delays, optional
logging and the actual synth reference frequency. Create one firmware instance per
synth, start it, deliver MIDI events and service `synth_firmware_tick()` regularly.
Serialize all calls. The core performs no GPIO, USB, Arduino or audio DSP work.
It allocates its state once at creation and frees it at destruction.

`teensy36/src/main.cpp` only supplies the Teensy clock/reset/SPI/USB adapter;
`teensy36/src/firmware.cpp` compiles the shared source unchanged. Another MCU needs
its own HAL and MIDI transport adapter, not a rewrite of the control application.
The software twin's native HAL connects the same firmware to real Verilated SPI,
with virtual time derived from the model's reference cycles. Every cycle spent
inside SPI or a firmware delay also advances oscillator feedback and audio.

Run `make sim-mcu-firmware sim-smoothing` for native application/adapter checks.
Run `zig build render-mcu -Doptimize=ReleaseFast` from `zig-plugin/` for the live
firmware → SPI → RTL → analog-twin path. The default uses the board's
10 MHz reference; add `-Dclock-hz=2000000` for a faster model or `-Dsolo=true`
for one note. See [the twin README](../zig-plugin/README.md).

`spi_chord_demo.c` remains an offline write-only transaction fixture for the
transistor renderer; it is separate from the interactive shared application.

The initial target may be Teensy 3.6 or ESP8266. No MCU-specific types appear in
the protocol driver. Teensy 3.6 supports USB MIDI, but is discontinued; it is
suitable if already available. ESP8266 supplies HSPI for synth control, but no
native USB MIDI. Its usual development-board USB connection is a USB/UART
bridge. Use UART MIDI or an appropriate external transport for that prototype.

- [PJRC Teensy 3.6](https://www.pjrc.com/store/teensy36.html)
- [PJRC MIDI library](https://www.pjrc.com/teensy/td_libs_MIDI.html)
- [ESP8266 hardware guide](https://documentation.espressif.com/esp8266_hardware_design_guidelines_en.html)

The synth uses an accurate reference clock independently of SPI speed. The
current Teensy board supplies 10 MHz from pin 3. Its synth inputs accept the
specified ~2 V switching level, so 3.3 V or 5 V sources connect directly; no
external level-buffer ICs are used. The synth's 5 V MISO connects to Teensy pin 12
through a 1k series / 2k to ground divider. The chip runs at 5 V; the 6 V transistor
device class is not a requirement for a 6 V board supply. Lowering the chip supply
to 3.3 V would be a separate analog redesign.

For a 10 MHz synth clock, use SPI mode 0, MSB-first, up to 10 MHz. A frame is
a 4-byte header plus one or more 4-byte words (`synth_burst()`); the 8-byte
`synth_transaction()` is the one-word case. Keep CS high for at least 400 ns
between frames. MISO changes on falling SCLK, sample it on rising SCLK.
Actual hardware HALs and their clock timing still need testing.

The callback should assert CS, transfer all eight bytes, release CS, and return
false on a transport failure. Reads return data in received bytes4..7. Serialize
all register staging and commits. Use a board timer/scheduler for MIDI and
maintenance tuning; do not block MIDI for a 32-period oscillator measurement.
The full tuning procedure, freshness rules and flash-storage requirements are
in [MCU_TUNING.md](../docs/MCU_TUNING.md).

## Live envelope edits

`synth_smoothing.h` supplies nonblocking linear ramps for amp sustain, filter
sustain, signed filter-envelope amount and resonance. The default transition is 10 ms,
caller-adjustable per edit. Changes begin on the next scheduler tick, not when
the voice becomes silent. Attack/decay/release rates can be written directly;
this helper does not smooth waveform, filter mode, base cutoff or whole presets.

Initialize one `synth_smoother` per controlled field using `synth_smooth_init()`,
which reads the current value and checks host mode and live-envelope capability
bit3 (bit4 for resonance). Sustain lives in the shared envelope sets, so amp and
filter sustain smoothers take a set (0 = A, 1 = B) and also need bit5; amount
and resonance smoothers take a voice. Do not use the instance if initialization
fails. Then:

```c
/* After successful initialization for the desired voice/field: */
if (!synth_smooth_target(&smoother, new_value, SYNTH_SMOOTH_DEFAULT_MS))
    return false;
/* From the board scheduler, normally once per millisecond: */
if (!synth_smooth_tick(&smoother, &spi, elapsed_ms))
    return false;
```

The board application must own the instances and call the tick function; simply
including the header does not enable smoothing. A new target replaces the old
one and ramps from the last successfully written value. Duration zero writes
the target on the next tick. Unchanged quantized values generate no SPI traffic.
Delayed ticks advance by elapsed time, potentially taking a larger step, so
regular scheduling matters. All 16 fields (sustain for two sets, amount and
resonance for six voices) changing require at most 16 single-word writes per
tick (about 110 µs at 10 MHz including minimum CS gaps, excluding HAL overhead).

No COMMIT is issued, so smoothing never publishes unrelated staged pitch/gate
changes. Serialize it with other SPI work. Route edits to a smoothed field through
its smoother, or reinitialize after direct writes or chip reset. On a transport
failure, propagate the error; progress is retained for retry. If delivery was
uncertain, reinitialize from readback. This reduces parameter steps but does not
guarantee click-free audio or atomic preset replacement. Patch changes need not
wait for silence; software controls which fields ramp and which switch directly.

Run `make sim-smoothing` for the portable C regression.

## MCU firmware behavior (Teensy USB MIDI adapter)

`synth_firmware.cpp` owns the application behavior; `teensy36/` supplies
the Arduino main-loop scheduler, USB MIDI callbacks and hardware SPI. It exposes USB MIDI plus diagnostic USB serial.
Startup loads a triangle/low-pass patch: 12 ms attack, 80 ms decay, amp sustain
3071/4095, 120 ms release, cutoff code 650 and zero resonance. All voices use
envelope set A. MIDI channel 1 supports notes and these CCs:

| CC | Control | Mapping |
|---|---|---|
| 70 | Amp sustain (set A) | 0–127 maps to 0–4095 |
| 71 | Resonance (all six voices) | 0–127 maps to 0–4095 |
| 20 | Filter sustain (set A) | 0–127 maps to 0–4095 |
| 21 | Filter-envelope amount (all six voices) | 0 = -4096, 64 = 0, 127 = 4095 |
| 22 | Smoothing time for subsequent edits | 0–127 ms; boot default 10 ms |
| 23 | Held-note tuning | 0–63 off (default), 64–127 on |
| 64 | Sustain pedal | 0–63 up, 64–127 down |
| 120 | All sound off | Immediate envelope mute, clears sustain |
| 123 | All notes off | Releases keys; sustain pedal still applies |

Note-on/off plays up to six notes with nominal triangle MIDI range 24–120.
Out-of-range notes and other channels are ignored. Velocity zero is note-off;
nonzero velocity currently selects the same amplitude because the register map
has no independent per-voice velocity gain. Repeated pitches allocate separate
voices, with FIFO note-off matching. Allocation prefers unused voices, then oldest
release tails, then steals the oldest sounding voice. A gate-low commit before
new pitch/gate publication retriggers the envelope. Release tails continue until
reused; stolen note-off messages do not release a different replacement pitch.
Pitch bend, presets and USB keyboard host input are not implemented.

CC23 enables nonblocking tuning of held notes. It measures the VCO over 32 periods,
accepts only valid matching-phase responses, bounds corrections to 64 codes,
brackets crossed targets, and requires two fresh readings within 0.5 cent before
caching the raw code per voice/note in RAM. Notes sound immediately from a nominal
or cached guess; opt-in corrections can be audible. Tuning stops on note release,
voice reuse, feedback timeout, 3.5 s request deadline, exhausted range/resolution
or 32 attempts. Unreachable notes are reported on USB serial; no accuracy claim
is made for them. No octave trim/search or flash calibration storage is implemented.
Use this mode to characterize held notes before implementing factory calibration.

Do not connect a second SPI master while this firmware owns staging/COMMIT.

Wiring (see [pcb/README.md](../pcb/README.md)): SPI0 pin 11 MOSI, pin 13 SCLK
and pin 10 CS connect directly to the synth; its 5 V pads switch at about
1.45 V, so 3.3 V logic drives them. The synth's MISO swings to 5 V and the
Teensy 3.6 is not 5 V tolerant: feed pin 12 through a 1 kΩ / 2 kΩ divider.
Pin 3 supplies the synth's 10 MHz clock (FTM1 PWM, F_BUS / 6 at the default
180 MHz CPU clock; the build fails if F_BUS is not a multiple of 10 MHz) and
pin 9 drives RST_N. Startup holds reset low while the clock starts, then
releases it. SPI runs at 5 MHz, mode 0, with at least 1 µs CS-high between
frames. The built-in LED shares SCLK and is not used as a status indicator.

The loop services ramps every elapsed millisecond, polls at most one tuning
voice per loop and bounds MIDI input work; SPI and MIDI callbacks execute only
in the main loop, never an interrupt.
CCs retarget from the last written value; duplicate targets do not restart
ramps. A zero duration applies on the next service tick. CC22 does not alter
ramps already in progress. Seven-bit CC input still limits target resolution;
smoothing adds intermediate SPI values, not extra MIDI resolution.

Startup reads the protocol ID, controller mode and capabilities, mutes gates,
loads the patch, selects set A and initializes smoothing from that patch.
Raw pitch, measurement, filter envelopes, live control and shared envelope
capabilities (bits 0–5) are required.
Failed initialization is reported on USB serial (115200 baud
in the monitor) and retried once per second. Envelope CCs received while
uninitialized are reported and dropped, not queued. SPI has no hardware
acknowledgement: a disconnected chip after successful initialization may go
undetected. Restarting the Teensy also resets the synth; after directly
changing the synth, restart the Teensy to resynchronize the smoothers. USB serial need not be open for MIDI operation.

Build/upload with PlatformIO:

```sh
pio run -d mcu/teensy36
pio run -d mcu/teensy36 -t upload
```

These commands Run from the repository root. The upload command is for an attached
Teensy; use its program button if requested. `make sim-mcu-firmware` runs the
shared firmware and Teensy adapter against native USB, SPI and clock mocks.
`sim-teensy-midi` is retained as a compatibility alias. It does not establish
physical SPI timing, electrical compatibility or audio quality.

The offline renderer compiles the C chord example, compares its transactions
against the protocol reference, feeds them through the actual RTL SPI receiver,
and drives six simultaneous transistor-level analog voices. It is an offline
firmware transaction replay, not an MCU instruction emulator or a closed-loop
interactive firmware bridge. A future shared-ngspice/RTL adapter would implement
the same transport callback while advancing circuit time and returning real
measurement responses.
