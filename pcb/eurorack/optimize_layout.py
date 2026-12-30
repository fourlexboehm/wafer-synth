#!/usr/bin/env python3
"""Optimize electrical locality by swapping compatible footprint placement slots.
Preserves board outline, front controls, solder access and reserved areas.
Never routes. Run with KiCad Python.
"""
import json,math,random,collections,time
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
random.seed(26016)
source=ROOT/'layout-archive/pre-optimization/discrete.kicad_pcb'
b=p.LoadBoard(str(source));project=(ROOT/'discrete.kicad_pro').read_text()
fps={f.GetReference():f for f in b.GetFootprints()}
manifest={c['ref']:c for c in json.loads((ROOT/'component_manifest.json').read_text())}
# All occupied slots retain an identically sized/structured package.
fixed={'R16','R17','C10','C11'}
refs=[r for r,f in fps.items() if r in manifest and f.GetAttributes()&p.FP_SMD and r not in fixed]
slots=[];initial={};pads={};buckets=collections.defaultdict(list)
for r in refs:
 f=fps[r];pos=f.GetPosition();a=math.radians(f.GetOrientationDegrees())
 slots.append((p.ToMM(pos.x),p.ToMM(pos.y),f.GetOrientationDegrees()));initial[r]=len(slots)-1
 # Board uses rear-side packages; derive offsets at zero rotation.
 rows=[]
 for pad in f.Pads():
  net=pad.GetNetname()
  if not net or net.startswith('unconnected-'):continue
  dx=p.ToMM(pad.GetPosition().x-pos.x);dy=p.ToMM(pad.GetPosition().y-pos.y)
  rows.append((net,dx*math.cos(a)-dy*math.sin(a),dx*math.sin(a)+dy*math.cos(a)))
 pads[r]=rows
 # Match actual dimensions as well as library package, avoiding custom variants.
 bb=f.GetBoundingBox(False,False)
 dims=tuple(sorted((round(p.ToMM(bb.GetWidth()),3),round(p.ToMM(bb.GetHeight()),3))))
 buckets[(manifest[r]['fp'],dims)].append(r)
movable=[v for v in buckets.values() if len(v)>1]
netnodes=collections.defaultdict(list)
for r,f in fps.items():
 if r in pads:
  for net,dx,dy in pads[r]:netnodes[net].append((r,dx,dy))
 else:
  for pad in f.Pads():
   net=pad.GetNetname()
   if net and not net.startswith('unconnected-'):netnodes[net].append((None,p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y)))
power={'GND','+12V_A','-12V_A','+5V_A','+3V3','+1V1','VBUS'}
netnodes={n:v for n,v in netnodes.items() if n not in power and len(v)>1}
rnets={r:{n for n,dx,dy in pads[r] if n in netnodes} for r in refs}
weights={n:(12 if n.startswith(('HOLD_','TCAP_','XIN','XOUT')) else 4 if n.startswith(('FC1','FC2','FC3','FC4','PITCH_FB','AMP_FB')) else 1) for n in netnodes}
def point(r,dx,dy,state):
 if r is None:return dx,dy
 x,y,a=slots[state[r]];a=math.radians(a)
 return x+dx*math.cos(a)+dy*math.sin(a),y-dx*math.sin(a)+dy*math.cos(a)
def cost(n,state):
 pts=[point(*v,state) for v in netnodes[n]]
 return (max(x for x,y in pts)-min(x for x,y in pts)+max(y for x,y in pts)-min(y for x,y in pts))*weights[n]
# Explicit bypass-to-owner penalties; choose owners by the preserved validated
# desktop layout's nearest same-rail IC supply pad within the same subsystem.
old=p.LoadBoard(str(ROOT.parent/'discrete/discrete.kicad_pcb'));of={f.GetReference():f for f in old.GetFootprints()}
ownerterms=collections.defaultdict(list);ownerlist=[]
for r in refs:
 if not r.startswith('C'):continue
 ns={n for n,dx,dy in pads[r]}
 if not ns or not ns<=power or 'GND' not in ns:continue
 rail=ns-{'GND'}
 candidates=[]
 for u in refs:
  if not u.startswith('U') or manifest[u]['group']!=manifest[r]['group']:continue
  for q in of[u].Pads():
   if q.GetNetname() in rail:
    cp=of[r].GetPosition();qp=q.GetPosition();candidates.append((math.hypot(cp.x-qp.x,cp.y-qp.y),u,q.GetNetname()))
 if not candidates:continue
 _,u,railname=min(candidates)
 a=next((dx,dy) for n,dx,dy in pads[r] if n==railname)
 us=[(dx,dy) for n,dx,dy in pads[u] if n==railname]
 if not us:continue
 term=(r,a,u,us);ownerlist.append(term);ownerterms[r].append(term);ownerterms[u].append(term)
def bypass(term,state):
 r,offset,u,choices=term;a=point(r,*offset,state)
 return min(math.dist(a,point(u,*q,state)) for q in choices)*6
state=initial.copy();cache={n:cost(n,state) for n in netnodes}
score=sum(cache.values())+sum(bypass(t,state) for t in ownerlist);startscore=score;bestscore=score;best=state.copy()
start=time.time()
for it in range(140000):
 bucket=random.choice(movable);a,c=random.sample(bucket,2)
 affected=rnets[a]|rnets[c];terms=list({id(t):t for t in ownerterms[a]+ownerterms[c]}.values())
 before=sum(cache[n] for n in affected)+sum(bypass(t,state) for t in terms)
 state[a],state[c]=state[c],state[a]
 new={n:cost(n,state) for n in affected};after=sum(new.values())+sum(bypass(t,state) for t in terms);delta=after-before
 temp=8*(1-it/140000)**3+.025
 if delta<=0 or random.random()<math.exp(-min(delta/temp,700)):
  cache.update(new);score+=delta
  if score<bestscore:bestscore=score;best=state.copy()
 else:state[a],state[c]=state[c],state[a]
 if it%35000==0:print('Iteration',it,'best weighted locality',round(bestscore),flush=True)
for r in refs:
 x,y,a=slots[best[r]];fps[r].SetPosition(p.VECTOR2I(round(x*1e6),round(y*1e6)));fps[r].SetOrientationDegrees(a)
for t in list(b.GetTracks()):b.Delete(t)
for z in list(b.Zones()):b.Delete(z)
b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
def metrics(st):
 lengths={n:cost(n,st)/weights[n] for n in netnodes}
 dec=[bypass(t,st)/6 for t in ownerlist]
 return {'nonpower_net_bounding_box_sum_mm':sum(lengths.values()),'sensitive_net_bounding_box_sum_mm':sum(v for n,v in lengths.items() if weights[n]>=4),'bypass_mean_supply_pad_distance_mm':sum(dec)/len(dec),'bypass_max_supply_pad_distance_mm':max(dec),'net_bounding_boxes_mm':lengths}
report={'status':'unrouted placement optimization, not a routability proof','method':'compatible footprint slot swaps; weighted pin bounding boxes and explicit bypass proximity','iterations':140000,'elapsed_seconds':time.time()-start,'before':metrics(initial),'after':metrics(best),'weighted_objective_before':startscore,'weighted_objective_after':bestscore,'moved_components':sum(initial[r]!=best[r] for r in refs),'positions':{r:slots[best[r]] for r in refs},'bypass_terms':ownerlist}
(ROOT/'layout-optimization.json').write_text(json.dumps(report,indent=2)+'\n')
print('Moved',report['moved_components'],'components; objective',round(startscore),'->',round(bestscore),flush=True)
