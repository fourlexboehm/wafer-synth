# wafer-synth — six-voice hybrid synth

The chip is an SPI-controlled six-voice analog engine. An external
microcontroller handles MIDI, editable patches, persistent storage and control
mapping. No external SRAM or PSRAM.

The chip uses the half-height slot. Six voice hard macros and the shared analog
macro take 3.62 mm² of the 5.02 mm² core; about 1.27 mm² remains for the
digital controller (0.424 mm² of mapped cells). See [AREA_BUDGET.md](../AREA_BUDGET.md).

## Separate analog and digital

`composed_control.sv` combines the SPI receiver, the analog-facing state bank
`voice_registers.sv`, the ADSR engine and the shared tuning counter (`voice_tuning.sv`,
`osc_measure.sv`). `voice6_analog.sv` is a separate analog hard-macro boundary. Its
current interface carries envelope levels, waveform, filter mode and damping codes
(resonance scaled by the modulated cutoff) plus
direct coarse/fine pitch codes and internal oscillator feedback;
`tb/voice6_analog_model.sv` is only a digital smoke-test model.

Each analog voice follows:

```
pitch DAC -> triangle VCO -> waveform select -> own VCF -> own VCA -> mix
cutoff DAC ----------------------------------^          ^
gate -> envelope ---------------------------------------|
```

The SSI2130 inspires the oscillator/mixer architecture. It is not a copied circuit
or a complete filter/VCA. Each filter has its own on-chip state capacitors
(two 80 pF MIM states per voice); one shared external capacitor cannot provide
six independent filter states.

Reference: https://www.soundsemiconductor.com/downloads/ssi2130datasheet.pdf

Pitch-DAC quantization, current-error budgets and GF180 cascode experiments are
documented in [analog/dac/README.md](../analog/dac/README.md). The physical fine DAC is integrated in the generated voice macro.
The MCU firmware supplies nominal note mapping and optional held-note
tuning; persistent factory calibration and full-range silicon qualification remain.

The transistor-level voice and shared block are documented in
[analog/voice/README.md](../analog/voice/README.md).

## Pads and PCB

The half-slot ring (`librelane/slots/slot_1x0p5.yaml`) has 46 bidir, 4 input
and 4 analog signal pads besides clock and reset. Only these have a role:

| Pad | Function |
|---|---|
| `clk_PAD`, `rst_n_PAD` | clock (default 10 MHz), reset |
| `bidir[23]`, `[21]`, `[19]`, `[24]` | SPI CSn, SCLK, MOSI, MISO (east edge, beside the clock and reset pads) |
| `analog[0:1]` | L/R line outputs at ~2.5 V DC; need only a DC-blocking cap |
| `analog[2]` | `iref`: 390 kΩ to VSS sets the 10 µA master bias |
| `analog[3]` | `vref`: external 2.5 V reference (DAC full scale, VCO thresholds) |

Every other signal pad is an `asig_5p0` no-connect in the same position
(`chip_top.sv`), so the core ties no pad controls across the voice rows.
Supply isolation, analog reference buffering and physical
pad-ring checks remain unfinished.

## SPI control

SPI uses mode 0, MSB first. Each CS assertion carries a 32-bit header followed by
one or more 32-bit data words at consecutive register addresses (a burst):

```
command (8 bits) | register index (8 bits) | page (8 bits) | reserved zero (8 bits) | data word 0 (32 bits) | data word 1 ...
```

Commands: `0x01` read, `0x02` write, `0x03` commit, `0x04` write then
commit. Word *k* goes to register `address + k`. A read returns a snapshot of each
register during its word. Writes apply each word as it completes (live envelope
and timbre settings update directly; pitch/measurement/cutoff/gate/volume stage); a trailing
partial word is discarded. Commit (`0x03`) requires address 0 and exactly one zero
word; `0x04` commits when CS rises, only if the frame ended on a word boundary.
Commit copies all staged voice settings to active state on one system-clock edge.
Envelope/timbre writes are not rolled back by an incomplete frame or held for commit.
Nonzero reserved fields and unknown commands are ignored. A single-word frame is
64 clocks, the original protocol. MISO is released while CS is
high and during reset. Reset clears cutoff, volume and gates; extended controls return to defaults.
A register address is `page<<8 | index`; page 0 is the main map below,
page 1 holds the per-voice filter-envelope amounts and page 2 the two shared
envelope sets. Other pages are unmapped.

| Register index, decimal (hex) | Value |
|---|---|
| `8–13` (`0x08–0x0d`) | staged cutoff for voices 0–5, 12 bits |
| `16` (`0x10`) | staged gate mask, 6 bits |
| `17` (`0x11`) | staged master volume, 12 bits |
| `40–45`, `48`, `49` (`0x28–0x2d`, `0x30`, `0x31`) | corresponding active values, read-only |
| `64+8*v` through `71+8*v` (`0x40+8*v`–`0x47+8*v`) | live waveform/filter mode/resonance (offsets 4–5); staged raw pitch/measurement control (6–7); offsets 0–3 unmapped |
| `128+8*v` through `135+8*v` (`0x80+8*v`–`0x87+8*v`) | corresponding active settings, read-only |
| `240` (`0xf0`) | protocol identifier `0x57530500` |
| `241` (`0xf1`) | controller identifier, always 1 (SPI host) |
| `242` (`0xf2`) | 32-bit successful host commit counter, wraps |
| `243` (`0xf3`) | capabilities: bit0 raw pitch, bit1 measurement, bit2 filter envelope, bit3 live envelope writes, bit4 live waveform/filter mode/resonance, bit5 shared envelope sets (page 2); build reads 63 |
| `176–181` (`0xb0–0xb5`) | held oscillator measurement and freshness/status flags |
| page 1: `0x104+8*v` | live signed filter-envelope amount (below); offsets 0–3 and 5–7 unmapped |
| page 1: `0x184+8*v` | same amount, read-only alias |
| page 2: `0x200+8*s`, set `s` = 0 (A), 1 (B) | live envelope set: amp attack/decay/sustain/release (offsets 0–3), filter (4–7) |
| page 2: `0x210` | live 6-bit set mask: bit `v` = 1 puts voice `v` on set B |

Indices are decimal register numbers, not byte offsets; hex in parentheses is the
on-wire address byte. Unmapped reads return zero; unmapped
writes are ignored. Upper data bits are discarded. Write all desired changes,
then commit the staged controls; unchanged fields retain their values. Both
read windows return the same current value for live envelope/timbre fields. Pitch is raw
only: stage the octave/fine word at decimal index 70 (`0x46` + 8*v), plus a
toggled measurement request as specified in docs/MCU_TUNING.md
(`host/tuning.py:tuning_frames()`), before opening the gate. For example, write
`{02,08,0000,00000800}` for voice 0 cutoff 2048, write gate/volume, then send
`0300000000000000` to commit. Send `0128000000000000` (decimal index 40) to read
its active cutoff, and `0100020000000000` for set A's amp attack.

The shift register runs on SCLK, so **SCLK may be up to the system clock (10 MHz
by default)**; reads need eight SCLK periods after the address to fetch through
the system clock. Keep CS high for at least four system-clock periods (400 ns at
10 MHz) between frames so the chip sees each commit. Keep SCLK low while CS is
high. MISO changes on falling SCLK, sample it on rising SCLK. `host/spi_patch.py:burst()`
and `synth_burst()` in mcu/synth_spi.h build burst frames.

Readback verifies digital control words, not actual analog pitch or cutoff.
Physical DACs and current converters are implemented in the voice macros, and
the RTL supplies oscillator counters. MCU firmware maps notes and optionally
tunes held notes; factory calibration, range and resolution still need silicon
characterization. Pitch is the raw octave/fine DAC code; the host owns the note-to-code
mapping and its calibration. Independent cutoff registers now
allow each filter to receive its own control word.

Run `make sim-spi lint-spi` for the SPI path. `make digital-area` maps the
controller including tuning/ADSR (`reports/characterization/digital/digital_area_spi_tuning.json`).

## Verification

```
make sim-spi         # SPI core, staged writes, readback and commit
make sim-osc-measure # oscillator period counter, timeout and freshness
make sim-host-tuning # MCU tuning arithmetic and SPI response validation
make lint-spi        # controller lint
make digital-area    # map default SPI controller and shared register bank
make analog-sim      # ideal analog architecture checks
make vco-pdk         # transistor oscillator characterization
make voice-filter-pdk voice-vca-pdk voice-wave-select-pdk voice-mixer-count-check
make render-six-pilot # SPI firmware tape -> RTL -> six transistor voices -> WAV
```

The analog macros have LEF/GDS views and Metal5 supply lanes; matching full-chip
CDL and signoff remain open. The LibreLane supply-lane step keeps only its new
Metal4/Metal5 vias touching those lanes (a second pdngen pass otherwise creates
Via4 DRC errors across the pad fillers). For the four analog signals, it parks
the original special Metal5 package ports on temporary nets, disconnects the
pad signal terminals that have no router access point, and routes from temporary
Metal2 ports on the pads' existing signal fingers to the macro pins. After
detailed routing it reconnects the pad terminals and original bus ports, removes
the temporary ports and nets, and writes fresh views to preserve the Verilog
`analog_PAD[3:0]` bus. Post-route extraction with the configured antenna repair
confirms that each analog pad node joins its pad cell and the shared analog
macro; `vref` also reaches the six voice macros. Netgen matches all four
analog top-level pins, but still fails top-level pin matching on digital pads
and supplies. KLayout reports zero Via4 violations and passes antenna checks,
but still reports 8,653 other DRC violations. Full-chip LVS and physical signoff
remain open; mapped cell area is not routed timing or mixed-signal signoff.


## SPI ADSR and voice controls

Envelope parameters live in two shared sets, A and B, on page 2. Set `s` is
at `0x200 + 8*s`: the amp envelope at offsets 0–3 and the filter envelope at
4–7. Each voice uses one set for both of its envelopes; bit `v` of the mask
at `0x210` puts voice `v` on set B (reset: every voice on A). Set and mask
writes are live: a voice moved to another set, or a set edited during a note,
uses the new parameters on the next 10 µs tick without resetting its level.
Each voice keeps its own gate and envelope state, so notes start, release and
retrigger independently even when they share a set.

| Set offset | Control | Units / reset value |
|---|---|---|
| 0, 4 | attack rate (amp, filter) | 24-bit Q12 level codes per 10 µs; 33546 (~5 ms full-scale) |
| 1, 5 | decay rate | same units; 1677 (~100 ms full-scale slope) |
| 2, 6 | sustain | 12-bit current level; 3071 (~75%) |
| 3, 7 | release rate | same rate units; 16773 (~10 ms full-scale slope) |

For each voice `v`, writable extended registers start at decimal `64 + 8*v` (`0x40 + 8*v`), and active
readback starts at decimal `128 + 8*v` (`0x80 + 8*v`). Timbre fields
(offsets 4–5) use single-copy, live storage; offsets 6–7 retain atomic commit.
Offsets 0–3, the per-voice envelope before protocol `0x57530500`, are unmapped.
Cutoff remains at decimal `8 + v`; the gate and volume indices remain.
No extra external pads are used. Offsets
6 and 7 carry raw pitch and measurement control. Physical pitch comes from host-written coarse/fine codes. See the
[MCU firmware and SPI tuning specification](../docs/MCU_TUNING.md) for measurement
format, fresh-result handling and the host tuning procedure. The analog boundary
adds internal oscillator feedback and raw DAC inputs; physical routing is pending.

| Offset | Control | Units / reset value |
|---|---|---|
| 0–3 | unmapped | read 0, writes ignored |
| 4 | waveform, filter mode | bits 1:0 waveform: 0 triangle, 1 saw, 2 pulse, 3 mute; bits 3:2 filter output: 0 four-pole lowpass, 1 two-pole bandpass, 2 one-pole highpass (3 = lowpass), all resonant; reset triangle, lowpass |
| 5 | resonance | 12-bit code: resonance/cutoff current ratio 3.5·code/4096 (`filter_resonance_word()`); the RTL scales it by the modulated cutoff so resonance holds as the cutoff sweeps; self-oscillation from ~2700–3000; reset 0 |
| 6 | raw pitch override | bit15 enable; bits14:12 octave, bits11:0 fine DAC; reset 0 |
| 7 | oscillator measurement control | bit0 enable; bit1 request phase; reset 0 |

Each voice's filter envelope runs on the voice's set (offsets 4–7) and its
committed gate. The amount stays per voice, on page 1 at `0x104 + 8*v`
(read-only alias `0x184 + 8*v`), and updates without COMMIT. The cutoff DAC
receives `cutoff + amount*level/4096`, clamped to 0..4095.

| Page 1 offset | Control | Units / reset value |
|---|---|---|
| 4 | amount | signed 13-bit, -4096..4095 (two's complement in bits 12:0); reset 0 |
| 0–3, 5–7 | unmapped | read 0 |

Zero rates mean an immediate stage on the next 10 µs tick. Attack saturates at
4095, decay stops at sustain, gate-off releases from the current level, and a new
gate edge retriggers attack without resetting level. Repeated commits with a gate
held high do not retrigger. For repeated notes, commit a gate-off then gate-on.
Rates are linear **current** slopes; they are not a calibrated loudness curve.
A release from 75% level takes approximately 75% of the full-scale release time.
Envelope settings edited during a note take effect without commit. Sustain edits
while sustaining update the target on the next tick and may jump; hosts should
make such edits between notes when discontinuities matter.

[host/spi_patch.py](../host/spi_patch.py) converts times in milliseconds to rates and
builds 64-bit frames. Example:

```python
from host.spi_patch import envelope_set, voice_sets, voice_patch
messages = envelope_set(0, amp=dict(attack_ms=8, decay_ms=150, sustain=2800,
                                    release_ms=200))
messages += voice_sets(0)  # every voice on set A
messages += voice_patch(0, waveform='saw', cutoff=2400, resonance=1200)
for message in messages:
    spi.transfer(message)  # mode 0; one CS assertion per 8-byte frame
```

`envelope_set()` writes a set's amp and/or filter envelope, `voice_sets()` the
set mask and `filter_envelope()` a voice's amount; all are live. `voice_patch()`
writes one voice's cutoff and timbre and commits the staged controls. To update
multiple voices' staged controls atomically, concatenate their write frames and
issue one final commit. Envelope/timbre fields are not atomic. The MCU can smooth sustain,
filter amount and resonance during sounding notes; waveform/filter-mode writes
switch immediately and can cause transients (numeric smoothing cannot crossfade
discrete modes). Capability bits 3 and 4 distinguish live envelope and timbre
behavior from older staged builds; existing write-then-commit sequences still
work, but no longer defer those changes. The host
owns MIDI processing and persistent patch storage.

The single-copy envelope bank removed 1,086 duplicated storage bits (six voices
times 84 amp ADSR bits plus 97 filter ADSR/amount bits), together with their
commit selection logic. Sharing two envelope sets across the voices then cut
the twelve per-voice parameter sets to four (336 bits plus a 6-bit mask; the
78 amount bits stay per voice), and the parameter select from 12-way to 4-way.
Hierarchical Yosys mapping (GF180 7-track, typical) put `voice_registers` at
0.219 mm² and 1,610 flops before, 0.133 mm² and 944 flops after. It uses standard cells, not SRAM. The installed GF180
SRAM macros are 64/128/256/512 words by 8 bits; even the smallest is
431.86 × 232.88 µm (about 0.101 mm²) before access logic and placement clearance.
SRAM integration is deferred rather than adding a hard macro, byte-wide access
scheduling and reset initialization in this first area-reduction pass.

Waveform/filter-mode and resonance now also use single-copy storage, removing
another 96 duplicated bits. The shared ADSR engine requests envelope 0–5 (amp)
or 6–11 (filter) on a four-bit index and receives one 84-bit parameter set
(three 24-bit rates plus 12-bit sustain), instead of 1,008 parallel parameter
bits. The register bank decodes that index once across the four fields; timing
is unchanged, with combinational reads and no extra envelope cycle. SPI readback
also folds live address aliases before selection. These changes do not remove
all internal mux wiring, and rates/accumulators remain 24-bit Q12.
With the same Yosys 0.68/GF180 7-track 5 V typical-cell mapping, the combined
selected-parameter/readback/live-timbre change reduced `composed_control` cell
area from 0.42946 to 0.41348 mm² (3.7%). This is a synthesis comparison against
the single-copy-envelope version, not a routed-area or congestion result.

**Analog status:** each voice macro (`analog/voice/synth_voice.spice`) carries
its four 12-bit R-2R DACs and current converters, the triangle VCO, waveform
selector, fully differential four-pole ladder filter with LP/BP/HP taps and the VCA;
`synth_common.spice` holds the bias generator, the vref-derived VCO thresholds
and the stereo line amplifiers. Both are generated, routed hard macros with
foundry DRC and LVS clean. `make render-six-pilot` replays the C firmware's SPI
tape through the RTL into all six transistor voices. Circuit details, measured
results and limits are in [analog/voice/README.md](../analog/voice/README.md).
Calibrated code-to-Hz/resonance mappings, mismatch, extracted-parasitic simulation and
full-chip mixed-signal signoff remain open.

Run `make sim-adsr lint-adsr sim-spi lint-spi digital-area` for digital validation,
`make sim-osc-measure sim-host-tuning` for the tuning loop and
`python3 tb/test_spi_patch.py` for host-helper checks.

Generated artifacts and retained simulation evidence follow the [reports convention](../reports/README.md).
