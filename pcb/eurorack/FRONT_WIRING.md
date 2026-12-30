# Front-panel connections

The 16 pots remain directly on the main PCB. MIDI, stereo audio, USB-C and SHIFT use hand-fitted panel parts and short harnesses. All main-board SMD remains on the rear; the old edge USB-C socket and old J10 stereo header are removed.

| Main-board connector | Pin | Wire destination |
|---|---|---|
| J3, JST PH 4-way | 1 | Front USB-C breakout VBUS (sense/ESD only) |
| J3 | 2 | D− |
| J3 | 3 | D+ |
| J3 | 4 | GND |
| J12 | 1 / 2 | Left audio TS jack tip / sleeve |
| J13 | 1 / 2 | Right audio TS jack tip / sleeve |
| J14 | 1 / 2 | MIDI TRS Type A ring / tip |
| J15 | 1 / 2 | Momentary SHIFT contact / GND |

USB reference front part: [Adafruit 5993 vertical USB-C breakout](https://www.adafruit.com/product/5993), which includes separate 5.1kΩ CC terminations. Only its VBUS, D−, D+ and GND pads connect to J3; leave SBU/CC pads unconnected. A different panel USB-C assembly must support USB 2.0 data and have equivalent independent CC1/CC2 terminations. Do not use an unqualified four-wire USB-C pigtail with floating CC pins. Keep the harness short (target ≤100mm), use a shielded USB 2.0 cable/twisted data pair, and preserve D+/D− polarity. J3 pin numbering is the PCB footprint numbering; confirm crimp cavity numbering against the connector drawing rather than wire colours. VBUS must never connect to +5V_D, +5V_A or +3V3.

MIDI follows [Type A mapping](https://midi.org/updated-how-to-make-your-own-3-5mm-mini-stereo-trs-to-midi-5-pin-din-cables): ring = DIN pin 4, tip = DIN pin 5. The MIDI input sleeve is deliberately **unconnected**. Use an insulated panel jack and do not bond its sleeve/ring/tip to the audio sleeves or metal panel. The H11L1 input and reverse diode remain on the isolated current-loop side. No MIDI output is provided.

Audio outputs retain the existing AC coupling, 100Ω series resistance and line-output gain. They are stereo line outputs, not headphone drivers, and no fixed Eurorack amplitude is claimed. Use separate mono TS panel jacks, with tip/sleeve wired to their matching header. Leave any jack switch terminals unconnected. Shielded audio wiring is preferable near the buck converter. The SHIFT switch is normally open; firmware enables the GPIO12 pull-up and debounces it.

The separate 26 HP PCB faceplate is in `faceplate/`, with native KiCad source,
Gerbers, labeled preview and matching M2.5 main-PCB mounting holes. It places OUT L,
OUT R, MIDI, USB DATA and PANIC on the bottom row. PANIC is the current firmware
function of the J15 input previously called SHIFT. It uses the vertical
Adafruit 5993 on four insulating spacers; the earlier horizontal 4090 needs a
different bracket and is not the released faceplate mounting pattern.
See `faceplate/README.md` for the selected jack families, required wiring and
rear envelope, standoff height and dry-fit gate. The faceplate and standoff assembly
are generated and checked, but physical knob/connector fit is not qualified.

Rear power: J11 is a keyed 2×5 Eurorack header. Pins 1/2 are −12V (red stripe), 3–8 are GND, 9/10 are +12V. No rack +5V or bus CV/gate is used. The IDC housing overhangs the PCB top by about 2mm within the panel outline; allow rear clearance for the mating ribbon connector. Confirm the cable's red stripe, key and pin 1 before powering the prototype.
