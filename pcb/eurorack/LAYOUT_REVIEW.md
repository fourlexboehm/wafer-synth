> Routing completed and prototype files exported on 18 October 2026; final native DRC/ERC/opens/parity all zero. See VALIDATION.md. The placement estimates below describe the earlier optimization, not functional qualification.

# Revised placement — 16 October 2026

Kept the 26 HP panel, 127×112 mm outline, sixteen front pots, all rear-side SMD, four copper layers and both reserved interface/power areas. Archived the previous partial routing under layout-archive/pre-optimization. No routing job is active.

Compatible-package slot optimization moved 344 components. A second local pass made 132 passive relocations (some references can occur in both passes). It optimizes electrical pin locality, especially held-control/timing/filter/feedback nets, and supply capacitor proximity. It does not prove routability, reference-plane integrity, thermal performance or analog operation.

| Geometric estimate | Original | Revised |
|---|---:|---:|
| nonpower_net_bounding_box_sum_mm | 15828.84 | 13728.95 |
| sensitive_net_bounding_box_sum_mm | 2087.02 | 1537.92 |
| bypass_mean_supply_pad_distance_mm | 11.09 | 7.18 |
| bypass_max_supply_pad_distance_mm | 42.20 | 19.96 |

These connection-span metrics sum per-net pin bounding-box width plus height; they are not routed copper lengths. “Sensitive” includes weighted timing, held-control, feedback and hold-enable nets. Bypass owner assignment was inferred from the desktop reference's nearest same-rail IC supply pad in each subsystem; it requires engineering review. The longest inferred supply-capacitor path is still about 20 mm, so decoupling placement remains unfinished and the board is not manufacturing-ready.

KiCad: zero placement violations and zero schematic parity differences; 499 expected unrouted items. Independent audit: 493 components retained, all 468 SMD parts on B.Cu, sixteen pots on F.Cu, 0.5 mm minimum SMD body gap and 1.515 mm minimum pot-pad-edge-to-SMD-body clearance.

Preview: optimized-layout.svg. Source: discrete.kicad_pcb. Data: layout-optimization.json and layout-refinement.json. Rack-power/front-interface circuits and mechanical stack height remain pending as documented in README.md. No new Gerbers were issued.
