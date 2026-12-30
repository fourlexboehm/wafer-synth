# Native KiCad board projects — draft A

Open `teensy36/teensy36.kicad_pro` or `rp2040/rp2040.kicad_pro` in KiCad 9.
Both include editable native schematics, PCB files, local footprint libraries,
BOM CSVs and a machine-readable connection manifest. These are engineering
**drafts, not fabrication releases**. No Gerbers or assembly orders are supplied.

| Variant | MCU | Outline | Copper layers | Status |
|---|---|---|---|---|
| teensy36 | Full Teensy 3.6 on two 24-pin socket rows, 15.24 mm apart | 80 × 60 mm | 2 | Prototype schematic and placement draft; unrouted |
| rp2040 | RP2040 QFN with 2 MB QSPI flash | 70 × 62 mm | 4 | Production schematic and placement draft; unrouted |

The Teensy module is rotated horizontally to keep the prototype compact.
The layouts reserve the COB body rather than only the mating connector pads.
Final enclosure, jack selection and routing may change the dimensions.

The common circuit includes direct 3.3 V clock/SPI/reset inputs, a 1k/2k MISO
divider, reset pull-down, CS pull-up, ferrite supply filter, 2.5 V LM4040 reference,
390k bias resistor, AC-coupled stereo line outputs and test points. There are no
AHCT/LVC translators. The line output is a three-pin header in this revision;
selecting an enclosure and jack will determine the final connector footprint.

The production version adds USB-C device connectivity with separate 5.1k CC
pull-downs, AP2112K 3.3 V regulation, RP2040 internal 1.1 V regulator connections,
local decoupling, 12 MHz crystal, 27R USB resistors, BOOTSEL/reset buttons and SWD.
USB host MIDI is not included. A HAL/USB MIDI adapter for RP2040 remains to be
implemented and tested; the shared MCU application is already portable C++.
Configure a suitable PLL/PWM or clock output for an exact 10 MHz synth reference.
The prototype Teensy adapter remains the validated firmware target.

## COB connector and physical pad mapping

The physical reference is wafer.space's published **Run 2 `1x0p5` COB**, and the
mating footprint is extracted from its published Run 1 motherboard. Both are
pinned to upstream commit `5cb466897372ac6c9df03142287858c1c8b1c9a7` in `reference/`.
The upstream sources use KiCad 10; the generated carrier projects use KiCad 9.
Reference files are source material, not carrier files to edit in KiCad 9.
There is no published Run 3 design in that upstream tree as checked 11 Oct 2026.
The mating part is HC-PBB40C-70DS-0.4V-3.0-02; the COB side uses
HC-PBB40C-70DP-0.4V-02. Confirm the ordered connector suffix and mated height.

`cob-pin-map.csv` records connector pin -> reference physical die pad -> our
silicon pad -> carrier function. **Do not copy the generic COB signal names.**
The synth deliberately moves clock/reset from the south to the east:

| Function | Connector pin | Physical die pad | Generic package name |
|---|---|---|---|
| CLK | 50 | 31 | bidir_22 |
| RST_N | 52 | 29 | bidir_20 |
| CS_N | 49 | 32 | bidir_23 |
| SCLK | 51 | 30 | bidir_21 |
| MOSI | 55 | 28 | bidir_19 |
| MISO | 48 | 33 | bidir_24 |
| AUDIO_L | 21 | 63 | an_0 |
| AUDIO_R | 20 | 64 | an_1 |
| IREF | 17 | 65 | an_2 |
| VREF | 16 | 66 | an_3 |

The mapping generator reads `librelane/slots/slot_1x0p5.yaml`, reverses north/west
pad sequences into physical pad-number order, and joins against the reference
package's actual copper net mapping. All silicon supply pads go to filtered 5 V;
all grounds go to GND. In particular, the generic names `VDD_CORE` and `PWR_AUX`
do not imply different voltages in this synth: its VDD and DVDD are tied.

This is a candidate physical correspondence, not final bond-map acceptance:
check the final chip GDS pad coordinates/order against the packaging drawing,
package rotation and pin-1 view. Verify that the delivered run uses this same
footprint/pinout. The COB body dimensions and clearance envelope must be checked
before board fabrication; the draft reserves the published Run 2 16 × 14 mm COB body around its connector, with a provisional assembly courtyard.

## Before releasing boards

Finish routing and ground planes, then run full DRC/ERC and schematic/PCB net
consistency checks. Resolve connector/body clearance, USB routing/ESD protection,
USB current budget and attachment/inrush requirements. The common supply bulk
cap is 10u in this draft rather than the earlier 100u hookup; the complete USB
load still needs checking. Confirm capacitor effective capacitance under bias,
reference bias/load margin and MISO voltage/timing across tolerances. Select
purchasable manufacturer part numbers for passives and verify connector,
crystal and shunt-reference footprints against those parts.

The schematic uses embedded pin-labelled symbols for self-contained portability.
Their pins are currently passive: an ERC pass alone would not validate electrical
pin directions or voltage compatibility. Connectivity is checked separately
against each PCB pad. Neither a clean placement DRC nor software simulations
prove hardware operation or mass-production readiness.

## Regeneration

On this macOS KiCad installation:

```sh
/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/kicad/generate.py
```

This **overwrites** both generated schematics/placements and discards manual
routing. Edit the native KiCad projects directly for subsequent board work;
use regeneration only when deliberately rebuilding the placement draft.
Use `check.py` with both KiCad-exported netlists to verify schematic/PCB pin assignments.

Sources:

- [wafer.space packaging repository](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/tree/5cb466897372ac6c9df03142287858c1c8b1c9a7)
- [RP2040 hardware design guide](https://datasheets.raspberrypi.com/rp2040/hardware-design-with-rp2040.pdf)
- [PJRC Teensy 3.6 pin assignments](https://www.pjrc.com/teensy/card9a_rev1.pdf)
- [PJRC Teensy dimensions](https://www.pjrc.com/teensy/dimensions.html)
