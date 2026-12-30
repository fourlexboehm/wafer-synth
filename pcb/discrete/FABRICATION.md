# Desktop Rev D prototype fabrication

Read [DESKTOP_REV_D.md](DESKTOP_REV_D.md) and [VALIDATION.md](VALIDATION.md) first.
Only a successfully regenerated, hash-matched Rev D package is current. Do not
order using an older cached ZIP or mix this board with Eurorack fabrication files.

- PCB: **190 × 190 mm**, four copper layers, FR-4, nominal 1.6 mm.
- Stackup: **JLC04161H-3313**, 1 oz outer / 0.5 oz inner copper.
- Layer order: F.Cu / In1.Cu / In2.Cu / B.Cu. Both inner layers have filled GND.
- ENIG; green mask, white legend; normal through vias. Routed minima are in
  `routing/geometry_audit.json`; minimum supported via drill is 0.20 mm.
- Keep separate supplied PTH/NPTH drills; inspect the plated pot-tab slots and
  all six non-plated M3 support holes in the supplier preview.
- Confirm the USB main pair's 90 Ω differential target with the manufacturer.
  Trace width 0.16 mm, spacing 0.24 mm on the specified stackup; breakouts,
  orientation ties and ESD branches are not ideal uniform coupled lines.
- Inspect every copper/mask/drill layer in the manufacturer's preview. This is
  a small-batch engineering prototype, not a production release.

## Gated export

Run with KiCad's bundled Python:

```
/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 export_fabrication.py
```

The exporter requires native DRC, no opens, schematic parity, ERC, manifest,
controller/buffer/panel/route audits, the new desktop electrical/geometry audit
and limited ngspice checks to pass before replacing the package. The export
manifest binds the PCB/schematics and bare-board files by SHA-256. Include
`discrete.kicad_dru` with the editable project. Tests are not hardware signoff.

## Assembly and programming

`discrete-jlcpcb-bom-DRAFT.csv` and `discrete-jlcpcb-cpl.csv` now contain only the
SMD assembly set. `discrete-hand-assembly.csv` includes sixteen pots and the SWD,
audio and keyed power connectors. Test points and six mounting holes are excluded.

**The assembly BOM is still a draft.** `assembly_readiness.json` identifies
unmapped references and the remaining approval gates. LCSC codes are inherited
sourcing candidates, not fresh stock or supplier-package approval. J3 retains
its supplier-specific +180° correction; approve every polarity/rotation in the
actual supplier preview. Resolve exact MPNs for every blank entry before ordering.
The JST-XH power connector needs its matching housing, contacts and correct
custom harness; it is not a standard Eurorack power interface.

The manufacturer does not automatically supply a programmed, tested synth.
Build/flash `ssi_desktop.uf2` using `firmware/README.md`. Keep audio muted during
bring-up, supply both USB and analog power, and follow the prototype acceptance
gate in DESKTOP_REV_D.md. Do not order a large populated batch before testing.
