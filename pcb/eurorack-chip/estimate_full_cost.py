#!/usr/bin/env python3
"""1,000-unit finished-module planning model. Manufacturing lines are allowances."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
rows=[
 ('Components including pots and engine',[28,41],[115,158]),
 ('Four-layer main PCB',[5,8],[5,8]),
 ('SMT assembly, setup and inspection allocation',[2,4],[4,7]),
 ('Sixteen knobs',[8,16],[8,16]),
 ('Finished PCB faceplate',[4,8],[4,8]),
 ('Panel USB breakout, three jacks and button',[7,12],[7,12]),
 ('Harnesses, rack ribbon, spacers and screws',[3,6],[3,6]),
 ('Final hand assembly, calibration and functional testing',[6,12],[10,18]),
 ('Packaging',[2,3],[2,3]),
 ('Bulk inbound freight, brokerage and duty contingency',[3,6],[3,6]),
]
result={'date':'2026-10-26','currency':'USD','quantity_basis':1000,'status':'Planning allowances, not 1,000-unit supplier quotations','lines':[{'item':n,'wafersynth':c,'discrete':d} for n,c,d in rows],'rework_scrap_warranty_reserve_fraction':.07,'cash_GST_allowance_fraction':.10,'illustrative_remaining_engineering_budget_per_design':30000,'notes':['Component line retains conservative small-order price estimates rather than assuming unquoted volume discounts.','Engineering USD30000 is a user-reviewable budgeting assumption, not measured labor or a supplier quote; includes firmware/layout completion, fixtures, prototypes, compliance assessment and contingency.','No double counting: initial silicon fabrication/COB cost is in the component line. Additional respins or a second batch needed for yield would consume or exceed project contingency.','GST is a cash budgeting allowance; eligibility for input tax credits and actual import value/treatment change net business cost.','Finished rack-powered Eurorack module, not a standalone case/power supply; no seller margin, retail/distributor fees or outbound delivery to 1000 individual buyers.']}
for name,index in [('wafersynth',1),('discrete',2)]:
 subtotal=[sum(r[index][i] for r in rows) for i in [0,1]]
 reserve=[v*.07 for v in subtotal];before_gst=[v*1.07 for v in subtotal];gst=[v*.1 for v in before_gst];landed=[v*1.1 for v in before_gst];project=[v+30 for v in landed]
 result[name]={k:[round(v,2) for v in values] for k,values in [('manufacturing_subtotal',subtotal),('reserve',reserve),('cash_GST_allowance',gst),('finished_module_landed_cash',landed),('including_illustrative_engineering_allocation',project),('total_1000_including_engineering',[v*1000 for v in project])]}
(ROOT/'sourcing/full-cost-1000.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({n:result[n] for n in ['wafersynth','discrete']},indent=2))
