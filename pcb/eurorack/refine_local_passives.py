#!/usr/bin/env python3
"""Move passives into free space near connected pins, retaining solder access."""
import json,math,collections
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
fps={f.GetReference():f for f in b.GetFootprints()};manifest={c['ref']:c for c in json.loads((ROOT/'component_manifest.json').read_text())}
def mm(x,y):return p.VECTOR2I(round(x*1e6),round(y*1e6))
def box(o):
 q=o.GetBoundingBox(False,False) if isinstance(o,p.FOOTPRINT) else o.GetBoundingBox()
 return tuple(p.ToMM(v) for v in (q.GetLeft(),q.GetTop(),q.GetRight(),q.GetBottom()))
def expand(q,d):return q[0]-d,q[1]-d,q[2]+d,q[3]+d
def overlaps(a,c):return a[0]<c[2] and a[2]>c[0] and a[1]<c[3] and a[3]>c[1]
poses={r:(p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()) for r,f in fps.items()}
offsets={};netnodes=collections.defaultdict(list);rnets=collections.defaultdict(set)
for r,f in fps.items():
 x,y,a=poses[r];a=math.radians(a)
 for pad in f.Pads():
  n=pad.GetNetname()
  if not n or n.startswith('unconnected-'):continue
  dx=p.ToMM(pad.GetPosition().x)-x;dy=p.ToMM(pad.GetPosition().y)-y
  off=(dx*math.cos(a)-dy*math.sin(a),dx*math.sin(a)+dy*math.cos(a));offsets[(r,pad.GetNumber())]=off
  netnodes[n].append((r,pad.GetNumber()));rnets[r].add(n)
power={'GND','+12V_A','-12V_A','+5V_A','+3V3','+1V1','VBUS'}
def pt(r,num):
 x,y,a=poses[r];dx,dy=offsets[(r,num)];a=math.radians(a)
 return x+dx*math.cos(a)+dy*math.sin(a),y-dx*math.sin(a)+dy*math.cos(a)
def length(n):
 ps=[pt(*node) for node in netnodes[n]]
 return max(x for x,y in ps)-min(x for x,y in ps)+max(y for x,y in ps)-min(y for x,y in ps)
def weight(n):return 12 if n.startswith(('HOLD_','TCAP_','XIN','XOUT')) else 4 if n.startswith(('FC1','FC2','FC3','FC4','PITCH_FB','AMP_FB')) else 1
old=p.LoadBoard(str(ROOT.parent/'discrete/discrete.kicad_pcb'));of={f.GetReference():f for f in old.GetFootprints()};owners={}
for r in fps:
 if not r.startswith('C') or not rnets[r]<=power or 'GND' not in rnets[r]:continue
 rails=rnets[r]-{'GND'};cs=[]
 for u in fps:
  if u not in manifest or not u.startswith('U') or manifest[u]['group']!=manifest[r]['group']:continue
  for pad in of[u].Pads():
   if pad.GetNetname() in rails:
    a=of[r].GetPosition();c=pad.GetPosition();cs.append((math.hypot(a.x-c.x,a.y-c.y),u,pad.GetNetname()))
 if cs:
  _,u,rail=min(cs);cnum=next(a.GetNumber() for a in fps[r].Pads() if a.GetNetname()==rail)
  unums=[a.GetNumber() for a in fps[u].Pads() if a.GetNetname()==rail];owners[r]=(u,cnum,unums)
def capdist(r):
 u,num,unums=owners[r];return min(math.dist(pt(r,num),pt(u,j)) for j in unums)
fixedboxes=[]
layout=json.loads((ROOT/'single-board-placement.json').read_text())
for rsv in layout['reserves']:fixedboxes.append(rsv['box_mm'])
for i in range(1,17):
 for a in fps['RV'+str(i)].Pads():fixedboxes.append(expand(box(a),1.25))
for r,f in fps.items():
 if r.startswith(('RV','TP')):continue
 if not f.GetAttributes()&p.FP_SMD:fixedboxes.append(expand(box(f),.5))
smd={r:expand(box(f),.25) for r,f in fps.items() if f.GetAttributes()&p.FP_SMD or r.startswith('TP')}
# Fixed spatial cells, with incrementally updated component occupancy.
grid=collections.defaultdict(set);rects={**{str(i):v for i,v in enumerate(fixedboxes)},**smd}
def cells(a):return [(x,y) for x in range(math.floor(a[0]/5),math.floor(a[2]/5)+1) for y in range(math.floor(a[1]/5),math.floor(a[3]/5)+1)]
for r,a in rects.items():
 for c in cells(a):grid[c].add(r)
def clear(r,a):
 if a[0]<.75 or a[1]<.75 or a[2]>126.25 or a[3]>111.25:return False
 ids=set().union(*(grid[c] for c in cells(a)))
 return not any(k!=r and overlaps(a,rects[k]) for k in ids)
def summary():
 ns={n:length(n) for n in netnodes if n not in power and len(netnodes[n])>1}
 ds=[capdist(r) for r in owners]
 return {'nonpower_net_bounding_box_sum_mm':sum(ns.values()),'sensitive_net_bounding_box_sum_mm':sum(v for n,v in ns.items() if weight(n)>=4),'bypass_mean_supply_pad_distance_mm':sum(ds)/len(ds),'bypass_max_supply_pad_distance_mm':max(ds),'net_bounding_boxes_mm':ns}
before=summary();changes=[]
pending=[r for r in fps if r[0] in 'CR' and r[1:].isdigit() and r not in {'R16','R17','C10','C11'}]
pending.sort(key=lambda r:0 if r in owners else 1 if any(weight(n)>1 for n in rnets[r]) else 2)
for sweep in range(2):
 for idx,r in enumerate(pending):
  f=fps[r];affected=[n for n in rnets[r] if n not in power and len(netnodes[n])>1]
  def score():return sum(length(n)*weight(n) for n in affected)+(12*capdist(r) if r in owners else 0)
  original=poses[r];best=(score(),original,rects[r]);centers=[original[:2]]
  if r in owners:
   u,num,unums=owners[r];centers += [pt(u,j) for j in unums]
  elif affected:
   others=[pt(*node) for n in affected for node in netnodes[n] if node[0]!=r]
   if others:centers += [(sum(x for x,y in others)/len(others),sum(y for x,y in others)/len(others))]
  candidates={(round(cx*2)/2+dx*.5,round(cy*2)/2+dy*.5) for cx,cy in centers for dx in range(-9,10) for dy in range(-9,10)}
  oldpos=f.GetPosition();oldangle=f.GetOrientationDegrees()
  for angle in (0,90):
   f.SetPosition(mm(0,0));f.SetOrientationDegrees(angle);a=expand(box(f),.25)
   for x,y in candidates:
    q=(a[0]+x,a[1]+y,a[2]+x,a[3]+y)
    if not clear(r,q):continue
    poses[r]=(x,y,angle);value=score()
    if value<best[0]-.01:best=(value,poses[r],q)
  value,pose,q=best;poses[r]=pose
  for c in cells(rects[r]):grid[c].discard(r)
  rects[r]=q
  for c in cells(q):grid[c].add(r)
  f.SetPosition(mm(*pose[:2]));f.SetOrientationDegrees(pose[2])
  if pose!=original:changes.append({'ref':r,'from':original,'to':pose,'sweep':sweep})
  if idx%100==0:print('Sweep',sweep+1,'passive',idx,'of',len(pending),flush=True)
after=summary();b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
(ROOT/'layout-refinement.json').write_text(json.dumps({'before':before,'after':after,'moves':changes,'status':'unrouted; bounded local passive placement optimization'},indent=2)+'\n')
print('Relocations',len(changes),'; bypass max',before['bypass_max_supply_pad_distance_mm'],'->',after['bypass_max_supply_pad_distance_mm'],flush=True)
