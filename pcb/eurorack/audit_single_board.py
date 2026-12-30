#!/usr/bin/env python3
"""Independently check side allocation and physical solder-access clearances."""
import json,math
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
fps={f.GetReference():f for f in b.GetFootprints()}
def box(o):
 r=o.GetBoundingBox(False,False) if isinstance(o,p.FOOTPRINT) else o.GetBoundingBox()
 return tuple(p.ToMM(x) for x in (r.GetLeft(),r.GetTop(),r.GetRight(),r.GetBottom()))
def gap(a,c):return math.hypot(max(a[0]-c[2],c[0]-a[2],0),max(a[1]-c[3],c[1]-a[3],0))
smd=[f for f in fps.values() if f.GetAttributes()&p.FP_SMD]
assert all(f.IsOnLayer(p.B_Cu) for f in smd), 'SMD on front'
assert all(fps['RV'+str(i)].IsOnLayer(p.F_Cu) for i in range(1,17))
body_gap=min(gap(box(f),box(g)) for i,f in enumerate(smd) for g in smd[i+1:]);assert body_gap>=.499,body_gap
pot_pad_gap=min(gap(box(f),box(a)) for f in smd for i in range(1,17) for a in fps['RV'+str(i)].Pads());assert pot_pad_gap>=1.249,pot_pad_gap
manifest=json.loads((ROOT/'component_manifest.json').read_text())
for c in manifest:
 assert c['ref'] in fps,c['ref']
 actual={a.GetNumber():a.GetNetname() for a in fps[c['ref']].Pads()}
 for num,net in c['pins'].items():
  if net:assert actual[num]==net,(c['ref'],num,net,actual[num])
record={'component_count':len(manifest),'smd_count':len(smd),'smd_side':'B.Cu','front_pots':16,'minimum_smd_body_gap_mm':body_gap,'minimum_pot_pad_edge_to_smd_body_mm':pot_pad_gap,'scope':'Rack interface revision: side allocation, body spacing and manifest pins only; not electrical performance or mechanical qualification'}
(ROOT/'routing/single-board-audit.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
