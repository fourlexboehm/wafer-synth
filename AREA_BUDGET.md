# Area budget

The chip uses the half-height slot (`librelane/slots/slot_1x0p5.yaml`): a
3048 × 1647 µm core, **5.02 mm²**. `scripts/floorplan.py` places six voice
macros in two rows of three with `synth_common` in the middle band; standard
cells fill the rest.

| Block | Size | Area | Evidence |
|---|---|---:|---|
| `synth_voice` ×6 | 963.5 × 584.63 µm each | 3.380 mm² | `make analog-macro-voice`: foundry DRC 0, unique LVS |
| `synth_common` | 459.36 × 238.0 µm | 0.109 mm² | `make analog-macro-common`: foundry DRC 0, unique LVS |
| Analog channels (a0, a12) | 40 µm full height, 50 µm beside each row | 0.129 mm² | hard placement keep-outs |
| Remaining for standard cells | | **~1.40 mm²** | middle band ~465 µm high, plus the narrow d01/d2 columns |

The digital controller (SPI, register bank, shared ADSR, one shared tuning
counter, the cutoff/damping multiplier) maps to 0.314 mm² of GF180 7-track
5 V cells (`make digital-area`, typical corner). Against the six per-voice
counters the shared one saves 0.030 mm²; scaling the damping code by the
modulated cutoff on the same multiplier costs 0.013 mm². Routed utilization
and congestion come from the LibreLane run, not from this table.

Voice height sets the middle band: each µm of voice height removes 2 µm of
band. The folded filter OTA's fold devices (sized to keep the filter working
at full-scale cutoff) added 31.5 µm per voice over the earlier undersized
version, cutting the band from 435 to 372 µm; dropping the fold-bias resistor
ladders (fold gates now share `p_bias`) took 19.35 µm back, to ~411 µm, and the reset saw (no reflecting inverter or
its resistors) another 7.2 µm, to ~425 µm (421 µm as computed by
`scripts/floorplan.py`). The fully differential four-pole filter and the
differential VCA replaced the two-integrator filter at 22.1 µm less voice
height, so the band is now 465 µm: four 4x-smaller OTA input pairs, shorter
current sources and no high-pass replica, dividers or old followers more than
pay for the fifth OTA, eight small followers and the bridge resistors. Its
four floating 100 µm and eight grounded 80 µm MIM tiles sit over devices, as
the old states' eight 100 µm tiles did; MIM occupies Metal4/Metal5,
so the top level cannot run its power grid across the macros and extends
their south-edge supply bands instead (`librelane/plugins`).
