# PDK-backed experiments

These editable SPICE netlists are circuit experiments, not hardened macros.

* `ota6.spice`: elementary differential-pair OTA with mirrored tail bias and PMOS
  active load. Used as a unity-feedback OTA-C filter and as VCO comparators.
* `triangle_vco.spice`: triangle oscillator with upper/lower threshold comparators,
  rail buffers, NOR latch, reset assist, mirrored charge/discharge currents and a
  local 100 × 100 µm MIM timing capacitor. The buffers fix a fast-corner switching
  excursion observed when the comparators drove the latch directly.

Run from the repository root:

```
make filter-pdk
make vco-pdk
```

Both runners use the existing sibling PDK, allow `--pdk`, use temporary simulation
files, disable statistical variation and save measurements in JSON. Tests at 5 V
include TT/FF/SS and selected temperatures. MIM uses its typical corner. They do
not exhaust voltage corners, mismatch, startup variations or the MIDI pitch range.

The current sources, reference voltages and reset stimulus are ideal external
sources in the characterization benches. A finished analog macro must generate
bias/references, implement DACs and include the VCA, envelopes, waveform shaping,
output driver and calibration observation path. The oscillator is current-controlled;
there is no exponential converter or implemented pitch-word DAC yet.

The filter experiment deliberately records its large-signal failure: approximately
10% THD at 0.6 V peak. Do not substitute it for the ideal architecture filter and
claim a completed voice. See `../../AREA_BUDGET.md` for the area allocations and
current limitations.
