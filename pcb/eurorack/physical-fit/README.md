# Physical-fit review — 26 October 2026

The current native board and faceplate passed their read-only checks:

- `faceplate/check.py`: sixteen shaft alignments, 32 NPTH faceplate holes, four paired standoff bores, standoff body clearance, export/source hashes and Gerber ZIP integrity.
- `audit_panel_controls.py`: pot lead nets, two 2.2 x 1.8 mm mounting slots per pot, scanner mapping, ADC connection and rear-only SMD placement.

These checks establish internal consistency. They do not establish that a purchased part fits its footprint or that the complete physical stack fits.

The full-size print pack is at `output/pdf/ssi-synth-physical-fit-check.pdf` in the repository root. It contains front-panel, front-PCB and mirrored rear-PCB views at native 1:1 scale, horizontal/vertical 100 mm calibration rulers, and a fourth page with the dry-fit and harness-metering procedure. PDF pages were rendered and visually checked. Print A4, Actual Size / 100%; confirm both rulers with a physical ruler before transferring positions. The extra white margins on each native plot do not change drawing scale.

The next physical proof is a bare main PCB plus faceplate and the actual parts. Before soldering or purchasing full assembly:

1. Match each purchased MPN/package/lead drawing to its footprint, including pin-1 view and plated/nonplated holes. Include every connector and the pot mounting tabs. Obtain the board shop's confirmation for the 2.2 x 1.8 mm mounting slots.
2. Fit all sixteen PTV09A-4020F-B103 pots, their 6 mm D-shaft knobs, four 12 mm M2.5 nylon spacers and the 2 mm panel. No forced shaft alignment or board bowing is acceptable. Pots are bushingless and do not hold the board with panel nuts.
3. Fit WQP518MA/PJ398SM mono audio jacks, PJ366ST stereo MIDI, Adafruit 5993 USB breakout and an exactly selected PANIC button. The button MPN remains open. Check fully inserted plugs, nut access, knob rub, wire bend space and shaft engagement.
4. Jack/button wired rear envelope must remain under 11 mm for the proposed 12 mm panel-rear/PCB-front gap. Adjust USB spacers to obtain plug engagement and at least 1 mm clearance between its rear solder joints and the main board. A 2D drawing cannot establish these Z clearances.
5. Meter every harness using actual cavity/pin numbers and an inserted plug. USB VBUS is sense/ESD only, not board 5 V. MIDI sleeve is unconnected. Verify rack key/stripe/pin 1. Full pinouts are in `../FRONT_WIRING.md` and the print pack.

A cardboard/plastic mock-up catches gross issues before ordering bare boards, but does not verify real drill tolerance, slot tooling or lead retention. A KiCad 3D view is useful only where exact, correctly positioned manufacturer models are present; approximate models cannot qualify the complete stack.

Physical fit remains **unqualified** until these checks have been performed on real parts. Electrical bring-up and audio/tuning tests are separate work. No fabrication/assembly order was placed, and no PCB/schematic geometry was changed by this review.
