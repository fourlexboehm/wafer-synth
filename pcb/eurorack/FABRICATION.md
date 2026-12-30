# Manufacturing the rack-powered electrical prototype

The current schematic/PCB include Eurorack power and front interface circuitry, and pass DRC/ERC/parity checks. The files below match the current native board. They are for an **unbench-tested electrical prototype**; an initial RP2354A firmware build is supplied but untested on hardware, and panel/harness fit and pot-slot tooling need confirmation.

Upload fabrication/eurorack-routing-prototype-gerbers.zip intact for the bare PCB. It contains four copper layers, two mask layers, two legend layers, outline, job metadata and separate PTH/NPTH drill files. Upload assembly CSVs separately.

PCB settings:

- FR-4, **127 × 112 mm, four layers, 1.6 mm** nominal thickness.
- Layer order F.Cu → In1.Cu → In2.Cu → B.Cu.
- Project stackup JLC04161H-3313, outer copper 1 oz / inner 0.5 oz; confirm availability with fabrication review.
- Green mask, white legend, ENIG; routed outline, **no V-scoring**.
- Through vias: 0.20 mm drill / 0.45 mm diameter. Keep PTH and NPTH definitions separate.
- Minimum trace/clearance 0.10 mm; copper-to-routed-edge 0.30 mm. See [JLCPCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/).
- Obtain a new quote for the earlier quantity of five bare boards, two assembled. No new cost is confirmed.

For a rear-side assembly quote, upload:

- fabrication/discrete-jlcpcb-bom-DRAFT.csv
- fabrication/discrete-jlcpcb-cpl.csv

Both contain the same 493 bottom SMD references. fabrication/discrete-hand-assembly.csv lists 16 pots and J3/J4/J11/J12/J13/J14/J15 for hand fitting (23 placements). SSI chips remain in the draft SMD files; consistently deselect any you choose to fit yourself in the assembly order. The costed IC BOM is not the assembly upload file.

The BOM is a draft: 303 placements carry catalog LCSC candidates, with live stock, preferred/basic classification, package/specification suitability and supplier rotations unverified. Review actual matches and polarized/IC orientations in the assembly preview. J3 is now a JST PH hand-fitted header, so the previous +180° USB-C supplier override is removed. The USB-C breakout and panel audio/MIDI jacks are separate hand-fitted hardware; see sourcing/panel_hardware.csv and FRONT_WIRING.md.

Before fabrication approval, confirm the pot mounting-slot process (current slots 2.2 × 1.8 mm) and the actual pot/panel/standoff/jack fit. The panel drawing is provisional. USB routing plus harness are not qualified for 90 Ω differential impedance merely by the stackup selection. Bench tests must establish supply, startup, thermal and audio performance. See VALIDATION.md for exact completed checks and FIRMWARE_STATUS.md for firmware status and remaining hardware checks.

Current board/schematic/Gerber hashes are in fabrication/export_manifest.json; ZIP CRC, assembly counts and CSV hashes are in routing/release_checks.json. After any source change, regenerate with:

    /Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/eurorack/export_fabrication.py

The exporter blocks DRC, ERC, connectivity, parity, manifest, controller, hold-buffer, panel-control, routing, rack-interface and physical-spacing failures before creating manufacturing files. The previous pre-rack board and files remain in layout-archive/pre-rack-interfaces/.

19 October 2026: sourcing substitutions applied; board values, schematics, BOM and Gerber ZIP regenerated. Zero DRC/ERC/parity/opens; exported fabrication geometry and CPL are unchanged.

19 October voice revision: 20.5 mV filter drive, broader cutoff control and lower voice output gain applied. Board, BOM and exports regenerated. See ../../analog/discrete_ssi/README.md for simulation outcomes: signal-path stress checks pass within their functional models, while pitch-hold sensitivity and hardware end-to-end performance remain unqualified.

20 October mute correction: R214 is 560 Ω 1% (C23204); Q1 is AO3400A
(C20917), both listed as JLC Basic at lookup. Current native values and BOM
include the correction. Geometry and CPL remain unchanged. Six mute-model
checks (including 48 corners) and 13 firmware/control integration checks pass;
physical noise, pitch stability, startup and mute performance remain untested.

Standoff revision: use the regenerated Gerber ZIP with four 2.7 mm NPTH mounting holes MH1–MH4, matching the separate PCB faceplate. The assembly component count is unchanged; these board-only mechanical holes are excluded from BOM/CPL. Ground planes are refilled around the new holes.
