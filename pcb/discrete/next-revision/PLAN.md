> Implemented and routed on 12 October 2026; see POT_PLACEMENT.md and ../VALIDATION.md. The concept discussion below is historical. All SMD remained on the front side.

# Cost-first control-panel revision

Baseline: commit 478b52c, validated RP2354A bare-board exports, 449 complete assembly placements. JLC source mapping now includes 113 ordinary passive placements across four Basic codes. Existing Gerbers remain the baseline; no controls have been added to copper.

## Cost priorities

1. Obtain the updated JLC quote after loading the current BOM. Compare unique Basic/Preferred/Extended part numbers, not placement count. The quoted $132.33 extended fee applies to two assembled boards; currency is unconfirmed. The current 113 Basic mappings do not prove a particular saving without the prior selection list.
2. Audit the remaining ordinary resistor values and decoupling capacitors for stocked Basic/Preferred equivalents. Retain C0G in timing/hold/filter paths. Review bias-compensation resistors separately from pitch/gain networks before relaxing precision.
3. Six OPA4192 buffers cost $43.63 per board in the historical source list; three TMUX1108 switches add $9.87. These are larger recurring costs than most passive placements. TLV9154/TLV9144 are research candidates, not approved replacements: current op amps use ±12V (24V total), so a lower-voltage amplifier requires a supply redesign. Check maximum bias over temperature, common-mode range, offset drift, noise, output swing and settling. A cheap op amp or 4067 mux must not be substituted into the hold circuit solely because it works for reading pots.
4. Model hold error using dV = I_total × hold_time / C. At C=10nF and refresh=2kHz, 1nA gives 50µV input droop, or 120µV after pitch gain 2.4 (about 0.14 cent at 1V/oct). Include switch leakage, capacitor leakage, PCB contamination and temperature; this simple calculation does not cover settling or charge injection.

## Same-board 16-pot concept

Keep the 190x190mm outline as a feasibility target. Use a 4x4 array at x=30,70,110,150mm and y=45,85,125,165mm, with 40mm shaft spacing. The SVG shows 20mm knob envelopes and 24mm provisional mechanical reserves. These are planning envelopes, not verified potentiometer footprints or a collision-cleared PCB layout.

Use 16 linear 10kΩ pots, outer terminals to 3.3V/GND and wipers to one 16:1 HC analog mux at 3.3V. This draws about 5.28mA through pot tracks collectively. Candidate select GPIOs 14,15,16,21 are currently unused; ADC GPIO27 is also unused. Pin allocation remains provisional pending the full new schematic. Use a dedicated knob mux rather than sharing the sensitive DAC hold switching. Settling delay, ADC input acquisition, filtering, averaging and pickup behavior must be defined in firmware. Exact mux, pot and knob sourcing remain open.

Suggested physical assembly: top-facing pots with bulk SMD circuitry on bottom; JLC assembles one SMD side and the user fits the pots/SSI chips/headers. This can avoid two-sided SMT placement fees, but it demands a substantial reroute and mechanical review. Through-hole pot pins/tabs occupy both sides and create routing keep-outs. USB and external power/output connector access, shaft height, board supports, enclosure depth and tool access need validation. No claim that pots fit the existing routed copper.

Provisional control labels: waveform, oscillator level, PWM, detune; cutoff, resonance, filter envelope, filter tracking; attack, decay, sustain, release; LFO rate, LFO depth, glide, master level. PWM currently has a fixed reference, so variable PWM needs circuit work; other controls need firmware mapping, and detune/glide need software implementation. Final control assignments should follow actual supported functions, not assume all features are already implemented.

Sources: https://jlcpcb.com/help/article/pcb-assembly-price ; https://www.ti.com/product/OPA4192 ; https://www.ti.com/product/TLV9154 ; https://www.ti.com/product/TLV9144 ; https://www.ti.com/product/CD74HC4067

## Hybrid buffer implementation status

User authorized three OPA2192 duals for six pitch channels and nine Basic TL072 duals for eighteen other controls. Migration adds twelve local decouplers. Schematic/manifest/PCB pin parity and ERC pass; routing and final fabrication export now pass all native and independent checks. The previous validated baseline is preserved in Git.
