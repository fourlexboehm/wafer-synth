# SSI circuit simulation outcomes — 20 October 2026

Run from the repo root:

```
python3 analog/discrete_ssi/run.py
python3 analog/discrete_ssi/end_to_end.py
python3 analog/discrete_ssi/refresh_bank.py
python3 analog/discrete_ssi/firmware_integration.py
python3 analog/discrete_ssi/mute.py
```

The main suite reads the current Eurorack component manifest rather than a
separate list of resistor/capacitor values. Generated decks, logs and traces
are under ignored `build/discrete_ssi/`; compact results are kept
here. A result records the manifest hash it tested.

## Outcomes

20 October: the loaded master-mute issue is corrected in the schematic,
native PCB and assembly BOM. R214 is now **560 Ω 1%** (C23204) and Q1 is
**AO3400A** (C20917), both JLC Basic parts at lookup. Pads, nets and routing
are unchanged. The old 10 kΩ pullup produced only 1.429 V into the two nominal
10 kΩ SSI2164 controls; the corrected circuit produces **4.386 V** at 5 V.

`mute.py` passes six checks, including 48 combinations spanning 4.787–5.133 V,
−20 to +85 °C, resistor tolerance/TCR and deliberately expanded 7.5–12.5 kΩ
control impedances. The weakest modeled corner supplies **4.047 V** versus
**3.953 V** required by the temperature-adjusted typical 100 dB gain law.
Modeled playback attenuation is below **0.034 dB**, pullup dissipation below
**47.8 mW**, and extra run-state rail current below **9.32 mA**. A functional
reset-release model returns to mute within 100 µs. See `mute_results.json`.

These are control-voltage margins, not guaranteed physical 100 dB attenuation.
Hot MOSFET leakage/Ron, SSI control loading beyond datasheet test conditions
and transient capacitances include explicit assumptions. Fast supply ramps,
SSI leakage/feedthrough and audible startup/reset pops remain bench tests.
A populated prototype is the next step after mechanical/assembly review;
this revision is not a production-qualified synth.

The new integration fixture runs production MIDI parsing, allocation, envelope
generation, DAC packet encoding and refresh sequencing into ngspice's 24 actual
hold capacitors and shared charge resistor. All six voices pass note-on and
note-off gain checks (12 checks); the separate nominal loaded-mute check now also passes.
Calibration frequencies and SPI latency are fixture assumptions, and the model
uses ideal buffers and assumed DAC settling/mux leakage. This connects firmware
to held controls and a functional VCA law; it does not simulate USB/UART drivers
or the physical oscillator/filter audio chain. Other suites cover assumed
charge injection/coupling and functional audio separately. Results and source
hashes are in `firmware_integration_results.json`.

- Filter input drive increased from 3.66 to **20.49 mV peak** at 1 kHz by using
  12 kΩ input resistors. Narrow PWM (5% and 95% duty) reaches about **39 mV**,
  below the SSI2144's published approximate ±50 mV clipping point.
- Balanced 24.9 kΩ cutoff injection/reference resistors produce **±92.94 mV**
  at the filter control pin for the intended 0–2.5 V DAC range. That gives
  approximately **9.78 octaves** at the typical 19 mV/octave sensitivity.
  Absolute cutoff and filter tracking still require calibration on real ICs.
- Voice output feedback reduced from 40.2 kΩ to **10 kΩ**. Six simultaneous,
  phase-aligned 520 µA filter-output current sources produce **4.34 V peak**
  at the voice amplifier, **3.92 V peak** internally at the line stage and
  **3.88 V peak** into a 10 kΩ external line load. These fit the selected
  8 V peak headroom budget; ideal amplifier models do not qualify stability
  or actual output swing. The 520 µA case is a datasheet-informed stress
  input, not a prediction of normal audio amplitude.
- Functional six-voice triangle/saw/pulse tests at three assumed pole
  frequencies and increased resonance stay within that budget over two
  deliberately assumed filter output transconductances. These are circuit
  checks, not evidence of SSI timbre, gain, noise or distortion.
- Pitch hold remains **unqualified**. At a modeled 2 kHz refresh, 15 µs
  acquisition, 1 nA leakage and ±1 pC charge injection, error is under
  **0.43 cent**. Deliberate ±20 pC / 20 nA stress cases reach **8.53 cents**.
  Nine of fifteen sensitivity cases miss a chosen one-cent goal. Those
  stress values are assumptions, not claimed guaranteed TMUX1108 limits.
  Offset, real settling, temperature, shared-bus crosstalk, board leakage
  and charge dependence on DAC codes still need measurement.

51 cases were run: 36 signal/control cases meet their modeled checks;
6 hold sensitivity cases meet the one-cent goal and 9 do not. No hardware
end-to-end pass is claimed.

## Model limits and remaining gate

No manufacturer SSI SPICE macromodel was found in the public download index.
SSI2131 outputs use voltage-waveform surrogates; SSI2144 uses a four-pole
functional surrogate with explicitly assumed feedback, saturation, pole
frequency and output gm; SSI2164 uses its typical exponential gain law.
Opamps are ideal. The physical SSI2144's unequal external capacitors and
internal gm scaling are not independently modeled by the normalized four-pole
surrogate. Noise, distortion, supply behavior, startup, extracted PCB effects,
USB/MIDI and MCU firmware are not validated by these simulations.

To close the end-to-end gate, use a populated prototype and board firmware to
measure tuning/hold error while all channels refresh, filter/resonance behavior,
noise and clipping with six voices, mute/startup behavior and actual supply
performance. An initial RP2354A firmware target now builds in ../../mcu/ssi_rp2354; it has not been flashed or bench-tested.

Sources: [SSI2131](https://www.soundsemiconductor.com/downloads/ssi2131datasheet.pdf),
[SSI2144](https://www.soundsemiconductor.com/downloads/ssi2144datasheet.pdf),
[SSI2164](https://www.soundsemiconductor.com/downloads/ssi2164datasheet.pdf),
[TMUX1108](https://www.ti.com/lit/ds/symlink/tmux1108.pdf).

## Subsequent 24-channel refresh test

All 24 hold capacitors and the shared bus are now simulated together, with
quantized DAC commands, slew/settling proxies, switch resistance, capacitor
tolerance, charge injection, leakage and explicit assumed bus-to-held-node
coupling. Six cycles include alternating full-range writes to other controls.

- **2 kHz full-bank refresh** (48,000 writes/s), **6 µs guard** and **14 µs
  acquisition**: modeled held-pitch error about **0.47 cent**, or **0.57 cent**
  with assumed 0.2 pF coupling, including large alternating pitch jumps.
- 1 pF coupling raises raw peak error to **1.05 cents**. An ideal static trim
  reduces the modeled residual to **0.42 cent**; this assumes the offset is
  measured and stable, and does not implement calibration firmware.
- **4 kHz refresh** looks acceptable for steady notes but fails large pitch
  jumps with **231 cents** peak error. Its approximately 3.6 µs acquisition
  is too short in this model. Do not select this schedule from steady-note
  tests alone.
- Leaving a pitch channel enabled during subsequent DAC writes corrupts
  pitch badly. Disable every bank before each write/address change; configure
  the DAC for 0–2.5 V, write its 24-bit word, allow settling, select exactly one
  channel, acquire, disconnect, and keep hardware mute active until primed.
- DAC resolution is about **0.11 cent/LSB** at the nominal pitch gain. A
  resistor-ratio-only corner budget reaches approximately **±23 cents over
  six octaves before calibration**. Actual SSI scaling/drift/linearity adds
  to that budget; per-voice pitch calibration remains mandatory.

The -20 pC / 20 nA stress case still reaches about **9 cents**, with about
**1.7 cents** remaining even after an ideal static trim. These are deliberate
sensitivity assumptions, not guaranteed device errors. Real D–S coupling,
code-dependent charge injection, digital address feedthrough, opamp stability,
supply/reference noise, oscillator drift and MCU timing need hardware tests.
The refresh result is a proposed firmware timing contract, not a physical tuning pass; an initial firmware target now implements that contract but is untested on hardware. No board component changes were needed
for the proposed 2 kHz schedule.
