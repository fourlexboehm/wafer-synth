# External MCU software and SPI tuning specification

The default CPU-free host-control design. The external MCU owns
MIDI, patch interpretation, pitch-to-DAC mapping, tuning calculations, scheduling
and persistent calibration. On-chip digital logic owns atomic registers,
ADSR timing and one oscillator period counter shared by the six voices. No ADC, temperature sensor or
on-chip CPU is needed for oscillator frequency correction.

The RTL and SPI regressions implement this interface. `voice6_analog.sv` connects
the complete generated voice/common macros, their physical DAC controls and
oscillator feedback. The macro layouts have local foundry DRC/LVS passes; their
Verilog blackbox views represent real hard macros during digital implementation.
The digital smoke model is not a physical frequency model. Reference arithmetic is in `host/tuning.py`.

## Clock and analog requirements

Supply the synth's existing clock input from a stable reference. Firmware must
know the actual reference rate, nominally 10 MHz. SPI timing is not the tuning
reference; MCU execution speed and interrupt latency do not affect the counter.
An MCU clock output, or a shared board oscillator, can supply the reference.
Budget total reference error including temperature, initial tolerance, loading
and aging; 50 ppm contributes approximately 0.087 cent. A calibrated clock rate
can be stored in board configuration. Do not infer accuracy from clock speed.

Each analog VCO must run while its audio gate/VCA is muted. Route the internal
comparator/latch square wave to the digital counter through appropriate logic
level conversion. It must provide clean edges and sufficiently long high/low
intervals for the two-stage synchronizer. This is six internal nets, not six
external pads. The real macro consumes coarse/fine pitch controls directly.

Firmware must write raw pitch before opening a gate. With raw override disabled,
physical coarse/fine outputs are zero. There are no other pitch registers.

## Transport and discovery

SPI mode 0, MSB first; CS encloses a header and one or more data words:

```
command[7:0] | register[7:0] | page[7:0] | zero[7:0] | data[31:0] | data[31:0] ...
```

Commands: READ=0x01, STAGE_WRITE=0x02, COMMIT=0x03, STAGE_WRITE_COMMIT=0x04.
Words address consecutive registers. READ returns a 32-bit snapshot per word.
COMMIT must use register=0, page=0 and one zero word. Malformed frames are
ignored; a trailing partial word is discarded. SCLK <= reference clock (10 MHz).
CS high >= four reference cycles between frames. The tuning procedure below uses
single-word frames.

Read 0xf0: protocol identifier must be 0x57530500. Read 0xf3: capability bit0
means raw pitch, bit1 means measurement, bit2 means filter envelope.
Bit3 means envelope parameters and the per-voice filter amount (page 1)
update on WRITE without COMMIT. Bit5 means the envelope parameters are two
shared sets on page 2 (0x200 + 8*set, amp offsets 0–3, filter 4–7) with a
voice-to-set mask at 0x210; extended offsets 0–3 are unmapped.
Pitch and measurement requests still stage and commit together. Envelope
patch edits are not atomic; smooth live numeric edits when jumps matter.
Bit4 means waveform/filter mode (extended offset 4) and resonance (offset 5)
also update without COMMIT. Mode switches are immediate; the MCU can ramp
resonance. Raw pitch and measurement requests retain their atomic behavior.
Read 0xf1 and require controller=1 before host tuning; read 0xf2 for
successful host commit generation.
Register indices are not byte addresses. There is no automatic persistence.

## Per-voice commands

For voice `v` in 0..5, extended staged base is decimal `64 + 8*v` (`0x40 + 8*v`), active readback
base is decimal `128 + 8*v` (`0x80 + 8*v`). Decimal
8..13 are cutoff, 16 gate and 17 volume. Register indices are decimal register
numbers; hex is the on-wire address byte.

| Offset / index | Width | Meaning |
|---|---|---|
| extended +6 (decimal `70 + 8*v`) | 16 bits | bit15 raw override enable; bits14:12 octave 0..7; bits11:0 fine DAC 0..4095; reset 0 |
| extended +7 (decimal `71 + 8*v`) | 2 bits | bit0 counter enable; bit1 request phase; reset 0 |
| decimal `176 + v` (`0xb0 + v`) | 32 bits, read only | held measurement snapshot |

Upper write bits are discarded. A raw pitch word is `0x8000 | octave<<12 | fine`.
For example, A4 experimental octave3/fine2768 is 0xbad0; this is a characterized
example, not a universal factory tuning constant.

Example voice0 request at octave3/fine2769, request phase1:

```
024600000000bad1   STAGE raw pitch
0247000000000003   STAGE counter enabled, phase1
0300000000000000   COMMIT
01b0000000000000   READ measurement (last four received bytes)
```

Stage raw pitch and counter control, then COMMIT. Settings apply atomically
across all voices. Changes to effective coarse/fine codes invalidate that
voice's result, as do enabling the counter and toggling request phase. Other
voices keep their completed results. ADSR-only commits do not restart counters.
Counter disable clears validity and ticks. Gates do not disable the counter.

One counter serves all voices: open requests queue, and the lowest-numbered
pending voice is measured next (its own 1 ms settle, then 32 periods). A queued
voice reads BUSY until its turn, so requesting all six at once takes the sum of
their measurement times. The firmware deadline below applies per voice from
the start of its turn; for a batch, scale it by the queue length or request
voices one at a time.

Toggle request phase on **every fresh request**, even for unchanged pitch.
Read the active control field or retain its phase in the sole register owner;
use the opposite phase in the new staged request. Serialize all staging and
commits, including patch edits: COMMIT also publishes unrelated staged writes.
Only one request per voice may be outstanding. Do not issue two toggles before
consuming a result; a single phase bit is not a queued request identifier.

## Measurement response

| Bits | Meaning |
|---|---|
| 31 | VALID: measurement complete and held |
| 30 | TIMEOUT: no feedback or counter overflow |
| 29 | BUSY: enabled and neither complete nor timed out |
| 28 | request phase reflected by this response |
| 27:24 | completion sequence modulo16, diagnostic only |
| 23:0 | reference-clock ticks over exactly 32 oscillator periods |

A new measurement waits 1 ms (CLOCK_HZ/1000 reference cycles), then captures
33 rising edges: first edge starts timing, 32 subsequent periods complete it.
The result is held until a new request, pitch change, disable or reset. READ
captures all fields atomically. Sequence wraps and is not a freshness guarantee.

Accept only the requested phase, VALID=1, TIMEOUT=0, BUSY=0 and nonzero ticks.
Then `frequency_hz = 32 * reference_clock_hz / ticks`. After a new request,
old VALID must not be used while the requested phase is absent. Timeout has
priority over validity; never tune from a failed or partially measured result.

The 24-bit counter permits at most 16,777,215 ticks per wait/measurement segment
(about 1.678 s at 10 MHz); timeout is latched until a fresh request. Firmware
should impose a 3.5 s deadline per measurement and report a fault instead of looping
forever. A4 measurement takes approximately 74 ms including settling and phase
wait. At MIDI24 it takes up to about 1.01 s. At MIDI120 the 32-period count is
about 38,223 ticks: one tick is about 26 ppm or 0.045 cent. Synchronizer edge
quantization and oscillator jitter add uncertainty; average fresh measurements
when necessary. These are counter budgets, not measured analog jitter specs.

## MCU tuning procedure

1. Discover capabilities, establish the reference rate and disable audio gates
   during initial calibration. Reset invalidates outstanding measurements.
2. Load a per-voice/coarse-range calibration guess from MCU flash. Factory
   guesses use the nominal current law; actual chips require measurement.
3. Stage raw pitch plus a toggled request phase, COMMIT, and poll 0xb0+v until
   a valid matching response or deadline. Service MIDI/other voices meanwhile.
4. Calculate error `1200*log2(measured_hz/target_hz)`. For the first estimate,
   `fine_new = round((4096+fine)*target_hz/measured_hz - 4096)`. Limit each muted
   coarse correction to 64 fine codes, then request and measure again. This
   assumes a nominal linear fine-current DAC; it is not a calibrated transfer.
5. Near the target, use measured local slope or a monotonic bracketing search.
   Compare the two neighboring reachable codes and choose the smaller absolute
   error. Do not toggle continuously between them. Require repeated fresh
   measurements before declaring tuned; target residual <=0.5 cent to leave
   headroom for clock/measurement error. If neither code meets the budget,
   report insufficient resolution or nonlinear/noisy behavior.
6. If fine range is exhausted, try a *measured* adjacent octave mapping or flag
   required base-current trim. Do not wrap codes blindly or clip and declare
   success. In particular the current prototype's lowest current still limits
   the low-note range. No full MIDI24..120 precision guarantee exists yet.
7. Save per-voice calibration data on the MCU with version, CRC and atomic
   journal/update strategy. Avoid a flash write on every measurement. Validate
   stored calibration at startup; its board clock rate and chip identity matter.

During use, the host schedules slow maintenance measurements as needed. Prefer
idle/muted voices; active one-code updates can cause pitch steps or control
feedthrough. Measure one or several voices concurrently, but serialize writes.
Do not fight intentional vibrato, glide, FM or pitch bend: suspend correction
while modulation makes the measured frequency an unsuitable base-pitch estimate.
Resume after the controls settle. Thermal tracking rate and audible artifacts
must be tested; this interface does not guarantee click-free live correction.

## Filter and optional internal controller

Keep filter cutoff and resonance calibration separate. Oscillator corrections
do not establish filter drift or Q. The immediate next analog work is temperature
sweeps of filter response; compensation might use a temperature sensor plus a
per-filter table, or a dedicated test/replica path. Neither is implemented here.
Do not make the audio filter self-oscillate during normal playback merely to tune it.

The same register-bank write/commit and measurement signals are available to a
future internal controller. If area allows a RISC-V, add a bus adapter/arbitration
that makes it the sole bank owner, then port this firmware procedure. External
SPI and an internal CPU must never independently interleave staged transactions.
An internal CPU is a future integration, not a prerequisite.

## Acceptance and remaining work

RTL regressions cover exact period counting, timeout, one-shot hold, freshness,
pitch invalidation, six-voice isolation, raw-DAC boundary wiring and SPI snapshots.
Host tests cover arithmetic, response validation and bounded correction. Nominal
transistor simulations at octave3/fine2768 and fine2769 completed at
439.93946 Hz (−0.238 cent) and 440.00383 Hz (+0.015 cent), respectively
using experimental comparator capacitors and clamped inactive branches. This is
one point at 27 °C with ideal references, no mismatch/noise or extracted layout.
At 70 °C, unchanged fine2769 gives 441.71172 Hz (+6.722 cents),
confirming the need for correction. The host helper calculates fine2742 from
that measurement; a second 70 °C simulation completes at 440.00722 Hz
(+0.0284 cent). These are separate characterization runs using ngspice period
measurements, not live MCU/SPI/transistor co-simulation. No temperature-qualified
sub-cent claim is made. Whole-chip extracted feedback/reference behavior, PVT/mismatch, range limits,
noise, jitter, tuning artifacts and physical signoff still require validation.
The voice/common macros and their RTL connections are implemented; local macro
DRC/LVS results are documented in `analog/layout/README.md`.

The default digital control maps to 0.42441 mm² of GF180 cells, roughly
1.21260 mm² at 35% placement density (`reports/characterization/digital/digital_area_spi_tuning.json`). This
excludes analog, pads, routing and clock trees; quarter-slot fit is not proven.

## Portable firmware and initial board targets

The current board uses Teensy 3.6; the driver remains MCU-independent.
Its playable firmware and opt-in held-note tuning are documented in
[mcu/README.md](../mcu/README.md). The complete calibration procedure above
includes persistence and broader characterization beyond this bring-up firmware.
See [mcu/synth_spi.h](../mcu/synth_spi.h) and [mcu/README.md](../mcu/README.md) for
the full-duplex SPI HAL contract and board transport differences. The compiled
C chord program is used as a transaction source for offline transistor rendering.
It is not yet closed-loop MCU/circuit co-simulation.
