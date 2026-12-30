# COB mapping review — 26 October 2026

**PASS at the design-source level.** The current chip RTL and 72-pad slot order,
published Run 2 half-height package copper, saved map and all 70 J20 PCB pads
agree. There is no pin-map correction required by this audit.

| Function | J20 connector pin | Physical die pad |
|---|---:|---:|
| VREF | 16 | 66 |
| IREF | 17 | 65 |
| Right audio | 20 | 64 |
| Left audio | 21 | 63 |
| MISO | 48 | 33 |
| CS active low | 49 | 32 |
| Clock | 50 | 31 |
| SPI clock | 51 | 30 |
| Reset active low | 52 | 29 |
| MOSI | 55 | 28 |

Eight connector supply contacts map to +5V_A and six ground contacts to GND;
unused signal contacts match explicit no-connects. The audit reconstructs the
mapping from package net connectivity, rather than merely asserting the saved
CSV against itself. It also checks SPI indices in `chip_top.sv` and analog roles
in `chip_core.sv` against the carrier's actual PCB pad nets and manifest.

The generic package's original clock/reset names are not the synth functions:
this chip moves those inputs to the east edge. Generic connector pins 7/8 are
unused; the synth clock/reset are 50/52. This is why old conceptual hookup
instructions must not supply purchasing/manufacturing pin assignments.

The current upstream packaging repository HEAD is still
`5cb466897372ac6c9df03142287858c1c8b1c9a7`; the fetched Run 2 PCB is byte-identical
to our pinned reference. No Run 3 package appears in that published tree at this
review. [Published package source](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/blob/5cb466897372ac6c9df03142287858c1c8b1c9a7/run-2/1x0p5-cob/mezzanine-1x0p5.kicad_pcb).

## Nix tools and remaining scope

`nix develop --offline` succeeds. KLayout 0.30.12, OpenROAD, Netgen and Magic
all resolve, and `import klayout.db` succeeds in the shell. These tools have not
been removed. This review did not install tools, change the Nix lockfile or
start a full silicon implementation run.

No retained final chip GDS/DEF/ODB or project PDK was found in this checkout;
searches of the accessible GitHub workspace and local cache did not recover the
chip outputs. Consequently this audit does **not** claim final placed pad-center,
orientation, metal-opening or bond-wire verification. Those need the actual
chip delivery GDS/DEF and selected run's packaging drawing. Physical manufactured
bond continuity also requires package testing. A full implementation rebuild
would additionally need the PDK and generated analog macro views restored.

So the earlier 'verify COB map' caveat can now be narrowed: the source mapping
to the published Run 2 package is verified. Confirming the delivered run/package
and final placed silicon remains separate from that successful check.

Run `python3 audit_cob_mapping.py` to reconstruct and verify the mapping again.
Evidence is saved in `routing/cob-mapping-audit.json`. This script contacts the
published package repository read-only; it does not regenerate the design.
