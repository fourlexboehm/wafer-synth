# Connecting the delivered synth to the Teensy board

The silicon order and board assembly are separate purchases.

| Order option | What arrives | What we build |
|---|---|---|
| Base wafer.space slot | Bare silicon dies | A packaging/wire-bonding solution and carrier |
| Slot + COB add-on | Die attached and wire-bonded to a small PCB, protected by epoxy | Carrier PCB with the mating connector, Teensy, references and audio connectors |

For this prototype, choose the COB add-on. The packaging PCB is supplied already
assembled. The synth carrier can mate directly to it; a separate adapter is not
required. A breakout-to-headers adapter is optional for breadboard debugging.
The COB is the packaged synth component, not the complete USB MIDI instrument.

wafer.space's Run 1 examples include a half-height `1x0p5-cob` variant. Their
documented connector pair is 70-pin, 0.4 mm pitch, LCSC C19089236 and C19089262.
The repository explicitly says connector choices, dimensions and pinouts are
run-specific. Use the actual order's drawings and pinout; do not assign Run 1
connector pins to this synth by assuming similarly named pads have identical
positions.

Our logical carrier connections are:

| Synth pad | Carrier connection |
|---|---|
| VDD/DVDD and all ground pins | Filtered USB 5 V and common ground; local decoupling |
| CLK | Teensy 3, 10 MHz PWM, direct |
| RST_N | Teensy 9, direct; hardware pull-down |
| bidir[23] CS_N | Teensy 10, direct; hardware pull-up to 3.3 V |
| bidir[21] SCLK | Teensy 13, direct |
| bidir[19] MOSI | Teensy 11, direct |
| bidir[24] MISO | 1k series to Teensy 12, 2k from Teensy 12 to ground |
| analog[2] IREF | 390k 1% to ground |
| analog[3] VREF | LM4040-2.5, 560 ohm feed from 5 V, 10 uF bypass |
| analog[0], analog[1] | L/R through 10 uF coupling caps, 100k bleeds, line connector |

The board uses direct 3.3 V inputs under the specified ~2 V switching interface.
No external level-buffer ICs are required in this board design. Do not expose the
Teensy input to the synth's undivided 5 V MISO.

Before routing, import the selected run's mating footprint, connector orientation
and pin map; verify the half-height die bond map against `src/chip_top.sv` and
`librelane/slots/slot_1x0p5.yaml`. Add the carrier connector to the BOM and assembly
quote. The existing SVG draws logical wires, not a fabricated carrier or adapter.

Sources checked 11 October 2026:

- [Delivery and COB pricing](https://wafer.space/)
- [Packaging process: die, wire bonds and epoxy](https://wafer.space/news/chip-on-board-progress)
- [COB repository and example carrier boards](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/blob/main/README.md)
- [Run 1 connector references and run-specific warning](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/blob/main/run-1/README.md)
