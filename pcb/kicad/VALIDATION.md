# Draft validation — 11 October 2026

Generated and imported with KiCad 9.0.7.

| Check | Teensy 3.6 | RP2040 |
|---|---:|---:|
| Schematic export/import | Pass | Pass |
| Schematic/PCB/manifest pin assignment agreement | 164 pins, pass | 261 pins, pass |
| Placement DRC violations | 0 | 0 |
| Unconnected routing items | 64 | 152 |

Both boards are **unrouted**. The DRC summary above is a placement check, not a
complete-board DRC pass. No fabrication files were generated. Electrical pin
roles are passive in the embedded draft symbols, so ERC is not used as evidence
of correct drive directions or power requirements.

The candidate connector mapping is derived from the current synth 72-pad
floorplan order and the pinned Run 2 package routing. Final GDS coordinate,
rotation, wire-bond, mated-height and delivered-run verification remain open.
The RP2040 hardware has not been powered or tested; its firmware HAL remains to
be ported. See README.md for the remaining release work and source provenance.
