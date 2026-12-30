# Routed Eurorack electrical prototype — 18 October 2026

The 127 × 112 mm, four-layer main PCB now includes protected Eurorack ±12V input, local 5V generation, rack-powered MCU rails, isolated MIDI input, separate stereo audio headers, a front SHIFT-switch header and one front USB-C breakout connection. The old edge USB-C socket is removed. Sixteen pots face the panel; all 493 SMD placements are on the rear. The provisional panel is 26 HP (131.78 × 128.5 mm), with five columns × three rows of controls plus the master pot.

Routing and export are complete: **zero DRC violations, zero opens, zero schematic parity differences and zero ERC violations**. The schematic, PCB and manifest agree on 522 components and 1,645 pin assignments across 17 sheets. See VALIDATION.md for the evidence and limits.

Current manufacturing files are in fabrication/: eurorack-routing-prototype-gerbers.zip, discrete-jlcpcb-bom-DRAFT.csv and discrete-jlcpcb-cpl.csv. The BOM/CPL contain the same 493 rear SMD references; discrete-hand-assembly.csv contains 16 pots and seven connectors. SSI parts remain included in the draft SMD upload files. See FABRICATION.md before requesting assembly.

J11 is now a keyed 10-pin rack-power input; no rack +5V or USB power is needed. Front USB-C, MIDI and audio sockets use hand-fitted panel hardware and short harnesses. Read FRONT_WIRING.md for pinouts and POWER_PLAN.md for the supply circuit. The panel drawing remains provisional: actual jack bodies, USB bracket, standoffs and pot-slot tooling need confirmation.

**An initial RP2354A firmware target now builds and generates a UF2**, with
shared allocation/MIDI code from the silicon firmware. See FIRMWARE_STATUS.md
and ../../mcu/ssi_rp2354/README.md. It is not flashed or bench-tested. DRC/ERC and
simulation do not establish finished audio, tuning, USB, supply or mechanical
performance; this remains an electrical prototype.

The authoritative routed design is discrete.kicad_pcb. No routing job remains active. routing/completed-layout.ses is the unchanged original full-route baseline, followed by the saved native rack-interface edits. The pre-rack board/export are preserved in layout-archive/pre-rack-interfaces/. The desktop reference in ../discrete is unchanged. Placement-generation scripts can replace routing; use a backup before rerunning them.

23 October 2026: the separate 26 HP PCB faceplate now uses four 12 mm M2.5 nylon standoffs and matching main-PCB holes. Printed clips are removed. Main-board and faceplate fabrication files are regenerated; existing signal routes and component positions are retained. See [faceplate assembly](faceplate/README.md). Physical spacer/knob/connector fit needs a dry fit.
