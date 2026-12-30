> Current update: 6.8nF ±5% C3830378 accepted for the prototype and 26.5kΩ replaced by 26.7kΩ ±0.1% C728587. Source, schematic, board values and draft upload BOM updated. See TOLERANCE_REVIEW.md for calibration and filter variation. Older candidate notes below are historical.

> Historical RP2040 sourcing research. Current RP2354A revision removes U3 and corrects the crystal to CL10pF with 15pF load capacitors; see FABRICATION.md.

# Unmatched assembly parts — research 2026-10-12

Exact matching codes for the 3.9nF caps, 499k/50k resistors, J3, Q1, U13, SW1 and Y1 were added to assembly_plan.json and the draft upload BOM on 2026-10-12. Distributor stock does not confirm JLCPCB assembly inventory. The 6.8nF ±5% candidates and SSI listings remain unapproved. No circuit or footprint changes were made.

| Board group | Candidate / action | Qualification |
|---|---|---|
| C79 C98 C117 C136 C155 C174, 3.9nF | Murata GCM1885C1K392GA16D, C17429306 | JLC lists 0603, C0G, ±2%, 80V: matches requested electrical specification; check assembly availability. https://jlcpcb.com/partdetail/18558496-GCM1885C1K392GA16D/C17429306 |
| C86–C88 C105–C107 C124–C126 C143–C145 C162–C164 C181–C183, 6.8nF | KEMET C0603X682J5GAC7867, C3830378 | JLC lists 0603 C0G 50V ±5%. Fails existing ±2% requirement; prototype candidate only after accepting/reviewing filter variation. https://jlcpcb.com/partdetail/KEMET-C0603X682J5GAC7867/C3830378 |
| Same 6.8nF group | TDK C1608C0G2A682JT000E, C2939039 | 0603 C0G 100V ±5% alternative; same tolerance caveat. https://www.lcsc.com/product-detail/C2939039.html |
| J3 | HRO TYPE-C-31-M-12, C165948 | Original named footprint family; verify exact mechanical drawing. https://www.lcsc.com/product-detail/C165948.html |
| J4 J11 | 1x4 straight through-hole male header, 2.54mm pitch | Hand assembly is straightforward. Check body height/pin length and J11 current capacity. No exact supplier code verified. |
| J10 | 1x3 straight through-hole male header, 2.54mm pitch | Hand assembly; no exact supplier code verified. |
| Q1 | Diodes 2N7002-7-F, C85049 | Same named transistor class, SOT-23; verify G/S/D pin mapping and mute operation at actual gate drive. https://www.lcsc.com/product-detail/C85049.html |
| R65 R88 R111 R134 R157 R180, 26.5k ±0.1% | No exact match verified | Nonstandard value. 26.7k is +0.7547% nominal and changes oscillator scale; requires engineering review and tuning calibration, not a silent swap. TE RQ73C1J26K7BTD is a documented 0603 ±0.1% search candidate; no assembly code verified. |
| R66 R89 R112 R135 R158 R181, 499k ±0.1% | Yageo RT0603BRD07499KL, C515607 | 0603 ±0.1%, 25ppm/°C. https://www.lcsc.com/product-detail/chip-resistor-surface-mount_yageo-rt0603brd07499kl_C515607.html |
| R76 R99 R122 R145 R168 R191, 50k ±0.1% | Yageo RT0603BRD0750KL, C861451 | 0603 ±0.1%, 25ppm/°C. https://lcsc.com/product-detail/Chip-Resistor-Surface-Mount_YAGEO_C861451.html |
| SW1 | E-Switch TL3342F160QG | Same footprint family, exact force/height to review; LCSC C2886898 exact MPN verified; assembly availability remains to be checked. https://www.e-switch.com/product/tl3342-series-low-profile-smt-tactile-switch/ |
| U3 | Winbond W25Q16JVSNIQ, C2456211 | Narrow SOIC variant candidate. Existing W25Q16JVSSIQ is 208mil body and does NOT match existing 3.9mm body footprint. Verify SN package drawing and pinout before updating BOM. https://www.lcsc.com/product-detail/C2456211.html ; wide original https://www.lcsc.com/product-detail/C82317.html |
| U13 | TI DAC80501ZDGSR, C1852033 | Exact MPN listing; TI confirms DGS 10-pin VSSOP. https://www.lcsc.com/product-detail/C1852033.html ; https://www.ti.com/product/DAC80501/part-details/DAC80501ZDGSR |
| U24 U28 U32 U36 U40 U44 | SSI2131 JLC listing C9900051822 | Listing is sparse; confirm manufacturer/order suffix and actual SOIC-16 dimensions. Official manufacturer order code is SSI2131SS-TU, 16-lead SOP, JEDEC MS-012-AC. Some retailers abbreviate this to SSI2131S-TU. https://jlcpcb.com/partdetail/SoundSemiconductor-SSI2131/C9900051822 |
| U26 U30 U34 U38 U42 U46 | Keep SSI2144SS-TU | No JLC entry verified; preorder/consignment if available, or hand assemble. Exact part available through specialist suppliers; no drop-in generic alternative established. https://cabintechglobal.com/ssi2144 ; https://www.soundsemiconductor.com/downloads/ssi2144datasheet.pdf |
| U48 U49 | SSI2164 JLC listing C9900088938 | JLC lists SOIC-16; confirm original manufacturer and S-TU suffix before purchasing. https://jlcpcb.com/partdetail/JLCPCBAssembly-SSI2164/C9900088938 |
| Y1 | SOSET 3225 12M 18PF 20PPM, C6071564 | Matches declared 12MHz/18pF/3225-4P target; verify ESR, drive level and pin mapping against RP2040 circuit. Original Abracon ABM8-272-T3 actually specifies CL=10pF, contradicting board's 18pF label. https://www.lcsc.com/de/product-detail/Crystals_SST-3225-12M-18PF-20PPM_C6071564.html ; https://datasheet.lcsc.com/datasheet/pdf/d5520a242c89eeaef42f6496027f72da.pdf?productCode=C20625731 |

Retain C0G for timing/filter capacitors. Larger voltage ratings are acceptable when
package and other parameters match. A ±5% part is not an exact substitute for ±2%.
Any footprint changes require rerouting/validation and new Gerbers/CPL.
