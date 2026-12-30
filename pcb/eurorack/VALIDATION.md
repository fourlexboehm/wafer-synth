# Rack-interface prototype validation — 18 October 2026

20 October: the startup-mute divider correction is applied: R214 560 Ω 1%
and Q1 AO3400A, using the existing pads and routes. The nominal loaded CV is
4.386 V. Six mute checks pass, including 48 tolerance/temperature combinations
and a functional reset-release model. Firmware-to-hold-network integration
passes all 13 modeled checks. These do not qualify physical mute leakage,
startup pops or pitch stability. See ../../analog/discrete_ssi/README.md.

Current native reports: routing/drc.json and routing/erc.json. Export hashes: fabrication/export_manifest.json. ZIP and assembly-file checks: routing/release_checks.json.

- DRC: **0 violations, 0 unconnected items, 0 schematic parity differences**.
- ERC: **0 violations**.
- Schematic/PCB/manifest: 522 components, 1,645 pin assignments, 17 subsystem sheets agree.
- Controller, hybrid hold buffers, 16-pot scanner, rack power/interface and physical spacing audits passed.
- Route geometry: 12,309 trace segments, 1,246 vias; minimum width 0.10 mm; all vias 0.45 mm diameter / 0.20 mm drill.
- In1.Cu is the dedicated GND layer. In2.Cu carries the selected digital nets and +3V3/+5V_D links listed in routing/inner_signal_nets.json, with GND fill. Other signals use F.Cu/B.Cu. Both ground zones are filled.
- All 493 SMD placements are on B.Cu; sixteen pots are on F.Cu. The independent physical audit finds a minimum SMD body gap of 0.500 mm and pot-pad-to-SMD-body gap of 1.345 mm.
- Gerber ZIP: 12 entries, CRC checked; every file/archive hash matches the export manifest, and the board/schematic hashes match current sources.
- Draft BOM/CPL: same 493 unique rear references. Hand list: 16 pots plus J3/J4/J11/J12/J13/J14/J15 (23 placements). There are 303 placements with catalog LCSC candidates; current JLC stock, basic/preferred status, specification suitability and rotations are not qualified.
- The old J3 USB-C assembly rotation override is removed. J3 is now a hand-fitted JST PH header; the single USB-C socket is on the front breakout/harness.

The rack revision adds separately fused/Schottky-protected ±12V input, local 5V buck generation, isolated MIDI, separate audio headers, SHIFT and self-powered USB sensing/ESD. Final local routing was checked by native DRC, with unused tails removed before export. No DRC exclusions were introduced. The unchanged original router SES and pre-rack native design remain preserved; the current native board contains the subsequent interface routes.

The 0.10 mm route/clearance and 0.30 mm copper-to-routed-edge rules remain active. Use routed edges, not V-scoring. Supply neckdowns and long distribution paths still require load/ripple/thermal verification. These geometry checks do not qualify analog performance, oscillator tuning, hold droop, USB impedance/harness operation, firmware, actual panel fit or pot-slot tooling. The 2.2 × 1.8 mm pot mounting slots require fabrication review. An initial RP2354A firmware build is available; no bench results are supplied. See POWER_PLAN.md, FRONT_WIRING.md and FIRMWARE_STATUS.md.

19 October 2026: sourcing substitutions applied; board values, schematics, BOM and Gerber ZIP regenerated. Zero DRC/ERC/parity/opens; exported fabrication geometry and CPL are unchanged.

19 October voice revision: 20.5 mV filter drive, broader cutoff control and lower voice output gain applied. Board, BOM and exports regenerated. See ../../analog/discrete_ssi/README.md for simulation outcomes: signal-path stress checks pass within their functional models, while pitch-hold sensitivity and hardware end-to-end performance remain unqualified.

Standoff revision: four board-only M2.5 holes and matching faceplate bores added. Signal tracks/vias and component positions remain fixed; plane fill and fabrication geometry change around the holes. See mounting-holes.json and faceplate/check.py for alignment/body-clearance checks. Physical spacer/knob/connector fit remains unqualified.
