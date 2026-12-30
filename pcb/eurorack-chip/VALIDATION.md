# Validation — 26 October 2026

The authoritative layout is `wafersynth.kicad_pcb`. It is a routed engineering
prototype, with two filled internal ground planes and outer-layer signal routes.
There are 125 schematic/BOM components and four board-only mounting holes.
The source discrete design was read without modification.

| Check | Result |
|---|---|
| KiCad 9.0.7 native DRC | **0 violations**, including warnings |
| Unconnected items | **0** |
| Schematic/PCB parity | **0 differences** |
| Native ERC | **0 violations** |
| Schematic / PCB / intended manifest | **125 components, 473 pin assignments agree** |
| Board outline vs current discrete source | Exact edge geometry match, 127 × 112 mm |
| Retained part placement | **97 poses match**, including four mounting holes |
| Pots | All sixteen retain position, angle and side |
| J3/J4/J11/J12/J13/J14/J15 pinouts | Unchanged |
| USB routing | Exact source copper geometry restored after SES import |
| Signal layer use | F.Cu/B.Cu only; In1.Cu/In2.Cu ground planes |
| Generator / helper Python sources | Compile successfully; layout generator executed |

Evidence is in `routing/drc.json`, `routing/erc.json`,
`routing/layout-audit.json`, `mechanical-compatibility.json` and `connections.json`.
The source PCB SHA-256 is
`3fdf62e8d7127e2dc7f2bb1f5569b3bc3b512c65e1b261abbe98057d9cbabf2f`.

The retained `routing/wafersynth.ses` is the autorouter baseline. Native finishing
bridges its remaining SCLK connection, improves drill clearance and restores the
original USB primitives. Use the native PCB as the final geometry.

## Scope and limitations

These checks verify geometry and connectivity. The embedded engineering symbols
have passive pin types, so ERC cannot verify electrical drive directions or rail
compatibility. Explicit pin-contract checks cover the MCU, COB and external
connectors, but are not a complete electrical design review.

Before fabrication, confirm the actual delivered COB bond map, orientation,
connector part/mated height and package body envelope. Its pin map remains the
candidate physical Run 2 map, not an accepted bond drawing for delivered silicon.
Chip full-die signoff and silicon characterization remain dependencies.

This first routing retains all existing controller placements. Crystal-loop
parasitics, the clock fanout and reference/bias routing still need a focused
mixed-signal layout review before a fabrication release. The current XIN routing
is about 36.6 mm including branches and five vias; the IREF and VREF nets are
about 34.1 mm/three vias and 47.6 mm/two vias including local branches. Ground
planes do not replace oscillator-startup and analog-noise qualification.

Measure rail load, buck ripple, 2.5 V reference loading, pitch drift, noise/THD,
line-output headroom and power-on/off transients. Chip line output lacks the
SSI version's master attenuation stage. The 3.3/5 V divider and AHCT timing need
bench verification at operating rail limits. No fabrication or assembly files
are released and no hardware is claimed tested.

The GPIO contract is documented in README.md. A matching RP2354A silicon firmware
backend is still required; the discrete SSI firmware is not compatible with this
board's control outputs. Panel/knob fit remains subject to the same physical
stack qualification as the existing faceplate.
