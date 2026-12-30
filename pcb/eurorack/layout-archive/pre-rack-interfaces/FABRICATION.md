# Ordering the current routing prototype

**Prototype only.** This board retains the existing electrical circuit, not the completed Eurorack conversion. Rack power conversion/protection, rack-powered MCU and final front MIDI/audio/USB interfaces still need implementation. Do not use a standard Eurorack ribbon on the old J11 header. Order this revision only if you intend to test that existing circuit with its documented external regulated supplies and USB arrangement.

For the current bare board, upload **fabrication/eurorack-routing-prototype-gerbers.zip** to [JLCPCB's PCB quote page](https://cart.jlcpcb.com/quote). Use “Add gerber file”; keep the ZIP intact. It contains four copper layers, two mask layers, two legend layers, outline, job metadata, and separate PTH/NPTH drill files. BOM and placement CSVs are uploaded separately for assembly.

Check these settings against the preview:

- FR-4; **127 × 112 mm; 4 layers; 1.6 mm** nominal thickness.
- Layer order F.Cu → In1.Cu → In2.Cu → B.Cu.
- Stackup **JLC04161H-3313**, outer copper 1 oz / inner 0.5 oz, as recorded in the project. Confirm availability with fabrication review.
- Green solder mask, white legend, ENIG; single PCB with routed outline, **no V-scoring**.
- Standard through vias, 0.20 mm drill / 0.45 mm diameter. Keep PTH and NPTH drill definitions separate.
- For the earlier quantity: 5 bare boards, optionally 2 assembled. Obtain a new live quote; no new cost has been confirmed.

The board uses 0.10 mm minimum traces and clearance and 0.30 mm copper-to-routed-edge clearance. See [JLCPCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/). A specific 90 Ω USB differential result has not been established for the final autorouted geometry; do not treat the stackup choice alone as impedance validation.

For a prototype assembly quote, choose the **bottom/rear side** and upload:

- `fabrication/discrete-jlcpcb-bom-DRAFT.csv`
- `fabrication/discrete-jlcpcb-cpl.csv`

Both contain the same 468 SMD references. `discrete-hand-assembly.csv` lists the 16 pots and J4/J10/J11 for hand soldering. SSI chips are still present in the draft SMD files; deselect those you intend to solder yourself consistently in the assembly order. The costed IC BOM is not the assembly upload file.

The BOM is a draft: 209 placements carry inherited LCSC candidates, with current stock, package and specification suitability unverified. Check all actual matched parts and polarized/QFN/USB orientations in JLC's placement preview. J3 retains the inherited +180° supplier correction; it has not been verified against the newly flipped rear-side assembly preview. Do not approve assembly using these CSVs without that preview review. Pot mounting-slot tooling and actual part/panel fit also require confirmation before fabrication approval.

The exact board/schematic/ZIP hashes are in fabrication/export_manifest.json. Re-export after any copper or schematic change using KiCad's bundled Python:

    /Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/eurorack/export_fabrication.py

The exporter blocks DRC, ERC, opens, parity and manifest failures before generating files. See VALIDATION.md for current results and limitations. JLCPCB's [ordering guide](https://jlcpcb.com/help/article/how-do-i-place-an-order) describes the upload and production-review process.
