Generated artifact paths below are relative to the repository root. Generator source stays in this directory; see the [artifact convention](../../reports/README.md).

# Routed analog layout experiments

`make analog-layout-cells` generates four routed GF180 cells, runs local Magic
DRC and Netgen LVS with the installed PDK setup, then checks nominal DC behavior
against reference schematics in ngspice. Generated Magic/GDS layouts, extracted
netlists and logs are in `build/layout/generated/`.

* `current_mirror_1to1`: two matched-size 6 V NMOS devices, W=16 µm/L=8 µm,
  with connected gates, diode-connected reference branch, source/body ties and
  three exported ports. This is a flow prototype, not a finished precision
  common-centroid mirror with dummies.
* `dac_res_unit`: two series 2 µm × 30 µm unsalicided P-poly resistors, matching
  the existing DAC schematic unit, with connected substrate guards. This is a
  resistor unit, not a complete switched R-2R bit cell or DAC array.
* `dac_select_unit`: two complementary transmission gates select the 2.5 V
  reference or ground using 5 V BIT/BIT_N controls. Four routed MOS devices
  with connected body ties; W=4 µm NMOS/W=8 µm PMOS, L=0.7 µm, multiplicity one.
* `dac_bit_slice`: selector through a 2R branch into ladder node N, plus an R
  link between N and NEXT. This combines six resistor halves and four MOS
  devices, including substrate/well ties and seven exported ports.

Both use installed Magic PCells plus explicit Python-generated routing. The
current OpenFASOC GLayout GF180 mapping selects `nfet_03v3`/`pfet_03v3`; using it
for our 6 V circuits requires auditing/adapting device layers, rules and models.
See the [upstream mapping](https://github.com/idea-fasoc/OpenFASOC/blob/main/openfasoc/generators/glayout/glayout/flow/pdk/gf180_mapped/gf180_mapped.py).
These scripts provide a working automation path without substituting devices.

Results: zero local Magic DRC errors and unique Netgen schematic
matches for all four cells. Nominal 27°C DC current differences are below 1 nA
over the fixture sweeps. Routed physical bounding boxes are approximately
50.64 × 22.6 µm for the mirror and 12.16 × 39.6 µm for the resistor pair.
These areas exclude macro margins, matching dummies, shields and external buses.
The compacted selector and bit-slice bounding boxes are approximately
38.6 × 27.58 µm and 93.38 × 64.65 µm: 44% and 28% smaller in area than the first
routed trials, respectively. These routing trials are not optimized
array tiles; their areas must not be extrapolated as a finished 12-bit DAC.

`*_cap.spice` includes extracted coupling capacitances and MOS junction
geometry. This is not full interconnect resistance extraction. The DC checks
validate connectivity and device geometry; they do not validate dynamic effects
of those capacitances. Magic GDS boundary annotations are not used for area.
Foundry/signoff DRC, antenna/density checks, mismatch and full-voice extracted
simulations remain outstanding.

`check_switching.py` compares schematic and capacitance-extracted selector/slice
transients at 27°C with 20 pF/100 kΩ loads, 10 ns ideal driver transitions and
zero/20 ns complementary-control skew. It reports settling relative to loaded
final voltage and edge excursions. A half-LSB-of-2.5V settling band does not
establish absolute 12-bit DAC accuracy. Larger switch banks, multi-bit carry
glitches, interconnect resistance and process/mismatch/temperature sweeps remain.

## Scalable routed switch banks

`make analog-layout-banks` generates four-terminal NMOS and PMOS banks at
multiplicities 1, 2, 4, 8, 16, 32, 64 and 128. Up to 16 fingers share diffusion
in each row, with additional connected rows for larger sizes. All source,
drain, gate and body terminals are routed. The script derives contact locations
from the installed PCell geometry and rejects unexpected finger/contact counts.

All 16 banks pass local Magic DRC and unique Netgen LVS matches. Independent
checks count extracted devices and verify each W/L, avoiding reliance solely
on Netgen's parallel-device merging. Extraction retains individual devices
so no combined-width device exceeds the model's supported width range.

The bounding-box sum of two NMOS and two PMOS banks at the twelve taper sizes
is **0.035222 mm² per DAC**. This includes bank routing and guards, but excludes
selector-level connections, precision resistors, driver buffers and macro gaps.
It replaces the earlier 0.011156 mm² unrouted switch estimate for these banks;
it is not a complete DAC or six-voice area measurement.

`check_banks.py` tests the 1, 16 and 128-unit banks with nominal 5 V gate drivers,
a 2.5 V switched source and 20 pF/100 kΩ loads. Extracted shared-diffusion
junctions/coupling are included. Gate drivers remain ideal. Switching off an
individual bank leaves the node to discharge through its 100 kΩ load, unlike
the selector which actively selects ground; this passive RC delay is reported
separately. Results are in `build/layout/banks/electrical_checks.json`.

## Scalable selectors

`make analog-layout-selectors` assembles two NMOS and two PMOS banks into
reference/ground transmission-gate selectors at sizes 1..128. All eight sizes
pass local DRC and unique LVS comparisons; extracted transistor counts are
checked against four times the intended multiplicity. `build/layout/selectors/checks.json`
records actual bounds and placement/connections. `--scales` selects which
supported sizes to generate. These are independent of voice count.

The switched-fixture test covers 1/16/128 sizes and 0/20 ns complementary gate
skew. It also records peak reference current, summed over the schematic and
extracted fixtures. Ideal supplies mask supply droop during overlap; this
measurement is not a qualified reference-drive requirement.

The 128× selector produces approximately 0.293 A peak reference current summed
over both test circuits with 20 ns skew (about 0.147 A per circuit). Overlap
also occurs with nominally simultaneous finite-slew controls. The existing
shared BIT/BIT_N interface cannot independently turn both transmission gates
off. A non-overlap decoder with separate high/low gate controls and realistic
reference/driver impedances is required before DAC reference-drive signoff.
The settling checks pass, but do not make this reference pulse acceptable.

## Independent-enable selectors and non-overlap control

`make analog-layout-nonoverlap` generates independent-enable selectors at
1..128, using HI/HI_N and LO/LO_N controls. All eight cells pass local DRC/LVS
and device-count checks. The four controls allow both paths to be disabled;
they are internal DAC wires, not additional MCU/SPI pins.

`src/dac_nonoverlap.sv` implements one independent break-before-make state per
channel. CHANNELS selects the number of DAC bits/lanes, and DEAD_CYCLES sets
the off interval. At the current 10 MHz clock, the default two cycles give
200 ns. Changing a request during the off interval restarts it; unaffected
channels retain their settings. Reset disables both paths. Inputs must be
synchronous. The regression checks channel independence, rapid changes, reset,
complement outputs and off timing at one, two and four dead cycles.

`check_nonoverlap.py` replays the actual RTL output trace into the extracted
1/16/128 selectors. It compares against the earlier overlapping selectors with
20 ns complement skew. Each circuit gets a separate 2.5 V reference fixture
with 10 Ω series resistance and 100 pF shunt capacitance, plus 20 pF/100 kΩ
output loading. These are hypothetical finite impedances, not a designed
reference circuit or qualified physical driver. Results are saved in
`build/layout/selectors_bbm/nonoverlap_checks.json`.

All three sizes pass the nominal functional settling check. For 128×, measured
reference-source peak falls from 113.25 mA to 8.48 mA (92.5% reduction) and
reference droop falls from 1.133 V to 84.8 mV in this fixture. Settling from
the request, including the off interval, is about 217 ns. The 1× selector peak
increases slightly, from 1.481 to 1.516 mA; no uniform improvement is claimed.
Reference drive remains unqualified: residual charging current and reference
droop must be checked against actual circuit and multi-bit DAC requirements.
The comparison checks functional settling and at least 75% peak reduction for
the largest selector, not reference-circuit accuracy signoff.

The new controller and selectors are standalone verified building blocks;
chip_top, fine_dac12 and the six-voice audio renderer still use their previous
interfaces. Integration, driver sizing, reference design, interconnect
resistance, corners and simultaneous multi-bit transitions remain.

## Review image

`make layout-image` renders actual GDS polygons, excluding non-process boundary
annotations. [layout_progress.png](../../../reports/images/layout_progress.png) labels the
completed building blocks and gives dimensions; the panels are independently
scaled. This is suitable as an early layout-progress illustration, not a
fabricated-chip photograph or a complete chip floorplan.

Next: route a complete matched DAC array. Verify loaded transfer, all-bit carry
glitches, driver loading and settling across corners, then perform full
resistance/capacitance extraction. See [voice-count boundaries](../../docs/VOICE_SCALING.md).

## Netlist-driven voice-block layout

`make analog-layout-vca` reads the actual fixed-device `voice_vca.spice`, derives
guarded MOS/resistor PCells and their terminal locations, places the instances,
routes every net and exports a connected VCA layout. It is automated from the
netlist using Magic, not OpenFASOC. MOS banks keep physical per-finger W/L and
multiplicity; separate rows leave routing space. An explicit metal assignment
keeps device pins, local connections and macro buses on different layers.

The VCA prototype passes local DRC and unique LVS. Its nominal extracted
DC output differs from the schematic by less than 1 nV; across 20 Hz–20 kHz,
the small-signal gain difference is below 0.001 dB and phase difference below
0.06°. Tests use ideal 5 V supply, 2.5 V reference, 40 µA bias and 100 kΩ load.
They do not establish THD, noise, mismatch, corner behavior or reference quality.

The first routed prototype is 868.64 × 74.10 µm (0.06437 mm²), deliberately
loose and wide. It is not an area-optimized precision VCA. Common-centroid
placement, symmetry/equal routing and dummy-device constraints are still needed;
DC/AC schematic equivalence cannot establish matching quality.

The generator currently supports fixed-parameter 6 V MOS and poly-resistor
leaf netlists. Hierarchy flattening, parameter evaluation, MIM capacitor
placement and whole-voice routing are not implemented by this generator yet.
It is a tested assembly path for the VCA, not a claim that the whole voice can
already be generated in one command. The oscillator and filter need their
own verified block generators, followed by constrained single-voice assembly.
Voice count does not appear in the VCA interface or generation parameters.

## Voice and common hard macros

`make analog-macro-voice` and `make analog-macro-common` run `build_macro.py`
on `analog/voice/synth_voice.spice` (one complete voice: four DACs, current
converters, VCO, waveform selector, resonant filter, VCA) and
`synth_common.spice` (bias, VCO thresholds, reference decoupling, stereo mixer).
The flow flattens the subcircuit, generates routed leaf cells, packs them with
MIM caps stacked over the devices, routes with OpenROAD and checks with Magic
extraction, Netgen LVS and the foundry KLayout deck. Outputs are in
`build/layout/macros/<top>/`:

| Macro | Die (µm) | Area | Foundry DRC | DRT | LVS |
|---|---|---:|---:|---:|---|
| `synth_voice` | 963.96 × 633.285 | 0.6105 mm² | 0 | 0 | unique match |
| `synth_common` | 459.36 × 238.0 | 0.1093 mm² | 0 | 0 | unique match |

Magic's own deck still reports 14 and 6 errors; the foundry deck is the signoff
reference used by the wafer.space precheck.

Each macro also gets the views a chip top needs: `<top>.lef` (Magic
`lef write -hide`: pins plus per-layer obstructions) and `<top>.v`, a
blackbox with the subcircuit's port order. `--inputs/--outputs` set port
directions; the voice's digital controls are inputs, `q` is an output and
analog ports stay inout. Signal pins are Metal3 at the west/east edges, or
Metal2 on the north edge for the non-west ports with `--other-side N` (the
voice uses this so its digital pins face the chip's middle band).
`--max-width` packs the top level into a fixed die width at the lowest height
(the voice uses 965 µm, three across the half slot) instead of an aspect target,
whose packing jumps between very different shapes after small netlist changes.
The supply pins are full-width Metal5 bands in the 10 µm south margin
(`vdd` 1–4 µm, `vss` 5.5–8.5 µm), below the devices and MIM caps. The top
level cannot run its power grid over the macros, because the MIM caps occupy
Metal4/Metal5, so it extends these bands sideways to the core ring instead
(see `librelane/plugins`). The analog reference port is `vref`, because `ref`
is a SystemVerilog keyword.
