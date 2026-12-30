# PCB interface and KiCad drafts

The existing-IC six-voice alternative lives in [discrete/](discrete/README.md),
with its feasibility proposal, native KiCad schematic and routed PCB prototype.

Native KiCad schematic and placement projects now live in [kicad/](kicad/README.md):
full Teensy 3.6 carrier and onboard RP2040 version. They are unrouted engineering
drafts, with a candidate Run 2 COB map checked against our physical pad order.

Minimal hookup: a Teensy 3.6 and the chip, with no regulator, level shifter,
oscillator or reset IC. [wafer_synth_board.svg](wafer_synth_board.svg) draws it;
`python3 pcb/schematic.py` regenerates it. Pads are named, not package pins:
the bond map is still open.

## KiCad motherboard (v1, unrouted)

`python3 pcb/kicad_gen.py` generates `pcb/kicad/ws1806_motherboard.*`
(schematic + placed, unrouted layout + project). Open the folder in KiCad 9/10,
run ERC/DRC, route, then fab.

What is in the layout (110 × 80 mm, 2-layer, bottom GND pour, 4× M3):

| Ref | Part | Notes |
|---|---|---|
| J1 | 70-pin 0.4 mm mezzanine, LCSC C19089262 (mates C19089236 on the COB) | pad geometry copied from wafer.space `run-1/motherboards` |
| U1 | Teensy 3.6 on female headers | footprint coords from XenGi `teensy.pretty`, nets by Arduino pin |
| FB1, C1, C2 | ferrite + 100 nF + 100 µF/10 V | USB 5 V from Teensy VIN → filtered +5V_A |
| R1/R2 | 1 kΩ / 2 kΩ | MISO 5 V → ~3.3 V divider into Teensy pin 12 |
| R3 | 390 kΩ 1 % | IREF → GND (10 µA master bias) |
| U2/R4/C3 | LM4040-2.5 (SOT-23) + 560 Ω + 10 µF | VREF shunt reference |
| C4/R5, C5/R6 | 10 µF + 100 kΩ per channel | DC block + bleed |
| J2/J3 | 6.35 mm (1/4 in) mono jacks, L/R | generic footprint — verify against your part before fab |

COB connector usage (edit `COB_MAP` in `kicad_gen.py` when the run mapping lands):

| J1 pin | Die signal | Net |
|---|---|---|
| 7, 8 | rst_n, clk | Teensy 9, 3 |
| 49, 51, 55, 48 | bidir[23,21,19,24] | SPI CS/SCK/MOSI/MISO |
| 29, 28 | an_0/an_1 (= analog[0,1]) | AUDIO_L/R |
| 27, 26 | in_0/in_1 positions | VREF, IREF — needs custom COB routing (stock default only breaks out an_0/an_1) |
| 9, 11, 19, 24, 44, 46, 54, 62 | supplies | +5V_A |
| 10, 18, 25, 45, 53, 61 | GND | GND |

Teensy pins used: 3 (10 MHz PWM clock), 9 (reset), 10/11/12/13 (SPI0),
VIN (USB 5 V source), GND. Everything else NC.

Still to do before fab: route in KiCad, confirm the 1/4 in jack footprint
against the ordered part, confirm the final run's COB pinout, add one 100 nF
per supply pin if there is room, and keep clock/SPI away from IREF/VREF/audio.

## Minimal hookup reference

| Chip pad | Connection |
|---|---|
| VDD/DVDD | Teensy VIN (USB 5 V) through a ferrite bead; 100 µF bulk, 100 nF at every supply pad |
| VSS/DVSS | ground plane shared with the Teensy |
| `clk` | Teensy pin 3: 10 MHz PWM from the firmware |
| `rst_n` | Teensy pin 9: held low while the clock starts, then released |
| `bidir[23]` CS_N, `[21]` SCLK, `[19]` MOSI | Teensy pins 10, 13, 11 directly |
| `bidir[24]` MISO | Teensy pin 12 through a 1 kΩ series / 2 kΩ to ground divider |
| `analog[2]` IREF | 390 kΩ 1 % to ground (sets the 10 µA master bias) |
| `analog[3]` VREF | LM4040-2.5 shunt reference, 560 Ω from 5 V, 10 µF |
| `analog[0]`/`[1]` AUDIO_L/R | 10 µF cap, 100 kΩ to ground after it, to a line input |

Every other signal pad is a no-connect.

For fabrication, use the wafer.space COB add-on: it supplies the die already
wire-bonded onto a small packaging PCB. Our board holds its mating connector;
a separate header adapter is optional. See [COB_INTEGRATION.md](COB_INTEGRATION.md)
for the delivery options, connection list and run-specific footprint requirements.
The MCU firmware now plays six-voice USB MIDI notes; see
[mcu/README.md](../mcu/README.md) for sustain, panic and optional tuning.

- **SPI levels:** the `bi_24t` pad input (CMOS mode) switches at about 1.45 V
  with 5 V DVDD (1.37–1.52 V across ff/ss at 27 °C, pad netlist in ngspice),
  so 3.3 V logic drives it directly. The chip drives MISO to 5 V, which the
  Teensy 3.6 does not tolerate, hence the divider.
- **Supply:** USB 5 V is within the 5 V devices' range. The VCO thresholds
  and pitch DACs both derive from VREF, so pitch does not follow VDD to first
  order; supply ripple still reaches the circuits through finite rejection.
  Add a regulator (with input headroom above 5 V) only if it is audible.
- **VREF** has no on-chip source. The 24 R-2R DACs draw roughly 1–2 mA from it
  (estimated), varying with their codes, so a resistor divider would sag and
  let voices modulate each other; the shunt reference holds it.
- **Audio:** each output is an on-chip line amplifier behind 470 Ω, at about
  2.5 V DC with roughly 0.5 Vpp per full-weight voice and up to ~2.2 Vpp for
  a six-voice chord, around consumer line level. It drives 10 kΩ and cable
  capacitance directly, so no preamp is needed. The coupling cap blocks the DC
  level (1.6 Hz into 10 kΩ); the 100 kΩ keeps it discharged so plugging in
  does not thump. Headphones still need a driver.
- Keep the clock and SPI routing away from IREF, VREF and the audio traces.
  The wrapper shares chip supplies; separate board routing does not create
  separate chip domains.
