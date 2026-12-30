# Itemized cost estimate — 26 October 2026

USD, before tax. Based on the actual 125-entry carrier manifest and the current
522-entry discrete manifest, using catalog price anchors and explicit allowances.
This is a fitted-content estimate, not a supplier checkout or PCBA quotation.
There are 115 purchased carrier components: ten entries are copper test pads.

| Scope, per instrument | Wafersynth carrier | Current discrete |
|---|---:|---:|
| Board electronics, excluding pots and custom silicon | $10.07–18.30 | $103.05–141.60 |
| Sixteen exact Bourns PTV09A-4020F-B103 pots | $11.92–15.94 | $11.92–15.94 |
| Packaged custom-chip allocation | $5.50–6.50 | Included SSI engine above |
| Fitted component total, including pots and engine | **$27.49–40.74** | **$114.97–157.54** |

Paired low/high scenarios save **$87.48–116.80** per instrument, approximately
74–76% of fitted components. The wider independent-extremes saving is $74–130;
the paired figures are scenarios, not guaranteed quote limits. The earlier
$25–45 estimate for carrier electronics alone was conservative; the actual
non-pot carrier electronics model is about $10–19 before purchasing overheads.

## Main supplier anchors

Prices below are the displayed catalog tiers checked during this review; sites
can expose cached prices and availability. The CSV preserves whether a value is
an anchor, historical anchor or allowance. JLC stock/pricing can differ from LCSC.

| Part | Per board | USD unit anchor / tier | Source |
|---|---:|---:|---|
| RP2354A | 1 | $1.3177 / 1+ | [LCSC C41378174](https://www.lcsc.com/product-image/C41378174.html) |
| LM4040A25IDBZR | 1 | $1.9928 / 1+ | [LCSC C9421](https://www.lcsc.com/product-image/C9421.html) |
| SN74AHCT244PWR | 1 | $0.5305 / 1+ | [LCSC C484743](https://www.lcsc.com/product-detail/C484743.html) |
| CD74HC4067M96 | 1 | $0.6635 / 1+ | [LCSC C496123](https://www.lcsc.com/product-detail/C496123.html) |
| H11L1SR2M | 1 | $0.5556 / 1+ | [LCSC C20082](https://www.lcsc.com/product-detail/Optocouplers-Logic-Output_onsemi-H11L1SR2M_C20082.html) |
| TLV74311PDBVR | 1 | $0.0686 / 5+ | [LCSC C485147](https://www.lcsc.com/product-image/C485147.html?whichImg=0) |
| USBLC6-2SC6 | 1 | $0.1844 / 5+ | [LCSC C7519](https://www.lcsc.com/product-image/C7519.html) |
| ABM8-272-T3 | 1 | $0.6257 / 1+ | [LCSC C20625731](https://www.lcsc.com/product-detail/Crystals_Abracon-LLC-ABM8-272-T3_C20625731.html) |
| HC-PBB40C-70DS-0.4V-3.0-02 | 1 | $0.8785 / 1+ | [LCSC C19089292](https://www.lcsc.com/product-detail/C19089292.html) |
| PTV09A-4020F-B103 | 16 | $0.745–0.996 / 10+ | [DigiKey](https://www.digikey.com/en/products/detail/bourns-inc/PTV09A-4020F-B103/3534181), [Newark](https://www.newark.com/bourns/ptv09a-4020f-b103/rotary-potentiometer-carbon-ptv09a/dp/42Y0947) |

The precise 3 mm connector suffix resolves to **C19089292** in the current
catalog. Older conceptual notes mention C19089262; that is not the purchasing
ID used in this estimate. Confirm the mating suffix and footprint drawing.

All 71 carrier resistors/capacitors are counted individually, totaling $0.88–4.78
fitted. Small-quantity purchasing is higher because of MOQ/multiples and excess
parts. Exact passive MPNs, effective capacitance, tolerances and package ratings
still require procurement qualification. The Bourns power inductor is budgeted
$0.97–1.50; AP2112, TPS54302 and common hardware retain allowances rather than
claiming every row has a live checkout price.

The discrete comparison reuses the same common-part allowances. Its fourteen
SSI ICs use [Thonk's family prices](https://www.thonk.co.uk/shop/sound-semiconductor/)
GBP3.55 / 3.75 / 3.80, with a **planning** USD/GBP range of 1.30–1.45, not a live
FX quote. DAC, demux, waveform mux and op-amp rows retain historical supplier
anchors with allowances. This is more current than the obsolete six-OPA4192 BOM,
but it is not a newly quoted discrete purchase order.

## Two prototype assemblies: five bare boards, two populated

Assumes single-side SMD assembly and owner hand-fitting of pots, headers and
panel wiring. The module's COB is already packaged and plugs into J20.

| Order line, total for two instruments | USD allowance |
|---|---:|
| Fitted carrier parts + pots + two allocated packaged chips | $55–82 |
| MOQ/attrition/spare component overhead | $5–15 |
| Five 127 × 112 mm four-layer bare PCBs | $30–55 |
| Economic assembly: setup, stencil, feeders, placement, QFN X-ray | $60–95 |
| Freight / split-source delivery | $30–60 |
| **Order total, before panel/knobs/jacks/harnesses/tax** | **$180–307** |
| **Allocated per populated instrument** | **$90–154** |

Budget **about $120 per populated board with pots and chip**, with $155 available
if setup/sourcing lands high. The three spare bare boards are included in this
allocation. Bare-PCB and freight lines are allowances, not uploaded Gerber quotes.

The assembly estimate assumes 15–25 extended feeder types. Published
[JLC fees](https://jlcpcb.com/help/article/pcb-assembly-price) currently list
$8.18 Economic setup, $1.53 stencil, $3.07 per extended type, $0.0016 per SMT
joint and $1.64 per QFN device for the first ten. Approximately 373 SMD pin
assignments per board give about $1.19 placement for the pair; feeders dominate.
The exact purchased-part list and basic/preferred/extended classifications have
not been confirmed. A consigned connector or unsupported exact part can add fees.

Allow another **$20–50 per instrument** for sixteen knobs, PCB faceplate,
USB breakout, three jacks, SHIFT button, spacers, screws, rack ribbon and wiring.
That gives a complete prototype hardware budget of **roughly $110–205 each**,
with **about $150** a useful working target. Owner hand-assembly labor, firmware,
engineering, failed prototypes and tax are excluded. Changing knob quality and
suppliers moves this line materially.

## Silicon cash cost versus per-unit allocation

[wafer.space's advertised half-height pricing](https://wafer.space/price) is
$4,000 early-bird or $5,000 standard for 1,000 dies, plus $1,500 COB packaging:
**$5,500–6,500 upfront**, allocated as **$5.50–6.50 per delivered die** before
functional yield, freight and tax. Early-bird availability is not assumed.
This is not a retail price for buying one chip. If silicon/COB is already paid
for, remove that allocation when estimating *additional cash* for the boards.
At 80% functional yield the standard silicon/package allocation becomes $8.125
per usable chip; retries and design failure are outside this hardware budget.

Reproduce the fitted totals with `python3 estimate_cost.py`. Per-reference output
is in `sourcing/carrier-costed-bom.csv`, `sourcing/discrete-costed-bom.csv` and
`sourcing/cost-summary.json`. No schematic, PCB or firmware changed in this review.


For the subsequent **finished-module, 1,000-unit** comparison including assembly, panel hardware, labor, freight, tax allowance and illustrative engineering, see [FULL_COST_1000.md](FULL_COST_1000.md).
