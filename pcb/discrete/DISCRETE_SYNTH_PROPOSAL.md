# Six-voice PCB alternative — feasibility proposal

Status: architecture and preliminary cost study, 11 October 2026. This is not
a completed schematic, routed PCB, firmware implementation or validated BOM.

## Recommended architecture

Replace the custom six-voice die with an RP2354A controlling six independent
analog voices. Retain MIDI, patch storage, voice allocation, tuning, two ADSRs
per voice, waveform selection, resonance and filter-envelope modulation in
firmware. The existing chip register protocol can inspire the software interface,
but raw pitch codes and control transfer functions need new mappings.

Per voice:

    SSI2131 -> waveform selector -> SSI2140 state-variable filter
             -> one SSI2164 VCA channel -> stereo summing resistors

Use six SSI2131s, six SSI2140s and two SSI2164s. The SSI2140 is four
transconductance cells with common frequency control, not four independently
tunable voice filters. Configure a two-pole state-variable filter for LP/BP/HP
selection; its external feedback and output-selection circuit must be designed.
SSI2144 is an alternative if four-pole low-pass alone is acceptable.

SSI2130 is the compact premium option: six 4x4 mm QFN oscillators with onboard
waveform mixing, sine shaping and through-zero features. SSI2131 costs less
and already supplies the triangle/saw/pulse set used by the custom design,
but requires external waveform selection. Compare complete BOM cost rather
than oscillator IC cost alone. Use analog switches rated for the audio rails.

## Shared control DAC

    RP2354A SPI -> 16-bit DAC -> charging buffer -> three 8-way analog muxes
      -> 24 individual hold capacitors -> 24 low-bias buffer channels
      -> per-function scaling/current conversion -> voice controls

Four held controls per voice: pitch, cutoff (including filter envelope),
resonance and amplitude envelope. PWM adds six further held channels if wanted.
Filter-envelope amount is software arithmetic, not another analog output.
Waveform/filter-mode selection uses digital control of separate audio switches.

DAC80501 is a candidate, not a finalized selection. Choose muxes for worst-case
leakage, charge injection, settling and 3.3 V logic compatibility. The held node
must not directly feed an IC control pin: input current would discharge it.
Twenty-four buffers require six quad op amps before other analog functions.
Small package size does not remove this cost. Compare an octal-DAC implementation
before committing to the multiplexed design.

Proposed starting schedule: 2 kHz refresh of all 24 controls = 48,000 writes/s,
20.8 microseconds per slot including SPI, settling and acquisition. Disable all
muxes, write the next DAC code, allow settling, select one hold node, acquire,
then disconnect. Pitch deserves extra refresh or a dedicated DAC if artifacts
remain. Rapid envelopes may require faster refresh and output smoothing.

Illustrative calculations, not component guarantees: at 1 V/oct, one cent is
833 microvolts. A 16-bit DAC over 5 V gives 76.3 microvolts/LSB or 0.092 cent/LSB;
INL, reference drift and analog errors are additional. With a 10 nF capacitor,
1 nA total leakage causes 50 microvolts droop over 0.5 ms (0.06 cent). A 5 pC
switch charge injection causes 0.5 mV (0.6 cent). Evaluate maximum leakage at
temperature, not just typical room-temperature figures. Start with C0G hold
capacitors; larger capacitance reduces droop but increases acquisition time.

## Power, tuning and layout

Budget separate 3.3 V digital and appropriate bipolar analog rails. SSI2131's
positive rail needs regulated +5 V; choose negative supply and filter/VCA rails
from their datasheets. The original USB-only carrier cannot simply be reused.
Use a stable reference, quiet charging buffer and startup hardware mute.
Condition oscillator edges into 3.3 V logic for RP2354A period measurement;
store per-voice pitch calibration. Oscillator calibration cannot remove all
refresh feedthrough, leakage variation or charge-injection dependence.

Use a four-layer board with continuous ground, repeated voice placement, short
hold nodes, and digital/switching-power routes kept away from held controls and
audio. Prototype one complete voice plus the actual shared-DAC network first;
test worst-case alternating DAC steps, pitch drift, envelope stepping, clicks,
temperature drift and supply noise before copying six voices.

## Cost interpretation

The stated $7,000 for 1,000 custom dies is $7 per die before packaging, yield,
carrier assembly and development. Existing parts avoid that upfront order,
but are unlikely to beat $7 per six-voice engine at 1,000 assembled units.

Thonk lists SSI2131 at GBP 3.55, SSI2130 at GBP 4.99, SSI2140 at GBP 3.10,
and SSI2164 at GBP 3.80 excluding VAT. Undiscounted synth-IC subtotal:
six SSI2131 + six SSI2140 + two SSI2164 = GBP 47.50;
SSI2130 alternative = GBP 56.14. Their advertised 100+ discount is 50%,
implying GBP 23.75 / GBP 28.07 respectively if applicable and fulfillable.
These totals exclude every support component, RP2354A, DAC, PCB and assembly.
Cabintech lists SSI2164 at USD 2.26 each for 1,000+, another useful volume anchor.
Obtain actual 6,000-piece oscillator/filter quotes for 1,000 instruments.

The original USD 80–150 low-volume assembled-board allowance was too optimistic
for the subsequently generated precision-component draft. See
[COST_ESTIMATE.md](COST_ESTIMATE.md) for the revised current-design estimate:
approximately USD 250–300 in components and USD 330–470 assembled in a small
batch, subject to PCB and assembly quotes and the exclusions documented there.

## Sources

- https://www.soundsemiconductor.com/downloads/ssi2131datasheet.pdf
- https://www.soundsemiconductor.com/downloads/ssi2130datasheet.pdf
- https://www.soundsemiconductor.com/downloads/ssi2140datasheet.pdf
- https://www.soundsemiconductor.com/downloads/ssi2164datasheet.pdf
- https://www.thonk.co.uk/shop/sound-semiconductor/
- https://www.cabintechglobal.com/SSI2164
- https://www.analog.com/en/resources/app-notes/an-1515.html

Further work: component selection and quoted BOM, one-voice schematic and
sample/hold validation, six-voice schematic/PCB, then RP2354A firmware. None of
these fabrication milestones is implied by this feasibility proposal.
