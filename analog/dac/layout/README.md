Generated trial artifacts are in `build/layout/dac-trials/`; the scripts here write to that location. These are historical placement experiments, not the routed cells in `build/layout/`.

# Fine DAC physical placement trials

These are **unrouted device/placement trials**, not a usable analog macro.
They have no functional top-level ports, complete interconnect, LVS or parasitic
extraction. Local Magic DRC zero is narrower than foundry signoff.

`build_layout.py` uses the installed GF180D Magic PCells to draw 2 µm × 30 µm
unsalicided P-poly resistors with contacts and guard structures. Each electrical
R in `fine_dac12.spice` is two series half-units. The 37 logical R elements require
74 half-units, placed in 37 symmetric pairs on a 10×10 array with 26 dummies.
Every pair shares the same centroid and all units retain the same orientation.
This follows the process's matching guidance, but does not establish matching yield:
[GF180 matched-pair guidelines](https://gf180mcu-pdk.readthedocs.io/en/latest/physical_verification/design_manual/drm_10_6_2.html).

The actual Magic bounding box is **76.16 × 375.18 µm**, or **0.028574 mm²**.
`fine_dac_res_placement.mag` and `.gds` contain 100 resistor-cell instances.
`placement.json` maps each logical resistor to its two half-units.
`placement.svg` illustrates placement; it is not a rendered mask view.
Dummies need quiet terminal ties and guards need substrate ties during routing.
The long aspect ratio is a first placement, not a frozen voice floorplan.

`build_switches.py` generates guarded 6 V MOS banks with 0.7 µm channel length.
NMOS fingers are 4 µm wide, PMOS fingers 8 µm. Up to 16 fingers share a row, with
multiple rows for larger multiplicities. Interconnect to parallel these fingers
is still absent. The netlist's `m` scaling and the layout's finger arrays do not
have identical parasitics; LVS/PEX must reconcile that in a finished cell.

The taper candidate uses multiplicities 1,1,1,1,1,2,4,8,16,32,64,128 from LSB to
MSB. Each bit needs two NMOS banks and two PMOS banks. Sum of individual switch
cell bounding boxes is **0.011156 mm² per DAC**. Uniform 128-unit switching uses
**0.060953 mm²**. These sums exclude macro placement gaps, buses and drivers.

Resistor placement plus tapered switch bounding boxes totals approximately
**0.039729 mm² per fine DAC**, or **0.2384 mm² for six pitch fine DACs**. This is
neither the complete pitch-control area nor a measured packed macro. Cutoff DACs,
references, octave/current scaling, voltage-to-current conversion and routing are
additional. Do not add this directly to the full voice budget without replacing
its existing DAC allowance.

All 16 switch-bank cells and the resistor half-cell/array have zero reported
errors under the installed Magic DRC rules. `magic_drc.log` and `switch_drc.log`
retain results. KLayout additionally verifies the review GDS geometry and instance
count. The local Magic export produced oversized BOUND(0/0) annotation rectangles;
`normalize_gds.py` replaces those annotations with the actual geometry bounds,
without changing fabrication layers. `gds_review_checks.json` records this.
No KLayout/foundry signoff deck, density/antenna checks or LVS ran.

Regenerate from the repository root:

```
python3 analog/dac/layout/build_layout.py
python3 analog/dac/layout/build_switches.py
klayout -b -r analog/dac/layout/normalize_gds.py
```

Both scripts support `--pdk`. The `.mag` files are editable; `.gds` are review
exports only. Routing should preserve equal environment/contact counts, avoid
unrelated wiring over matched resistors, add quiet reference/ground shielding,
and keep digital gate-drive routes outside the precision array. A routed cell
must pass extraction and schematic comparison before analog performance claims.
