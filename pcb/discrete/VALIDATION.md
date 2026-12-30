> Current hybrid-buffer and 16-pot revision routed and exported on 12 October 2026: 493 components, 487 assembly placements; zero DRC, ERC, opens or schematic parity issues. See VALIDATION.md.

## Current hybrid-buffer and 16-pot validation — 12 October 2026

Native KiCad DRC: **0 violations, 0 unconnected items, 0 schematic parity issues**. ERC: **0 violations**. Independent manifest: **493 components / 1,582 pin assignments / 15 subsystem sheets**. Controller, hybrid-buffer and panel-control audits pass. There are **7,323 segments and 856 through vias**, all vias 0.45/0.20 mm and minimum trace width 0.10 mm. Signal routing stays on the outer copper layers; both inner layers contain filled GND planes. Board outline remains 190 × 190 mm.

The updated fabrication ZIP contains nine Gerbers, the Gerber job and separate PTH/NPTH drills (12 files). CRC and SHA-256 checks bind the package to this PCB and all schematic sheets. BOM and CPL agree on **487 placements**, with 209 existing LCSC mappings; availability and JLC placement preview still require review. Full exports retain pots, SSI chips and headers, as requested. J3 keeps the +180° supplier CPL correction. Six test points and four mechanical holes are excluded from assembly exports.

The project must accompany `discrete.kicad_dru`: via-to-via and via-hole-to-track clearances are 0.20 mm per [JLC capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/). Via-drill-to-SMD-copper uses 0.225 mm, conservatively applying the 0.20 mm drill-to-copper capability to SMT pad copper; JLC's table does not separately name this combination. Other hole clearances remain 0.25 mm. Most close pad/via positions were moved to meet 0.25 mm. No DRC findings are excluded or ignored.

Hardware includes six precision pitch channels using three OPA2192 duals, eighteen other held controls using nine TL072 duals, and sixteen 10 kΩ pots feeding a dedicated CD74HC4067 scanner and ADC1. Firmware knob scanning/filtering/pickup, hold performance across temperature, USB enumeration and mechanical pot-tab fit remain prototype qualification work. See next-revision/POT_PLACEMENT.md.

The sections below record superseded revisions.


# Previously exported RP2354A revision — 12 October 2026

Native KiCad validation and export completed: 0 DRC violations, 0 unconnected items, 0 schematic parity issues and 0 ERC violations. Independent manifest agrees for 455 components and 1,452 pins across 14 sheets. Controller/package audit passed. Board remains 190 × 190 mm, four layers; 6,693 track segments and 723 vias. Minimum trace width is 0.10 mm, smallest via 0.45 mm diameter / 0.20 mm drill. In1.Cu is a ground reference; In2.Cu includes controller routes and ground fill.

The new 12-file Gerber/drill ZIP CRC and all recorded SHA-256 hashes matched that revision's PCB and exported files. BOM and CPL include all 449 assembly placements with 73 sourced codes. The 6.8nF filter caps are C0G ±5% 50V; oscillator scale resistors are 26.7kΩ ±0.1%. Firmware calibration and bench operation remain to be validated. The source project and discrete.kicad_dru must travel together: via-to-via hole spacing is 0.20 mm, matching JLCPCB's published capability; other hole clearances retain 0.25 mm.

Sources: https://jlcpcb.com/capabilities/pcb-capabilities/

## Historical RP2040 validation (superseded)

# Routing validation — 12 October 2026

| Check | Final result |
|---|---|
| Native KiCad 9.0.7 DRC | 0 errors or warnings |
| Unconnected items | 0 |
| Schematic/PCB parity | 0 issues |
| Native schematic ERC | 0 errors or warnings |
| Connection manifest | 451 components, 1,443 pin assignments and 14 subsystem sheets agree |
| Board geometry | 190 × 190 mm, four copper layers |
| Copper routing | 6,143 track segments, 720 through vias |
| Minimum routed width | 0.10 mm; most signals 0.20 mm, analog rails nominally 0.40 mm |
| Through vias | 0.60 mm diameter / 0.30 mm drill |
| Ground copper | Filled In1.Cu and In2.Cu pours; In2.Cu also carries TUNE_3 |
| USB main paths | 35.5785 mm each, excluding resistor body length |
| Gerber ZIP | Nine Gerbers, Gerber job, separate PTH and NPTH drills; CRC checked |

The board's stackup and Gerber job specify JLC04161H-3313: 0.0994 mm outer
prepreg, 1.265 mm core, 0.035 mm outer and 0.0152 mm inner copper. The official
JLCPCB calculator recommends 0.161 mm width at 0.24 mm spacing for 90 Ω;
this design uses 0.16 mm. Calculation evidence is saved in `routing/`.
USB pin breakouts, the matching meander and short orientation ties are exceptions
to ideal pair coupling. Vendor impedance confirmation and prototype USB testing
are required for qualification.

The size-sorted packing was replaced with circuit placement, C104 was rotated
to remove a filter-pole crossover, and final opens were bridged with collision-
checked geometry. Local ground connections were added beside capacitors.
Schematic connection endpoints are now on the 50 mil grid; the DiscreteSynth
symbol library is bundled. Intentional NC pad names, test-point BOM flags and
board-only mounting holes now agree with the schematic.

The standalone KiCad session importer crashes on this host. `import_session.py`
imports explicit SES units and preserves fixed copper when requested; the saved
board is checked by native KiCad afterward. The manufacturing exporter refuses
to create files unless DRC, opens, parity, ERC and manifest checks all pass.
`fabrication/export_manifest.json` records source and output SHA-256 hashes.

Validation scope: copper geometry and connectivity. The pin-labelled schematic
symbols have passive pin types; a clean ERC does not validate supply compatibility
or drive directions. Oscillator tuning, filter stability, sample/hold droop,
audio noise, thermal behavior, power sequencing and firmware need bench testing.
The following sections describe historical, superseded placement drafts.

# Placement update — 12 October 2026

Circuit-based placement replaces the size-sorted packing study below. The board
is now **190 × 190 mm**, with three columns of hold banks and two rows of voices.
Each voice keeps oscillator, waveform selector, filter and output amplifier
in signal-chain order. Controller, control logic and DAC/reference occupy the
top row; analog power and stereo output connectors sit at the lower edges.

- Native KiCad DRC: **0 violations; 499 unconnected items**.
- Schematic / PCB / manifest: **451 components and 1,443 pin assignments agree**.
- All 14 subsystem memberships pass the connectivity checker.
- Supply capacitor placement report: 84 capacitors assigned to IC supply pads,
  mean nearest same-rail pad separation 2.69 mm, maximum 4.97 mm. These are
  straight-line pad distances, not routed loop lengths.
- Top-side SVG visually inspected for footprint arrangement and edge access.

The placement script uses conservative footprint bounding boxes with 0.45 mm
separation and leaves routing corridors. It does not validate analog behavior,
USB geometry, ground return paths or mechanical enclosure fit. No copper tracks
or ground planes have been added; fabrication release still requires routing
and electrical review. Some bypass paths may need tightening during routing.

To reapply placement using KiCad's bundled Python:

    /Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/discrete/place.py

`generate.py` also runs this step after rebuilding. See `placement_report.json`
for group regions and individual supply capacitor distances.

The following records the earlier packing draft and remains historical.

# Revision C validation — 11 October 2026

Generated and imported with KiCad 9.0.7 and its bundled Python/pcbnew.

| Check | Result |
|---|---|
| Generator build | Pass: 451 electrical components and 14 subsystem sheets |
| Board placement dimensions | 130 × 135 mm; down from 300 × 190 mm (69% less area) |
| Python syntax compilation | Pass |
| Native schematic import / netlist export | Pass |
| Schematic / PCB / manifest connectivity | Pass: 1,443 physical pin assignments |
| Subsystem membership | Pass: every electrical component belongs to exactly one sheet |
| Hierarchical schematic structure | 15 pages including overview; revision C netlist exported successfully |
| Placement DRC violations | 0 |
| Unconnected routing items | 499 |

The zero placement violations are **not a completed-board DRC pass**: the PCB
has no routed tracks or filled ground planes. Native board nets and schematic
pin assignments agree; this does not verify the analog design or IC behavior.
Symbols use passive pin types, so electrical correctness is not established by
ERC. No firmware build or bench test for this board exists yet.

Final validation commands:

    kicad-cli sch export netlist discrete.kicad_sch -o /tmp/discrete.net
    KiCad-Python check.py /tmp/discrete.net
    kicad-cli pcb drc discrete.kicad_pcb --format json -o /tmp/discrete-drc-final.json

CLI fontconfig warnings came from the host font configuration; netlist and
rendering commands completed successfully. A concurrent initial render reported
a project-lock warning; final netlist and PCB checks were run sequentially.

## Remaining engineering work

Validate the one-voice analog circuit and actual sample-and-hold acquisition,
droop and charge injection over voltage and temperature. Measure oscillator
range, tuning, resonance stability, signal levels, envelope stepping and refresh
feedthrough. Confirm reference loading, supply sequencing, VCA mute behavior and
the external power source. Review each selected part and physical footprint,
especially purchasing suffixes and capacitor effective capacitance.

Then refine component placement, route controlled USB geometry and analog/digital nets,
fill ground planes, review decoupling and high-impedance held nodes, and run full
DRC, electrical review and schematic/PCB parity checks before fabrication.
The RP2040 MIDI, calibration and refresh firmware still needs implementation.

## Revision B electrical calculations

Cutoff gain = -20k/10k = -2. With 50k amplifier injection, 100k reference
injection and 1k to ground, the filter pin spans +24.272 to -72.816 mV
for a 0–2.5 V held control. Non-inverting bias resistor 6.65k is within 0.3%
of 10k parallel 20k. Pitch conversion and hold networks are unchanged.
These calculations are not an analog simulation or measured audio-quality result.
Compact placement includes routing space only provisionally; local decoupling,
connector edges and power distribution must be reviewed during routing.
