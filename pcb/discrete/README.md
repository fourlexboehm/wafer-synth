# Desktop Rev D — revised engineering prototype

**Current design:** see [DESKTOP_REV_D.md](DESKTOP_REV_D.md),
[validation](VALIDATION.md), [fabrication](FABRICATION.md) and
[desktop firmware](firmware/README.md). This directory is not the newer Eurorack
PCB. The old four-pin power cable and Eurorack UF2 are not compatible defaults.

Rev D changes the loaded mute, filter drive/range, voice headroom, critical
placement/routing, USB ESD, mounting supports and the keyed analog connector.
Procurement, mechanical dry fit and all hardware/audio qualification remain
mandatory. Do not interpret a DRC/model/build pass as a working-synth guarantee.

---

## Historical pre-review documentation (superseded where it conflicts with Rev D)

> Current hybrid-buffer and 16-pot revision routed and exported on 12 October 2026: 493 components, 487 assembly placements; zero DRC, ERC, opens or schematic parity issues. See VALIDATION.md.


# Discrete six-voice synth — routed prototype

Open **discrete.kicad_pro** in KiCad 9. This project lives in `pcb/discrete/`
and replaces the custom die; it has no COB connector.

This is an editable engineering schematic and **routed PCB prototype**.
Component values are starting design values. Hardware operation, pitch range,
noise, thermal performance and power sequencing have not been validated.
A bare-board Gerber/drill package is included in `fabrication/`. No assembly or
production qualification is included; prototype bench validation remains necessary.

## Implemented circuit

- Onboard RP2354A with 2 MB in-package flash, 12 MHz crystal, USB-C device connector, BOOTSEL,
  reset, SWD and MCU supply decoupling, with an external 1.1 V core LDO.
- One DAC80501Z in 10-pin VSSOP, SPI mode, with its internal reference buffered
  for the six oscillators. A second amplifier buffers the shared DAC charging bus.
- Three TMUX1108 demultiplexers, 24 separate 10 nF C0G hold capacitors and six
  OPA4192 quad buffers. Pitch buffers have gain 2.4; amplitude buffers gain 1.32;
  cutoff and resonance buffers have unity gain.
- Six SSI2131 VCOs with timing, exponential-scale, linear-frequency, high-frequency
  tracking and compensation components; six independent TMUX1204 four-way waveform multiplexers.
- Six SSI2144 four-pole low-pass filters with separate filter-state capacitors,
  cutoff scaling, resonance current resistors and filter-to-VCA coupling.
- Two SSI2164 quad VCAs: six voice channels plus two stereo master-mute channels.
  Each voice has a current-to-voltage output amplifier. Fixed resistor panning,
  stereo summing amplifiers and AC-coupled line outputs follow.
- Two 74HC595 shift registers provide independent two-bit waveform selection.
  A 74LVC14 conditions oscillator pulse outputs for RP2354A tuning measurements.
- Hardware master attenuation defaults to approximately 100 dB from an analog
  +5 V divider. AUDIO_RUN drives a 2N7002 to bring the master VCA controls to
  ground after firmware initializes all held controls. This is attenuation,
  not a galvanic output disconnect or a guarantee of pop-free power sequencing.

The simpler SSI2131 and SSI2144 options were selected for this first draft.
Compared with the chip proposal, filter LP/BP/HP selection is replaced with
four-pole low-pass, pulse width is fixed at 50%, and stereo pan is fixed.
SSI2130 and SSI2140 require different pinouts, footprints and supporting circuits;
they are not drop-in alternatives in these files.

## Sheets and files

The top-level schematic links 14 subsystem sheets: controller, control logic,
DAC/reference, three hold banks, six voices, VCA/output and analog power.
Global labels connect sheets. Components use embedded pin-labelled package
symbols and bundled local footprints, matching the existing carrier convention.
Their schematic pin types are passive: **ERC cannot establish correct electrical
drive directions or supply compatibility**. The separate connectivity check
compares every schematic pin against PCB pads and the manifest.

The board is 190 × 190 mm on four copper layers. Signals and power use the
outer layers; In1.Cu is a continuous GND reference. In2.Cu carries GND copper
and one tuning-input escape (`TUNE_3`). Both GND pours are filled. Local ground
vias shorten capacitor return paths. C104 is rotated to align its filter-pole
connections. Native DRC, ERC and schematic/PCB parity report zero issues.

Use **JLC04161H-3313**, 1.6 mm nominal, 1 oz outer / 0.5 oz inner copper,
with the stackup recorded in the board and Gerber job. The USB pair uses 0.16 mm
traces and 0.24 mm spacing over In1.Cu; JLCPCB's calculator gives 0.161 mm for
90 Ω. See `FABRICATION.md` for ordering settings and validation scope.

- `fabrication/discrete-jlcpcb-bom-DRAFT.csv`: main assembly BOM, matched to the CPL.
- `sourcing/bom.csv`: individual component list with package footprints; purchasing MPNs
  and passive tolerances/voltage ratings still need a procurement review.
- `connections.json`: intended electrical net for each physical component pin.
- `groups.json`: component membership in each subsystem.
- `WaferSynth.pretty/`, `fp-lib-table`: bundled project-local footprints.
- `generate.py`: rebuilds generated files and applies `place.py`; refuses to overwrite a routed PCB.
- `place.py`: reapplies circuit-based placement without rebuilding the schematic; refuses routed boards.
- `placement.svg`: historical placement-only preview.
- `routing.svg`, `routing.png`: current outer-layer routing preview.
- `fabrication/discrete-prototype-gerbers.zip`: bare-board prototype Gerbers and drills.
- `routing/drc.json`, `routing/erc.json`: native KiCad validation reports.
- `routing/geometry_audit.json`: conductor dimensions, layer use and critical-net lengths.
- `placement_report.json`: subsystem regions and bypass capacitor pad distances.
- `check.py`: verifies exported netlist and PCB against the connection manifest.
- `DISCRETE_SYNTH_PROPOSAL.md`: original feasibility proposal, retained for context.
  Its SSI2140 recommendation differs from this draft's chosen SSI2144 circuit.

## Supplies

USB VBUS feeds the MCU's 3.3 V regulator only. J11 is the analog power connector:
**pin 1 = +12 V, pin 2 = GND, pin 3 = -12 V, pin 4 = regulated +5 V**.
All grounds are common. Analog +5 V is separate from USB VBUS and must stay
within the SSI2131 positive-supply limits. The external power source and its
regulators are outside this draft. Do not apply +12 V to the +5 V pin.

SSI2131 positive supply is +5 V; its negative supply, filters, VCAs and op amps
use the external bipolar rails. Analog currents and RP2354A/USB power limits
must be measured and budgeted before release. USB ESD protection, connector
mechanics, reference startup and fault sequencing remain review items.

## Firmware contract

| RP2354A GPIO | Function |
|---|---|
| 0, 1, 2, 3, 26, 5 | Oscillator period inputs for voices 1–6, respectively |
| 6–8 | Hold-demux address A0/A1/A2 |
| 9–11 | Hold-bank enables, active high; default pull-down |
| 20 | Waveform shift-register latch |
| 13 | Waveform output enable, active low; default disabled |
| 17 | DAC SYNC, active low |
| 18, 19 | Shared SPI clock and MOSI |
| 22 | AUDIO_RUN, high releases master attenuation |

Initialize the DAC internal reference and **0–2.5 V output range** before enabling
any hold bank. Set AUDIO_RUN low, all hold enables low, and waveform OE high.
For each held output: disconnect all banks, set the address, write the DAC,
wait for DAC/reference/buffer settling, enable exactly one bank, allow capacitor
acquisition, then disconnect it. Refresh unchanged controls too. A starting target
is 48,000 samples/s (2 kHz per held channel), subject to actual settling tests.

Bank 0 services voices 1–2, bank 1 voices 3–4, bank 2 voices 5–6. Addresses 0–3
are pitch/cutoff/resonance/amplitude of the first voice, addresses 4–7 the same
controls of the second voice. The capacitor voltage is 0–2.5 V for all channels.
Pitch becomes 0–6 V after buffering, amplitude 0–3.3 V. Amplitude control is
inverted: 0 V is loudest, 3.3 V is approximately 100 dB attenuation. Implement
the envelope-to-decibel mapping in software rather than treating it as a linear VCA.

Cutoff amplifier gain is -2, followed by a 50k injection resistor, a 100k
reference-offset resistor and a 1k shunt; the nominal control spans +24.27 to
-72.82 mV. NE5532 outputs therefore need only 0 to -5 V on the bipolar rails.
A 6.65k non-inverting-input resistor compensates typical input bias current. Resonance uses
6.19k from its held voltage, giving approximately 0–404 µA at the filter Q input.
Both mappings require measured per-voice calibration, clamping and smoothing.

Waveform shift bits 0–11 are voice 1 bit 0/bit 1, then voice 2, through voice 6.
Physical Q outputs and chain direction are explicit in the schematic/manifest;
the SPI serialization order must match them. Codes 0/1/2/3 select triangle/saw/
pulse/ground. DAC writes also shift the waveform register input chain, but the
latched outputs stay unchanged until WAVE_LATCH is asserted. Keep DAC SYNC high
during dedicated waveform transfers and send a complete 16-bit waveform word
before latching. SPI mode/timing must satisfy both IC datasheets, or be changed
between transaction types.

Preload quiet amplitude controls and all voice settings, latch waveform controls,
enable their outputs and start refresh before asserting AUDIO_RUN. Existing MCU
firmware has not been ported to this board; its custom-die pitch codes and SPI
register protocol cannot directly drive these ICs.

## Rebuild and validate

From the repository root:

    /Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/discrete/generate.py
    /Applications/KiCad.app/Contents/MacOS/kicad-cli sch export netlist pcb/discrete/discrete.kicad_sch -o /tmp/discrete.net
    /Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 pcb/discrete/check.py /tmp/discrete.net

See `VALIDATION.md` for the actual check results and remaining work.

## Design sources

- [SSI2131 datasheet, typical oscillator circuit](https://www.soundsemiconductor.com/downloads/ssi2131datasheet.pdf)
- [SSI2144 datasheet, figures 1 and 4](https://www.soundsemiconductor.com/downloads/ssi2144datasheet.pdf)
- [SSI2164 datasheet](https://www.soundsemiconductor.com/downloads/ssi2164datasheet.pdf)
- [DAC80501 datasheet](https://www.ti.com/lit/ds/symlink/dac80501.pdf)
- [TMUX1108 datasheet](https://www.ti.com/lit/ds/symlink/tmux1108.pdf)
- [OPA192/OPA2192/OPA4192 datasheet](https://www.ti.com/lit/ds/symlink/opa4192.pdf)
- [SN74LVC14A datasheet](https://www.ti.com/lit/ds/symlink/sn74lvc14a.pdf)
- [RP2350/RP2354 hardware guide](https://datasheets.raspberrypi.com/rp2350/hardware-design-with-rp2350.pdf)

These source circuits inform the draft; scaled control ranges and the combined
six-voice architecture still require electrical validation and bench testing.

## Revision B cost and audio decisions

Eight audio/cutoff dual amplifiers now use TI NE5532DR; the one OPA2192 DAC/reference
buffer and all six OPA4192 held-control buffers remain. NE5532 has low voltage
noise but appreciable input bias/current noise, so it never touches a hold capacitor.
The cutoff amplifier uses lower resistances and bias compensation. Audio feedback
capacitors remain for stability. Its higher supply current must be included in the
external +/-12 V power budget (eight devices can require up to 128 mA per rail
at the datasheet maximum quiescent current; add other ICs and output loads).

Six waveform switches now use TMUX1204DGSR (5-ohm typical on resistance). Their
68.1k signal-path resistance plus 100k bleed presents roughly 40.5k loading, making
typical mux insertion loss approximately 0.0011 dB. That is a small-signal estimate,
not a THD guarantee. Waveforms remain independently selectable for all six voices.
The three low-leakage TMUX1108 hold switches, 24 C0G hold capacitors, precision
pitch resistors, SSI audio ICs and 16-bit DAC are unchanged.

Audio quality is a design objective, not yet measured. Prototype tests must cover
20 Hz–20 kHz noise/THD, maximum chord headroom, tuning across temperature, hold
refresh feedthrough and settling, and power-on/off behavior. NE5532DR is rated
0–70 C; use an appropriate grade if a wider ambient range is required.

See [cost budget](COST_ESTIMATE.md),
[NE5532 datasheet](https://www.ti.com/lit/ds/symlink/ne5532.pdf) and
[TMUX1204 datasheet](https://www.ti.com/lit/ds/symlink/tmux1204.pdf).

## Routed prototype board size

The PCB is 190 × 190 mm. The earlier 130 × 135 mm packing study is retained in
the historical validation notes; the larger outline provides routing corridors.
Sixteen pot positions are now specified in next-revision/POT_PLACEMENT.md; enclosure mounting and height remain to be finalized. Component procurement,
connector/enclosure fit, analog behavior and firmware still require review.


Current controller revision: RP2354A, 2 MB in-package flash, no U3 external
flash. U2 is the TLV74311PDBVR 1.1 V core LDO. See FABRICATION.md for startup
firmware settings and ordering notes. The six SSI2131SS-TU SOIC oscillators remain included in the assembly BOM/CPL.
