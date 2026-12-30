#!/usr/bin/env python3
"""Itemized fitted-parts planning budget, USD. Catalog anchors + explicit allowances.
Excludes buying MOQ surplus, assembly, PCB, freight, tax and silicon unless added.
"""
import csv,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
# low/high: uncertainty budgets, not an offer to purchase at either endpoint.
# Older catalog anchors are labelled historical and widened.
anchors={
'RP2354A':(1.3177,1.50,'C41378174','catalog 1+ anchor $1.3177'),
'TLV74311':(.0686,.12,'C485147','catalog 5+ anchor $0.0686; fitted cost only'),
'AP2112K':(.15,.25,'C51118','allowance; manufacturer part retained'),
'CD74HC4067':(.6635,.80,'C496123','catalog 1+ anchor $0.6635'),
'TPS54302':(.19,.40,'C311983','historical catalog anchor; widened allowance'),
'H11L1':(.5556,.70,'C20082','catalog 1+ anchor $0.5556'),
'USBLC6':(.1844,.25,'C7519','catalog 5+ anchor $0.1844; fitted cost only'),
'SN74AHCT244':(.5305,.72,'C484743','catalog 1+ anchor $0.5305'),
'LM4040A25':(1.9928,2.25,'C9421','catalog 1+ anchor $1.9928'),
'ABM8-272':(.6257,.80,'C20625731','catalog 1+ anchor $0.6257'),
'SRP7050TA':(.97,1.50,'C2041441','historical catalog $0.967; widened allowance'),
'GZ2012':(.015,.06,'C1017','allowance'),
'OPA2192':(1.1064,1.40,'C110074','historical catalog; widened allowance'),
'OPA4192':(6.2153,7.2709,'C2057935','historical catalog; retained if fitted'),
'NE5532':(.1186,.18,'C7426','historical catalog; widened allowance'),
'TL072':(.1628,.25,'C6961','historical catalog; widened allowance'),
'TMUX1108':(2.8971,3.50,'C1021800','historical catalog; widened allowance'),
'TMUX1204':(.4352,.60,'C2840022','historical catalog; widened allowance'),
'DAC80501':(8,10,'','allowance from existing supplier study'),
'SSI2131':(3.55*1.30,3.55*1.45,'','GBP3.55; planning USD/GBP 1.30–1.45, not live FX'),
'SSI2144':(3.75*1.30,3.75*1.45,'','GBP3.75; planning USD/GBP 1.30–1.45, not live FX'),
'SSI2164':(3.80*1.30,3.80*1.45,'','GBP3.80; planning USD/GBP 1.30–1.45, not live FX'),
}
def cost(c):
 r,v=c['ref'],c['val'];url='';note='Allowance: exact supplier MPN/MOQ not qualified'
 if r.startswith('TP'):return 0,0,'test pads',url,'PCB copper; no purchased component'
 if r.startswith('RV'):return .745,.996,'sixteen pots','https://www.newark.com/bourns/ptv09a-4020f-b103/rotary-potentiometer-carbon-ptv09a/dp/42Y0947','Exact PTV09A-4020F-B103: DigiKey $0.745 at 10+; Newark $0.996 at 10+' 
 if r=='J20':return .8785,1.05,'COB mating connector','https://www.lcsc.com/product-detail/C19089292.html','Catalog exact suffix; C19089292, not old C19089262'
 for key,(lo,hi,id,n) in anchors.items():
  if key in v:return lo,hi,'ICs / crystal / magnetics',('https://www.lcsc.com/product-detail/'+id+'.html') if id else '',n
 if r.startswith('U'):return .05,.25,'other logic',url,note
 if r.startswith('SW'):return .06,.18,'switches / connectors',url,note
 if r.startswith('J'):return (.25,.65,'switches / connectors',url,note) if r in ['J3','J11'] else (.04,.15,'switches / connectors',url,note)
 if r.startswith('R'):return (.01,.04,'passives',url,note) if '0.1%' in v else (.003,.015,'passives',url,note)
 if r.startswith('C'):
  bulk=('1206' in c['fp'] or '1210' in c['fp']);c0g='C0G' in v
  return (.06,.30,'passives',url,note) if bulk else ((.015,.10,'passives',url,note) if c0g else (.003,.025,'passives',url,note))
 if r.startswith('F'):return .08,.22,'protection',url,note
 if r.startswith('D'):return .015,.07,'protection',url,note
 if r.startswith('Q'):return .015,.06,'protection',url,note
 raise ValueError(c)
def estimate(folder,name):
 m=json.loads((folder/'component_manifest.json').read_text());rows=[];groups={}
 for c in m:
  lo,hi,group,url,note=cost(c);g=groups.setdefault(group,[0,0,0]);g[0]+=1;g[1]+=lo;g[2]+=hi
  rows.append({'Reference':c['ref'],'Value':c['val'],'Group':group,'Fitted USD low':round(lo,4),'Fitted USD high':round(hi,4),'Source':url,'Basis':note})
 with (ROOT/'sourcing'/f'{name}-costed-bom.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 total=[sum(r[k] for r in rows) for k in ['Fitted USD low','Fitted USD high']];pots=groups['sixteen pots'][1:]
 return {'components_in_manifest':len(rows),'test_pads_no_purchase':groups['test pads'][0],'groups':{k:{'count':v[0],'low':round(v[1],2),'high':round(v[2],2)} for k,v in groups.items()},'fitted_parts_including_pots_excluding_custom_chip':[round(v,2) for v in total],'fitted_parts_excluding_pots_and_custom_chip':[round(v-p,2) for v,p in zip(total,pots)]}
(ROOT/'sourcing').mkdir(exist_ok=True)
x={'date':'2026-10-26','currency':'USD','method':'Fitted content only; individual row catalog anchors/allowances. Not a checkout or assembly quotation.','chip_carrier':estimate(ROOT,'carrier'),'discrete_comparison':estimate(ROOT.parent/'eurorack','discrete'),'packaged_silicon_allocation':[5.50,6.50],'silicon_upfront_1000_dies_and_COB':[5500,6500]}
(ROOT/'sourcing/cost-summary.json').write_text(json.dumps(x,indent=2)+'\n');print(json.dumps(x,indent=2))
