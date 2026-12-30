# Finished-module budget at 1,000 units — 26 October 2026

All amounts USD per finished Eurorack module. This is a planning model, not an assembler or engineering quotation. The existing $28–41 figure was fitted components only. This model adds the hardware and labor needed to finish a module.

| Item | Wafersynth | Discrete |
|---|---:|---:|
| Components including pots and engine | $28–41 | $115–158 |
| Four-layer main PCB | $5–8 | $5–8 |
| SMT assembly, setup and inspection allocation | $2–4 | $4–7 |
| Sixteen knobs | $8–16 | $8–16 |
| Finished PCB faceplate | $4–8 | $4–8 |
| Panel USB breakout, three jacks and button | $7–12 | $7–12 |
| Harnesses, rack ribbon, spacers and screws | $3–6 | $3–6 |
| Final hand assembly, calibration and functional testing | $6–12 | $10–18 |
| Packaging | $2–3 | $2–3 |
| Bulk inbound freight, brokerage and duty contingency | $3–6 | $3–6 |
| **Manufacturing subtotal** | **$68–116** | **$161–242** |
| **7% scrap/rework/warranty reserve** | **$4.76–8.12** | **$11.27–16.94** |
| **10% cash GST allowance** | **$7.28–12.41** | **$17.23–25.89** |
| **Landed finished-module cash budget** | **$80.04–136.53** | **$189.5–284.83** |
| **With illustrative $30/unit engineering allocation** | **$110.04–166.53** | **$219.5–314.83** |

A practical rounded project budget is **$110–170 Wafersynth** versus **$220–315 discrete** per unit, including the illustrative engineering allocation and cash GST. Working targets: **$140** and **$270**, or **$140,000** and **$270,000** for 1,000 units. These targets are budgeting choices inside the ranges.

## Assumptions and evidence

- Components retain the conservative [itemized BOM model](COST_ESTIMATE.md); no unquoted volume discount is assumed.
- The main PCB and faceplate have separate material allowances. Knobs, jacks, button, USB breakout, harnesses, rack ribbon and mounting hardware are not counted in the base BOM.
- Assembly allowances use the [published JLC fee structure](https://jlcpcb.com/help/article/pcb-assembly-price) as a cross-check: Economic setup $8.18, stencil $1.53, feeder loading $3.07 per extended type, placement $0.0016 per joint, and volume QFN X-ray fees. Exact stock, part-loading classifications, consignment and pricing need an order quotation.
- SMT setup is spread across 1,000; hand-fitting pots, panel wiring, testing and calibration are separate labor allowances. Local Australian paid assembly can exceed these contract-assembly labor budgets.
- Bulk [knobs](https://www.thonk.co.uk/product-category/parts/page/2/) and [jacks](https://www.thonk.co.uk/shop/thonkiconn/) guide the hardware allowances; the low endpoints assume volume purchasing rather than single-piece retail.
- Australian taxable imports generally incur [10% GST](https://www.abf.gov.au/importing-exporting-and-manufacturing/importing/cost-of-importing-goods/gst-and-other-taxes). Applying 10% to the landed subtotal plus reserve is a conservative cash allowance, not a customs assessment. A GST-registered business may recover eligible import GST, reducing net cost. The freight/brokerage/duty line is also an allowance; tariff classification and origin are unconfirmed.

## Engineering and silicon yield

The **$30,000 per design** remaining-engineering provision is an explicit assumption, not established work effort or a vendor quotation. It covers a planning pool for firmware/layout completion, bring-up, prototypes, fixtures, compliance assessment and contingency. Each additional $10,000 in project expense adds **$10 per unit** at 1,000 units. Actual engineering/compliance scope is not known, so no defensible unconditional “everything included” fixed price is available yet.

The initial chip fabrication and COB package allocation is **already in the component line**. It must not be added again as engineering. A silicon respin, failed design or insufficient usable dies from the first 1,000-die batch can require another batch; that would consume or exceed the engineering contingency. The 7% reserve is a budget provision, not a guaranteed production yield.

This covers a finished rack-powered module and inbound bulk delivery. It does not include a separate Eurorack case/power supply, profit, marketing/distributor fees, or shipping each module to an individual customer. This is cost to build, not retail price.

Recalculate with `python3 estimate_full_cost.py`; the machine-readable assumptions and totals are in `sourcing/full-cost-1000.json`. No PCB, firmware or Nix changes were made.
