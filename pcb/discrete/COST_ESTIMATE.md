# Cost-optimized revision C — preliminary USD budget

11 October 2026. Revised circuit and supplier study, not an assembly quotation.
All component figures exclude shipping and tax. Price tiers/availability require
checkout confirmation. LCSC listings do not establish JLC assembly stock or price.

| Group | Quantity per board | Small-order budget USD |
|---|---:|---:|
| SSI2131 / SSI2144 / SSI2164 | 6 / 6 / 2 | 66–75 |
| OPA4192 held-control quad buffers | 6 | 37–44 |
| OPA2192 DAC/reference dual buffer | 1 | 1–7 |
| NE5532DR audio/cutoff dual amplifiers | 8 | 1–3 |
| TMUX1108 precision hold demux | 3 | 9–12 |
| TMUX1204 waveform mux | 6 | 3–4 |
| DAC80501 16-bit DAC | 1 | 8–10 allowance |
| RP2040, flash, supply, logic, connectors | — | 15–25 allowance |
| 194 resistors / 198 capacitors | — | 25–40 allowance |
| Components total, rounded | — | **170–220 per board** |

Compared with the previous $250–300 component budget, this saves roughly
$80 per board at corresponding range endpoints. Savings combine actual circuit
changes with supplier selection. Do not attribute all savings to circuit changes:
the previous estimate used substantially higher distributor amplifier prices.
Six OPA4192 remain a major cost; removing them without a pitch/hold-error study
would trade away the precision this revision intentionally preserves.

For **two fully assembled boards**, budget approximately **$450–700 USD total**:
$340–440 components, $30–70 PCB batch allowance, $50–100 assembly/setup allowance,
and $30–90 combined freight/consignment allowance. These are allowances, not
JLC quotes; supplier sourcing, attrition and extra part-loading fees can raise them.
GST, enclosure, controls, external supply and engineering are excluded.
SSI procurement/consignment still needs an agreed assembler route; this revision
does not require you to hand-solder the SSI packages.

## Checked price anchors and purchasing IDs

- [NE5532DR, LCSC C7426](https://www.lcsc.com/product-detail/C7426.html):
  $0.1186 at 5+, minimum/multiple five. Two boards need 16; buy 20 before attrition.
- [TMUX1204DGSR, C2840022](https://www.lcsc.com/product-detail/C2840022.html):
  $0.5436 at 1+, $0.4352 at 10+. Twelve for two boards cost $5.2224.
- [TMUX1108PWR, C1021800](https://www.lcsc.com/product-detail/C1021800.html):
  $3.2903 at 1+, $2.8971 at 10+. Six for two boards cost $19.7418.
- [OPA4192IPWR, C2057935](https://www.lcsc.com/product-image/C2057935.html):
  current listing $7.2709 at 1+, $6.2153 at 10+. Twelve cost $74.5836.
  An older indexed $5.04 listing is superseded; it is not used here.
- [OPA2192IDR, C110074](https://www.lcsc.com/product-image/C110074.html):
  $1.1064 at 1+ in the recent listing. Confirm supply/price before selecting assembler.
- [Thonk SSI family](https://www.thonk.co.uk/shop/sound-semiconductor/):
  prior checked ex-VAT unit prices GBP 3.55 / 3.75 / 3.80 respectively;
  GBP 51.40 per engine before quantity discounts. USD allowance above includes
  conversion uncertainty; this is not a current FX quote.

Passives still require exact MPNs, minimum quantities, tolerances and voltage-rating
review. The generated sourcing/bom.csv contains every physical component; this cost study
is a grouped budget rather than a complete priced purchase order.

Revision C retains this circuit/BOM and reduces the placement outline to
130 × 135 mm. No pots or panel-control board are included in this budget.
PCB savings need a quote after routing; the total budget is not reduced merely
on the basis of the smaller placement outline.
