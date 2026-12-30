# Routed prototype validation — 18 October 2026

Current native reports: `routing/drc.json` and `routing/erc.json`.

- DRC: **0 violations, 0 unconnected items, 0 schematic parity differences**.
- ERC: **0 violations**.
- Connection manifest: 493 components, 1,582 pin assignments, 15 subsystem sheets agree.
- Controller, hybrid hold-buffer and 16-pot scanner audits passed.
- Independent route audit: 9,995 trace segments, 1,103 vias, minimum track width 0.10 mm, all vias 0.45 mm diameter / 0.20 mm drill.
- In1.Cu: filled GND plane. In2.Cu: selected digital routes (authoritative list in routing/inner_signal_nets.json) plus filled GND. Other signals use F.Cu/B.Cu.
- 468 SMD placements on B.Cu; sixteen pots on F.Cu. Placement audit separately checks body clearance, pad clearance, reserved footprint regions and pin assignments.
- Export ZIP: 12 entries, CRC checked, per-file/archive hashes matched export_manifest.json; board hash matched the final validated native board.
- Draft assembly BOM and CPL have the same 468 unique references, all on bottom. Separate hand list has 16 pots and J4/J10/J11. Existing LCSC candidates cover 209 SMD placements; purchasing suitability/stock and supplier rotations remain unverified.

After router import, 24 trace neck-down segments were widened to 0.10 mm. Four nearby local trace junctions and one via were moved to restore clearance. The initial 0.50 mm copper-edge constraint was changed to 0.30 mm, with routed edges required; this exceeds JLCPCB's published 0.20 mm routed-edge minimum. Other clearance/hole rules remain active. No DRC exclusions were added for this cleanup. The router's unchanged saved session and original imported board are retained in routing/completed-layout.ses and routing/saved-before-cleanup/.

Manufacturing geometry checks do not qualify oscillator/filter operation, sample/hold droop, supply integrity, ground return paths, thermal behavior, decoupling quality, USB differential impedance, firmware, pot-slot tooling or panel fit. Supply bypass placement remains subject to engineering review (see LAYOUT_REVIEW.md).

**The Eurorack conversion is unfinished:** rack power/protection/conversion, MCU operation without USB power, final MIDI/audio/USB interface circuitry and mechanical qualification remain required before ordering a finished module. Current fabrication files are for a bench prototype of the existing circuit.
