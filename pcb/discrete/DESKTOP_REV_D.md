# Desktop Rev D — engineering prototype

This is the **190 × 190 mm desktop board in `pcb/discrete`**, not the separate
Eurorack PCB. Rev D addresses the desktop first-pass review. It remains an
unqualified engineering prototype; source checks and limited models are not
proof of physical operation, sound quality, USB compliance or enclosure fit.

## Changes

- Loaded master-mute divider: R214 **560 Ω 1%**, Q1 **AO3400A**. Includes the
  loading of both SSI2164 control inputs. Nominal modeled mute CV is 4.386 V,
  not the old 1.429 V. The typical control law is not a guaranteed audio mute
  floor, and does not guarantee pop-free startup/reset/power-down.
- All six filter-input resistors: **12 kΩ**, giving about 20.5 mV peak input
  for a centered 2.5 Vpp oscillator waveform at midband. Waveform/low-frequency
  behavior, noise and actual SSI2144 distortion need measurement.
- All six cutoff injection and reference resistors: **24.9 kΩ 0.1%**. Nominal
  control range is ±92.94 mV, approximately 9.8 octaves at the typical law.
  Input bias current, offset, sensitivity and temperature require calibration.
- All six voice-output feedback resistors: **10 kΩ**. Ideal models with six
  coherent 520 µA filter-output stress sources stay below a 6 V peak budget.
  SSI internals, opamp stability and actual clipping are not modeled.
- Local MCU core/mux/analog bypass placement, compact crystal placement,
  shorter pitch-hold connections and front-only critical routing are audited
  in `routing/desktop_release_checks.json`.
- USBLC6-2SC6 plus a VBUS bypass capacitor added at the USB connector. This
  is not surge/ESD certification. Review the USB ESD branch routing and test
  USB signal integrity/ESD behavior on the prototype.
- Six M3 support holes distributed along both sides. See `mounting-holes.json`.
- J11 is now **keyed JST-XH, 4 contacts at 2.50 mm pitch**, not a generic 2.54 mm
  pin header. The pin assignment remains custom: **1 +12 V, 2 GND, 3 −12 V,
  4 regulated +5 V**. An old header cable is not a mechanical substitute.
- Separate desktop firmware in `firmware/`; USB-only controller power means
  USB can attach without the Eurorack VBUS detector. No UART MIDI receiver or
  SHIFT switch is assumed on unconnected desktop GPIOs.
- Through-hole pots and J4/J10/J11 are separated into a hand-assembly list.
  Exact changed-value sourcing candidates replace stale resistor/MOSFET codes.

## Power contract

Both USB and external analog power are needed. This revision does **not** add
an onboard bipolar power supply or make the board standalone/rack-powered.
All grounds are common; USB-ground audio hum remains a system-level test.

Use regulated ±12 V analog rails and a +5 V rail targeted to **4.90–5.10 V**.
Bound ripple, overshoot and faults below the SSI2131's **5.25 V absolute maximum**;
that maximum is not an acceptable normal operating target. Do not hot-plug the
custom analog connector. Use a current-limited, correctly wired supply for first
bring-up. Budget the complete rail currents, not just oscillator current; the
NE5532 devices alone can consume substantial bipolar current.

The analog input has a keyed connector, but is **not protected against every
wrong supply or harness**. Verify continuity/polarity before connection. USB-only,
analog-only, slow ramps and arbitrary turn-on/off order require hardware
qualification. Firmware cannot provide a reliable analog-rail fault detector:
no such measurement input is provided on this board.

## Mechanical contract

Pot shafts remain at x=30/70/110/150 and y=45/85/125/165 mm. The 40 mm grid is
suitable for 20 mm knobs, subject to actual knob dimensions. The exact Bourns
PTV09A-4020F-B103 must be sampled. Oval pot-tab slot fit, actual mounting side,
shaft engagement, panel thickness, knob skirt clearance and support height are
not established by DRC. Use a small footprint coupon before committing to pots
for multiple full boards. A PCB drill pattern is **not** a finished enclosure.

Use insulating M3 supports/washers with body diameter no greater than 6 mm and
check the real support/screw envelope. Choose length only after a dry fit of the
panel, pots and PCB. New support positions deliberately extend across the whole
board; do not reuse an enclosure drilled to the old bottom-only four-hole pattern.

J10 is L/GND/R line output, not a headphone driver or installed audio jack.
Strain-relieve external audio and power harnesses; provide enclosure support for
USB insertion forces.

## Firmware and validation

Use `firmware/ssi_desktop.uf2` built under the documented build directory (see
`firmware/README.md`), **not the Eurorack `ssi_synth.uf2`**. The source is a desktop
adaptation with a shared engine/protocol/PIO dependency. Production pitch-bend,
preset storage and other missing features are not supplied by this PCB change.

- Native DRC/ERC, schematic/PCB parity and manifest checks: see `VALIDATION.md`.
- Targeted circuit/geometry checks: `audit_desktop_release.py`.
- Actual desktop values into limited ngspice fixtures: `tests/verify_electrical.py`.
- `routing/desktop_analog_checks.json` explicitly states model limits.
- Existing shared firmware unit/PIO tests check software behavior, not USB or
  actual DAC settling/hold-capacitor acquisition.

The regeneration/migration scripts are engineering tools. `generate.py
--schematic-only` updates circuits but its intermediate packing coordinates are
not the final board placement. `improve_desktop_layout.py` is a **one-time**
migration from the pre-review board and deliberately invalidates routing.
`reroute_desktop.py prepare` is also destructive to obsolete routing: do not
rerun it on a final board without a backup. The final authority is the saved
native `discrete.kicad_pcb`, not historical placement studies.

## Prototype acceptance gate

1. Complete exact-MPN/package/voltage/tolerance sourcing and supplier rotation
   review. `fabrication/assembly_readiness.json` lists unresolved placements.
2. Dry-fit the exact pot, slots, connector, panel, knobs and support system.
3. Check resistances and use current-limited supply bring-up. Measure all rail
   voltages/currents and device temperatures before enabling audio.
4. Program the desktop UF2; verify BOOTSEL/SWD, USB enumeration and MIDI input.
5. Scope DAC/mux address/enables, guard time and acquisition while every channel
   refreshes, including full-scale changes elsewhere on the shared bus.
6. Measure six-voice tuning across pitch and temperature. Verify pitch-hold
   charge injection, leakage and PCB contamination; static calibration cannot
   remove time-varying hold error.
7. Measure noise/refresh sidebands, max-chord/resonance clipping, filter tracking,
   envelope clicks and waveform changes. Qualify X7R audio-coupling capacitors
   under actual signal/DC bias; replace with suitable low-distortion parts if
   measurements call for it.
8. Test power/reset/disconnect sequencing at a safe monitoring level. Do not
   connect headphones directly or trust the mute as an output disconnect.

Only after these tests should it be described as a working, good-sounding
instrument or a production-qualified design.
