# Wafersynth Eurorack carrier — RP2354A

Independent 127 × 112 mm, four-copper-layer KiCad engineering prototype. Open
`wafersynth.kicad_pro`. The current discrete board is the mechanical baseline;
this directory does not replace or regenerate it. Sixteen front-facing pots,
four M2.5 mounting holes, RP2354A and all retained panel/controller/power parts
have exactly their baseline positions, orientations and board sides.
The existing 26 HP faceplate and harness arrangement are retained.

## Circuit

- Same RP2354A with in-package flash, external 1.1 V LDO, 3.3 V regulator,
  12 MHz crystal, SWD, reset and BOOTSEL.
- Same sixteen pots and CD74HC4067 scanner, USB breakout header and ESD,
  MIDI optocoupler, SHIFT input and VBUS detector.
- Same keyed rack input: pins 1/2 −12 V, 3–8 ground, 9/10 +12 V; positive and
  negative protection retained. The negative rail has no active synth load.
  The existing TPS54302 buck supplies 5 V; L2 filters the chip's analog supply.
- J20 mates with the candidate Run 2 half-height COB, reserving its published
  body envelope. All die VDD/DVDD connections use filtered +5V_A.
- SN74AHCT244PWR translates clock, reset, CS, SCLK and MOSI from 3.3 V to 5 V.
  TTL-compatible input thresholds avoid relying on simulated chip thresholds.
  Its unused inputs are grounded; unused outputs are explicit no-connects.
  Clock and SCLK have 33 Ω series resistors. Reset/clock/data idle low and
  CS idles high through hardware resistors on the MCU side.
- MISO returns through 1 kΩ / 1.8 kΩ, both 1%; nominal 5 V becomes 3.214 V.
  Worst-case divider ratio at 5.133 V is approximately 3.323 V. Qualify input
  thresholds, rail sequencing and read timing on the delivered hardware.
- LM4040A25IDBZR supplies 2.5 V VREF, with a 330 Ω 1% feed and 10 µF plus
  100 nF bypass. At a 4.787–5.133 V source, resistor/reference tolerances give
  approximately 6.85–8.07 mA feed current. With estimated 1–2 mA chip reference
  load there is substantial shunt-current margin; actual dynamic load remains
  unmeasured. Feed dissipation is below 22 mW. IREF uses 390 kΩ 1% to ground.
- Stereo chip line outputs each have 10 µF DC blocking and 100 kΩ bleed, then
  the unchanged J12/J13 pinouts. This is consumer line level, without the
  discrete design's SSI master attenuation or output gain stages. Startup
  transient performance and rack-level amplitude are not yet qualified.

## Firmware wiring contract

| RP2354A GPIO | Function |
|---|---|
| 0 | 10 MHz chip clock, e.g. PWM hardware output |
| 1 | Chip reset, active low |
| 17 | SPI0 chip select, active low |
| 18 | SPI0 SCLK |
| 19 | SPI0 TX / MOSI |
| 20 | SPI0 RX / MISO through divider |
| 14 / 15 / 16 / 21 | Existing pot scanner S0 / S1 / S2 / S3 |
| 27 | Existing pot ADC |
| 25 | Existing MIDI UART1 RX |
| 12 | Existing SHIFT input |
| 24 | Existing active-low VBUS sense |

GPIO20 is a valid alternate SPI0 RX; GPIO16 stays assigned to the pot scanner.
Start reset low, establish a stable 10 MHz clock, hold CS high and SCLK low,
then release reset and initialize chip volume/gates/settings before playing.
The silicon's SPI protocol and envelopes replace the discrete DAC-refresh
backend. **This task supplies the board, not a new firmware target.** The
existing SSI UF2 must not be used as this carrier's driver.

## Package and silicon dependencies

`cob-pin-map.csv` is copied from the physical-pad-based mapping in
`../kicad/README.md`. Important J20 pins: 50 clock, 52 reset, 49 CS, 51 SCLK,
55 MOSI, 48 MISO, 21/20 left/right audio, 17 IREF and 16 VREF. Older conceptual
hookup documents disagree with this map and are not design inputs.
The footprint is the 70-pin HC-PBB40C-70DS-0.4V-3.0-02 mating connector,
referenced to the pinned upstream Run 2 package. Final package rotation,
connector suffix/mated height and actual bond map require confirmation.

Native DRC, schematic parity and the pin manifest establish connectivity and
geometry, not silicon operation. Full-chip signoff, silicon calibration, noise,
headroom, power/current, startup and physical stack fit remain bench work.
This is an engineering prototype, not a fabrication release.

## Reproduction and evidence

Use `/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3`:

1. `build_layout.py` creates the initial board and coherent nine-sheet schematic
   from the current source snapshot. It refuses to overwrite routed output.
2. `refine_placement.py` places only newly added chip parts around fixed hardware.
3. `repair_schematic.py` snaps schematic connection coordinates and bundles symbols.
4. Export the schematic netlist to `routing/wafersynth.net` with `kicad-cli`.
5. `route_layout.py prepare` exports DSN, retaining baseline USB copper, and
   reserves the two internal copper layers for ground planes.
6. Run Freerouting on `routing/wafersynth.dsn`, writing `routing/wafersynth.ses`.
7. `route_layout.py finish` imports the session and fills both ground planes.
8. For the retained router session, `finish_local_routes.py` bridges the remaining clock connection;
   `finalize_copper.py` restores exact USB primitives and finishes drill clearance.
   The native PCB includes these finishing changes; the SES is the router baseline.
   A fresh autoroute can differ and requires its own native-DRC finishing review.
9. Run native DRC with schematic parity, ERC, `check.py routing/wafersynth.net`
   and `audit_layout.py`. See `VALIDATION.md` for actual results.

The build inputs are the existing working-tree files, including their local
changes. `mechanical-compatibility.json` records the input board hash.
Sources: [AHCT244](https://www.ti.com/lit/ds/symlink/sn74ahct244.pdf),
[LM4040](https://www.ti.com/lit/ds/symlink/lm4040.pdf), and the existing
[carrier/package mapping](../kicad/README.md).

## Pricing and package audit — 26 October 2026

See [itemized cost estimate](COST_ESTIMATE.md) and [COB mapping review](COB_MAPPING_REVIEW.md).
The source-to-published-Run-2 mapping now passes a separate 70-connector/72-die-pad
audit; final placed-silicon and actual delivered package checks remain. Nix tools
are present and usable; final chip layout outputs/PDK are absent from this checkout.
