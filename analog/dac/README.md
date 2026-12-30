# Pitch DAC quality experiments

The goal is an eight-octave pitch engine (MIDI 24–120, approximately 32.7 Hz–8.37 kHz)
with sub-cent quantization and a tunable physical current output. These experiments
are not a complete DAC and do not establish silicon yield or audio noise quality.

## Resolution and precision are separate

`quality.py` compares ideal quantizers and records results in `quality_results.json`.
The current analog boundary carries a 12-bit Q7.5 semitone word: 3.125-cent steps,
up to 1.5625-cent rounding error. No downstream calibration can recover pitch
information already discarded there. A later analog-boundary revision is needed
for finer continuous pitch control; no RTL encoding has been silently changed.

| Ideal architecture | Largest/bottom step | Rounding error |
|---|---:|---:|
| 12-bit linear current across eight octaves | 104.58 cents at bottom | ~52.73 cents sampled maximum |
| 16-bit linear current across eight octaves | 6.72 cents at bottom | ~3.30 cents sampled maximum |
| 14-bit logarithmic pitch word | 0.586 cents | ≤0.293 cents |
| 16-bit logarithmic pitch word | 0.146 cents | ≤0.0733 cents |
| 3-bit octave + 11-bit linear fine current | 0.846 cents at octave start | ~0.415 cents sampled maximum |
| 3-bit octave + 12-bit linear fine current | 0.423 cents at octave start | ~0.208 cents sampled maximum |

Coarse/fine assumes exact octave scaling and an ideal monotonic fine DAC spanning
Ibase..2Ibase. Endpoint overlap permits continuity between octave ranges. These
numbers do not imply that a binary-weighted MOS DAC achieves 12-bit accuracy.
A host can perform exponential pitch mapping and per-voice correction, avoiding an
on-chip exponential converter, but the analog fine DAC and octave ratios still
need matching, calibration, low leakage and stable references.

For the 20 pF / 1.5 V triangle experiment, I = 2*C*deltaV*f. Ideal control currents
are 1.962 nA–502.321 nA. One cent is approximately 0.0578% relative frequency/current
error. At the bottom, the entire one-cent current budget is only **1.134 pA**.
Reference error, leakage, temperature drift, DAC error and oscillator error must
share that budget. Fixed additive leakage is particularly harmful at low notes.
The assumed offset sweep is a sensitivity study, not a measured leakage estimate.

## Real oscillator and mirror experiments

`run_transfer.py` drives the existing GF180 oscillator using an *ideal* 3+12-bit
coarse/fine current source. All ten TT/27 °C points oscillate with the baseline
mirror. Raw errors range from about +159.5 cents at MIDI 24 to +48.3 cents at MIDI
120. Normalizing measured frequencies by the A4 gain leaves about +39.5 to −71.8
cents. This normalization is a diagnostic, not the result of a closed-loop tuning
procedure: changing current also changes oscillator gain. Multipoint tuning is
needed, and the core itself should be improved before fitting a calibration table.

`cascode_mirror.spice` adds self-biased stacked NMOS/PMOS current mirrors as a
candidate output stage. `run_mirror.py` compares their DC output-voltage dependence
with the original 2 µm/4 µm mirrors at 5 V, 27 °C, four currents and TT/FF/SS.
For the 26.4 nA TT point over output voltage 1.75–3.25 V:

| Mirror | Output-current span / reference current |
|---|---:|
| Original NMOS | 9.59% |
| Cascode NMOS | 0.0295% |
| Original PMOS | 1.30% |
| Cascode PMOS | 0.00682% |

At 1.962 nA the cascode spans are still ~0.111% NMOS and ~0.0805% PMOS, exceeding
the one-cent relative budget. This DC result excludes switches, reference generation,
mismatch and noise. It cannot be directly converted into a complete VCO pitch error.
`triangle_vco_cascode.spice` is a separate experimental oscillator variant using
these output stages; the original GF180 oscillator remains intact. Its full-range
transfer results are saved separately by `run_transfer.py --cascode`. In the initial
TT sweep its raw errors are about +2.3 to +15.4 cents, substantially below baseline,
but not a calibrated precision result.

Numerical convergence matters at this scale. A second run with 10× smaller time
steps and tighter tolerances gives +12.76 cents at MIDI 69, +11.06 at MIDI 84 and
+0.036 at MIDI 120. These differ from the initial sweep by +0.22, −2.97 and −2.29
cents. Thus the coarse sweep establishes a useful architectural improvement, but
cannot establish sub-cent accuracy. `transfer_convergence_results.json` and
`convergence_comparison.json` retain that evidence. Further timestep/tolerance
convergence and period averaging are required before setting precision limits.

## Architecture direction and remaining work

Investigate a digitally mapped, calibrated coarse/fine current DAC feeding the
cascode-output core. Reserve at least 15 bits for octave/fine control (16 bits gives
encoding/trim flexibility) rather than squeezing this into the existing 12-bit
pitch port. The host-side SPI data field is already 32 bits; the voice bank and
analog macro ports would need an explicit coordinated width/encoding revision.

The fine DAC topology is not selected yet: an R–2R or segmented resistor DAC with
voltage-to-current feedback must be compared with a segmented current DAC. Binary
MOS width ratios alone should not be treated as a precision DAC. Transistor matching,
resistor ratios, output regulation, reference drift, switch charge injection and
noise need separate tests. Larger current with switched timing-capacitor ranges
is another option if picoamp leakage cannot be controlled, but it trades capacitor
area and switching glitches for easier current generation.

A physical tuning observation path is also required. The current macro exposes
stereo audio only, so there is no per-voice cycle counter or tuning-feedback pin.
Calibration readback is not implemented. A board ADC/audio measurement method or
a revised internal comparator/counter interface must be designed before claiming
automatic per-voice tuning. Stored correction tables belong on the external host.

SSI2130 uses a temperature-compensated exponential converter; it provides an
architectural reference rather than a ready-made GF180 circuit:
[Sound Semiconductor SSI2130 datasheet](https://www.soundsemiconductor.com/downloads/ssi2130datasheet.pdf).
Physical matching must follow the process guidance:
[GF180 matching guidelines](https://github.com/google/gf180mcu-pdk/blob/main/docs/physical_verification/design_manual/drm_10_6.rst).

Run from the repository root:

```
make pitch-dac-study
make pitch-transfer-pdk
make pitch-mirror-pdk
python3 analog/dac/run_transfer.py --cascode
python3 analog/dac/run_transfer.py --cascode --refine --notes 69 84 120 \
  --output reports/characterization/dac/transfer_convergence_results.json
```

PDK experiments use ideal external reference currents/voltages, typical MIM,
no statistical variation, no noise analysis and no extracted parasitics. TT/FF/SS
mirror compliance is not Monte Carlo matching or voltage/temperature signoff.

## Physical fine-voltage DAC candidate

`fine_dac12.spice` now contains a concrete, unbuffered R–2R voltage DAC with PDK
P-poly resistors and 6 V CMOS transmission-gate selection. Every R comprises two
identical 2 µm × 30 µm resistor half-units; each 2R leg uses two such R elements.
Reference is an ideal external 2.5 V and bit/complement drives are ideal 0/5 V.
Output is high impedance. This is the fine-voltage stage only: it does not generate
the required nanoamp pitch currents or implement octave scaling.

Initial single-unit, small-switch trials failed monotonicity because voltage-dependent
switch resistance disrupted resistor ratios. Enlarged switches fix much of that
error but consume area. The current physical candidate uses 0.7 µm switch length
and significance-dependent multiplicity, capped at 128 for the MSB. This avoids
a 6 V NMOS length below the installed PCell's 0.7 µm minimum.

`fine_dac_taper_results.json` records full 4,096-code DC sweeps at TT/FF/SS section
labels at 27 °C, and TT at 0/70 °C, always with `res_typical`. All are monotonic.
Endpoint-corrected INL is 0.62–1.28 LSB maximum magnitude across cases; the ideal
fine-current mapping Ibase*(1+Vdac/2.5) gives about **0.22–0.46 cents** maximum
untrimmed static stage error. This excludes pitch quantization, octave-ratio error,
VCO error, reference error, mismatch, leakage outside these models and noise.
It is not a complete tuning specification. The 12-bit physical ladder divides
by 4096; unlike the earlier ideal study it does not reach the exact 2Ibase endpoint.
Top-range encoding and octave overlap must account for that.

Peak ideal reference loading is about 0.327 mA per DAC (~0.82 mW at 2.5 V, ~4.9 mW
for six). A real reference buffer must tolerate this code-dependent loading without
modulating pitch. Drive current/glitches, settling, amplifier offset and analog
noise have not been tested. Statistical mismatch is disabled, and the default
resistor `mis_r=0` does not model independent unit matching. Global resistor corners
cannot substitute for ratio-mismatch characterization. The `ff`/`ss` sections also
include some 6 V models under typical names; these runs are not exhaustive process
coverage for the complete DAC.

A generated common-centroid resistor placement and 16 switch-bank layout cells
pass local Magic DRC. They remain unrouted. Their area allocation is approximately
0.040 mm² per fine DAC before drivers/routing/current conversion; see
[layout/README.md](layout/README.md) for `.mag`/GDS artifacts, dimensions and limits.
The schematic remains separate from the chip RTL/analog macro.

Historical `fine_dac_results.json`, `fine_dac_wide_results.json` and
`fine_dac_matched_results.json` retain earlier 0.6 µm/single-unit or paired-unit
experiments. They are diagnostic checkpoints, not results for the final 0.7 µm
candidate. `fine_dac_physical_results.json` is the 0.7 µm uniform-128 comparison.

```
python3 analog/dac/build_fine_dac.py
python3 analog/dac/run_fine_dac.py --full-corners --taper --switch-scale 128 \
  --output reports/characterization/dac/fine_dac_taper_results.json
make fine-dac-layout
```

Further work is routing/LVS/PEX, mismatch and noise/settling characterization,
then a regulated voltage-to-current stage and calibrated octave scaling. A real
macro interface still needs higher-resolution pitch words and tuning observation.


## Envelope control-current integration prototype

`control_current.spice` connects the existing physical R–2R DAC to an actual
MOS voltage-to-current circuit. A PMOS-input two-stage amplifier regulates
an NMOS source voltage across two PDK resistor units; a PMOS mirror transfers
the resulting current to the VCA bias port. A physical transmission gate and
PMOS clamp disable the output mirror when the envelope code is zero. The
amplifier uses a 30 × 30 µm MIM compensation cell. Reference voltage, amplifier
bias current and digital control rails remain ideal characterization aids.
There is no behavioral voltage-to-current conversion in this circuit.

The initial one-stage amplifier compressed the upper range, with ~209 mV
tracking error, and was replaced by the two-stage circuit. At TT/27 °C the
new stage tracks DAC voltage within ~0.195 mV at the sampled codes. Its maximum
output is approximately 116 µA, depending on load voltage. Enabled zero code
still produces ~9 nA; the explicit output mute lowers the modeled current
below 0.06 nA at a 1 V load. These are static simulations, not leakage-yield
or dynamic-glitch guarantees.

`run_control_current.py` samples 66 codes (0–4095 in steps of 63) at 1.0/1.5/2.5 V
output loads and tests disabled output. `--full-corners` repeats these at the
FF/SS section labels and 0/70 °C; resistors remain `res_typical`, and the model
sections do not establish exhaustive 6 V device coverage. The JSON preserves
failed conditions and distinguishes enabled transfer monotonicity from a
correctly flat muted output. It does not test all 4096 current-output codes.

This is an **envelope/VCA converter**, not the precision pitch-current stage.
Its full-scale current changes roughly 1% across the tested load voltages;
that would be unacceptable for accurate pitch without better regulation.
Absolute current gain also depends on resistor/reference calibration. Bias
and reference power, mismatch, extracted stability, noise and dynamic settling
remain to be qualified. The converter consumes current while the output is
muted; no power-down function is claimed.

The completed 20-condition sampled sweep passes (15 enabled load/section/
temperature cases plus five disabled cases): maximum tracking error is
0.216 mV and maximum disabled current is 57.5 pA in these models. The
six-voice render (`make render-six-pilot`) drives this converter, and the
pitch, cutoff and damping converters, from the actual SPI/ADSR RTL trace.


## Physical filter-bias outputs

The converter has an `output_scale` parameter (default one, preserving its
envelope transfer). `control_current_quad.spice` adds three more matched-
geometry output mirrors on the same regulated reference, one cutoff current
per stage of the four-pole voice filter, at scale 1/4. The damping converter
(the resonance OTA's bias) is a single output at scale 7/8. The
sensing/amplifier circuit is unchanged; mirror ratios are physical device
multiplicities, not ideal current multipliers.

Maximum nominal outputs are roughly 29 µA per cutoff branch and 103 µA for
damping. Low cutoff codes have proportionally coarser current resolution;
these codes are not logarithmic frequency values and no precision cutoff
specification is claimed. The RTL scales the damping code by the modulated
cutoff, so the resonance code sets a damping/cutoff current ratio
(3.5·code/4096); calibrated cutoff/resonance mappings remain future work.
Actual SPI committed words drive ideal 0/5 V bit rails with 5 ns transitions
in the transient test. No fabricated driver delay/skew or clock-feedthrough
qualification is implied. The original discontinuous behavioral decoder
caused a timestep failure at the first multi-bit cutoff transition and was
replaced with recorded per-bit traces rather than relaxed accuracy settings.

The nominal four-output sampled sweep passes at output scale 1/4. Across
1.0/1.5/2.5 V loads on the first output, full scale is approximately
28.9–29.2 µA. With the other outputs held at 1.5 V, branch differences above
code 252 remain below 0.65%; equal loads give equal model currents. Disabled
output is about 14 pA. These are deterministic model/compliance results, not
random matching estimates. `make filter-current-quad-pdk` reproduces them.


## Physical coarse/fine pitch-current prototype

`build_pitch_current.py` generates the physical ladder/current-regulator path:
a fixed high-resistance network averages fine-DAC voltage with the reference,
a two-stage regulator drives four 2 µm × 27 µm sensing segments, a cascoded
NMOS mirror reduces current by 128 and a PMOS reference bank reduces it by
256. Eight matched-geometry octave output branches provide factors 1–128.
One branch feeds the oscillator's discharge reference; the other feeds a
unity cascoded NMOS mirror that sinks its charge-reference current. No ideal
programmed pitch-current source is present in this path. Supplies, reference,
amplifier bias, comparator bias and oscillator thresholds remain ideal.

The first version disconnected octave branches only at their gate bias.
Inactive output-device leakage added approximately 1 nA at the bottom:
MIDI24 needed ~1.962 nA but received ~2.964/2.990 nA. Small fixed-size PMOS
isolation devices on every output substantially reduce this problem. The
revised nominal static sweep gives ~2.017/2.013 nA at MIDI24, ~26.50/26.48 nA
at A4 and ~502.46/502.36 nA at the top endpoint. All inactive branches remain
in the netlist. `pitch_current_results.json` retains the rejected initial
version; `pitch_current_isolated_results.json` records the isolated candidate.

These are approximate, uncalibrated currents. In particular, the minimum
current is still too high for the exact lowest target note; range/base-current
trim remains necessary. Finite resistor loading shifts the DAC's nominal zero
to ~12.44 mV in this circuit. The prior unloaded fine-DAC INL figures cannot
be reused as the complete pitch-stage accuracy. Current compliance, leakage,
ratio mismatch, noise, temperature and extracted parasitics still need testing.
Current-range functionality is not sub-cent precision or a proven eight-octave
calibrated tuning range.

The physical VCO test measures four periods after settling. Its first A4
result is ~444.6 Hz, +18.0 cents raw; it is not tuned just by assembling the
DAC. `experimental_pitch_correction_word()` in the host helper converts a
measured error into one Q7.5 correction step and rejects unreachable range
corrections. The caller must remeasure and store per-voice/note corrections;
that checkpoint had no frequency observation or persistent trim table.
The digital counters and host-visible raw DAC codes are current, but
physical feedback routing and per-chip calibration remain pending. The first A4 correction requests word2202
instead of nominal2208 and is tested separately. Calibration cannot recover
information already lost to the 3.125-cent input quantum.

`voice-spi-pitch-dac-pdk` drives SPI A4 → C5 → A4 through the raw pitch override into
physical pitch/envelope/cutoff/damping DACs in the folded voice. Ideal digital
rail drivers use 5 ns transitions. This prototype does not establish audio
noise/THD, transition-glitch quality, actual driver skew, layout fit or signoff.

The nominal complete SPI voice test passes physical pitch/envelope/filter
control, with frequencies ~441.45 → 527.67 → 441.82 Hz. Its default-tolerance
measurements are functional note-change evidence, not calibrated cents.
Standalone raw frequencies (~444.61/531.81 Hz) use tighter tolerances and
different loading; those results must not be treated as a transferable
calibration table for the integrated voice.

Corrected-A4 standalone retries at word2202 **did not complete**: trapezoidal
integration aborted at 20.6775 ms, Gear2 at 21.814 ms, and Gear2 with a
1 kΩ/1 pF ideal reference-output fixture at 8.1723 ms. A partial period
measurement before one abort is not accepted as validation. Failed summaries
are saved separately. Numerical convergence, reference/driver impedance and
core stability need resolution before calibration accuracy can be claimed.
`pitch_integration_quality.json` distinguishes functional integration from
precision acceptance. The host correction helper is experimental; it has
not demonstrated a completed physical calibrated-A4 test.

A separate convergence experiment adds four 10 × 10 µm MIM capacitors on
comparator/latch nodes, clamps inactive octave-branch internal nodes, and
uses a 100 ns reset fall. With Gear2 and charge tolerance 1e-16 C it completes
the corrected-A4 run at 436.8004 Hz (−12.635 cents), saved in
`pitch_compcap_calibration_results.json`. This is an experimental variant,
not a replacement for the integrated voice. A repeat with twice the maximum
timestep also completes and reports the same frequency at ngspice's printed
precision (`pitch_compcap_step_check_results.json`). A smaller timestep,
other notes and temperature sweeps remain to be checked before treating it
as a calibration baseline. `run_pitch_current.py --temperature` sets the
model temperature explicitly; it defaults to 27 °C.
An ideal-current diagnostic with the original oscillator also aborts, so
the failure cannot be attributed exclusively to the physical pitch DAC.

Oscillator drift correction now uses host-controlled measurements and direct
coarse/fine pitch writes over SPI. On-chip `osc_measure` counters
observe 32 periods; the external MCU performs tuning and owns persistent trims.
No on-chip tuning servo/CPU or extra external temperature sensor is required.
See `docs/MCU_TUNING.md` for the software contract and failure handling. Digital
counter tests do not establish the real analog feedback route or temperature
accuracy. One cent is approximately 578 ppm frequency error; the external
clock, quantization, noise and thermal scheduling must share that budget.

The separate direct-code A4 experiment at octave3/fine2768 completes at
439.93946 Hz (−0.2382 cent), saved in `pitch_fine_a4_results.json`. This bypasses
the Q7.5 input limit and uses the experimental comparator capacitors/clamped
branches with ideal references. It establishes a reachable nominal A4 point,
not a calibrated eight-octave range or temperature-qualified silicon result.
Fine2769 gives 440.00383 Hz (+0.0151 cent) at 27 °C, but 441.71172 Hz
(+6.7219 cents) at 70 °C with unchanged codes. These completed results are in
`pitch_fine_a4_trim_results.json` and `pitch_fine_a4_hot_results.json`.
The host `correction()` helper computes fine2742 from the hot measurement.
A separate run at that code and 70 °C completes at 440.00722 Hz (+0.0284 cent),
saved in `pitch_fine_a4_hot_corrected_results.json`. This uses ngspice frequency
measurements as host inputs, not a live SPI/counter/analog closed-loop simulation.

`reports/characterization/digital/digital_area_spi_tuning.json` reports the current default digital estimate.
