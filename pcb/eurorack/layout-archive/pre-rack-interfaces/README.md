# Routed single-board prototype — 18 October 2026

The existing synth circuit is routed on a **127 × 112 mm, four-layer PCB** with sixteen front-facing pots and all 468 SMD components on the rear. The provisional panel is 26 HP (131.78 × 128.5 mm), with five columns × three rows of controls and a separate master control.

**This is a routed prototype of the existing circuit, not a completed Eurorack module.** Rack power conversion/protection, rack-powered MCU, self-powered USB/VBUS handling, front stereo jacks and MIDI receiver are not implemented. J10/J11 remain the old output/power headers; USB and BOOTSEL/reset remain rear service parts. A further panel button is only a concept. Do not connect a standard Eurorack power ribbon directly to J11.

Routing and native validation are complete: zero DRC violations, zero unconnected items, zero schematic parity differences, and zero ERC violations. All 493 components and 1,582 pin assignments agree with the manifests. These checks do not establish analog performance, USB impedance, mechanical fit or working firmware.

The saved router session is `routing/completed-layout.ses`; the cleaned native board is `discrete.kicad_pcb`. No routing job remains active. `fabrication/eurorack-routing-prototype-gerbers.zip` contains the current bare-board manufacturing files. See FABRICATION.md for upload settings and assembly limitations, and VALIDATION.md for checks.

All sixteen pots are panel-facing F.Cu; all SMD parts are B.Cu. The 16 pots and J4/J10/J11 are excluded from the draft JLC assembly files for hand soldering. Rear power/interface footprint reserves remain available, but routing now passes through those areas and must be revised when those circuits are added. Pot slots, shaft/panel height, solder access and module depth still require physical fit checks.

Layout optimization history is in LAYOUT_REVIEW.md. Desktop reference files remain in ../discrete and were not changed by this export. Do not run placement-generation scripts on this routed board without a backup: they replace placement/routing.
