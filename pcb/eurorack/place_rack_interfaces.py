#!/usr/bin/env python3
"""Place new rack parts against existing rear bodies and front solder pads.
The rear IDC housing intentionally overhangs the PCB top edge by ~2mm,
inside the existing 8.25mm panel-to-PCB offset. All drill/copper stays on board.
"""
import json,math
from pathlib import Path
import wx,pcbnew as p
from rack_interfaces import POWER_POSITIONS
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
fps={f.GetReference():f for f in b.GetFootprints()};new=set(POWER_POSITIONS)
def box(f):
 a=f.GetBoundingBox(False,False) if isinstance(f,p.FOOTPRINT) else f.GetBoundingBox()
 return tuple(p.ToMM(v) for v in (a.GetLeft(),a.GetTop(),a.GetRight(),a.GetBottom()))
def gap(a,c):return math.hypot(max(a[0]-c[2],c[0]-a[2],0),max(a[1]-c[3],c[1]-a[3],0))
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
obstacles=[]
for ref,f in fps.items():
 if ref in new:continue
 if ref.startswith('RV'):
  obstacles.extend((box(a),1.25) for a in f.Pads())
 else:obstacles.append((box(f),.5))
# Preserve the buck's physical arrangement. Remaining minor parts choose the
# nearest free 0.25mm location; no existing component is moved.
targets=dict(POWER_POSITIONS);targets.update({'J11':(24,4.25,90),'F1':(3.5,9.5,0),'D1':(24,12,0),'F2':(32,98,0),'D2':(32,106,0),'J3':(61,4,0),'U61':(61,8,0),'R221':(57,9,0),'R222':(67,8,0),'Q2':(69,11,0),'R223':(71,13,90),'C235':(72,9,90),'C236':(55,8,90),'C227':(36.5,100,90),'C228':(35.5,105,90),'L1':(48.25,105,0),'C232':(41,95,0),'J14':(76,103,0),'R219':(79,96,0),'D3':(79.5,106,90),'J15':(101,108,90)})
order=['J11','U59','L1','C227','C228','C229','C230','C231','R217','R218','C232','L2','C233','U60','J3','U61','F1','D1','F2','D2','J12','J13','J14','J15','Q2','C236','R221','R222','R223','C235','R219','D3','R220','C234']
placed={}
for ref in order:
 f=fps[ref];x,y,a=targets[ref];f.SetOrientationDegrees(a)
 candidates=[(0,x,y,a)]
 if ref!='J11':
  for xx in [i*.25 for i in range(4,505)]:
   for yy in [i*.25 for i in list(range(4,69))+list(range(376,441))]:
    for aa in [a,(a+90)%360]:
     cost=math.hypot(xx-x,yy-y)+(0 if aa==a else 1)
     if cost<22:candidates.append((cost,xx,yy,aa))
 for _,xx,yy,aa in sorted(candidates):
  f.SetOrientationDegrees(aa);f.SetPosition(mm(xx,yy));bb=box(f)
  if ref!='J11' and (bb[0]<.5 or bb[1]<.5 or bb[2]>126.5 or bb[3]>111.5):continue
  if any(gap(bb,o)<clear-1e-6 for o,clear in obstacles):continue
  placed[ref]=[xx,yy,aa];obstacles.append((bb,.5));break
 else:
  print('CANDIDATE',bb,'conflicts',[(o,c) for o,c in obstacles if gap(bb,o)<c-1e-6],flush=True)
  raise RuntimeError('Cannot place '+ref)
 print(ref,placed[ref],flush=True)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
(ROOT/'routing/rack_placement.json').write_text(json.dumps(placed,indent=2)+'\n')
