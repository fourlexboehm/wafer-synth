#!/usr/bin/env python3
"""Placement feasibility only; retain the desktop circuit while testing a 26 HP board."""
import json,math,shutil
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
W,H=127,112
PANEL_OFFSET=(2.39,8.25)
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def xy(v):return p.ToMM(v.x),p.ToMM(v.y)
def bounds(f):
 b=f.GetBoundingBox(False,False) if isinstance(f,p.FOOTPRINT) else f.GetBoundingBox();return tuple(p.ToMM(v) for v in (b.GetLeft(),b.GetTop(),b.GetRight(),b.GetBottom()))
def expanded(a,g):return a[0]-g,a[1]-g,a[2]+g,a[3]+g
def overlap(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
def main():
 target=ROOT/'discrete.kicad_pcb'
 if target.exists() and list(p.LoadBoard(str(target)).GetTracks()):
  raise RuntimeError('Refusing to overwrite routed Eurorack board; preserve it and restore routing/unrouted.kicad_pcb for a new placement study')
 b=p.LoadBoard(str(ROOT.parent/'discrete/discrete.kicad_pcb'))
 project=(ROOT/'discrete.kicad_pro').read_text()
 for t in list(b.GetTracks()):b.Delete(t)
 for z in list(b.Zones()):b.Delete(z)
 for d in list(b.GetDrawings()):b.Delete(d)
 fps={f.GetReference():f for f in b.GetFootprints()}
 for f in fps.values():
  f.Reference().SetVisible(False);f.Value().SetVisible(False)
  f.Reference().SetLayer(p.F_Fab);f.Value().SetLayer(p.F_Fab)
 parts=json.loads((ROOT/'component_manifest.json').read_text());parts={c['ref']:c for c in parts}
 groups=json.loads((ROOT/'groups.json').read_text());groupof={ref:g for g,refs in groups.items() for ref in refs}
 centers=[(x-PANEL_OFFSET[0],y-PANEL_OFFSET[1]) for y in [25,55,85] for x in [16,41,66,91,116]]+[(16-PANEL_OFFSET[0],111-PANEL_OFFSET[1])]
 fixed=[];keep=[];front=[]
 for i,(x,y) in enumerate(centers,1):
  f=fps['RV'+str(i)];f.SetPosition(mm(x-7,y+2.5));f.SetOrientationDegrees(0);fixed.append(f.GetReference());front.append(expanded((x-9,y-9,x+9,y+9),.5))
  for a in f.Pads():keep.append(expanded(bounds(a),1.25))
 # Planned front I/O and MIDI receiver; conservative reserved strip on rear.
 # +12 V-to-5 V converter/filter and protection get their own reserved area.
 reserves=[{'name':'Front audio/MIDI/USB interface and receiver reserve','box_mm':[29,94,124,111]}, {'name':'Rack conversion and protection reserve','box_mm':[2,2,29,15]}]
 keep.extend(r['box_mm'] for r in reserves)
 # Existing headers are reference placeholders; output/power replacement remains pending.
 for ref,pos in [('J3',(61,2.5)),('J4',(101,12)),('J10',(52,90)),('J11',(35,5))]:
  f=fps[ref]
  if f.IsOnLayer(p.F_Cu):f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
  f.SetOrientationDegrees(90 if ref=='J11' else 0);f.SetPosition(mm(*pos));fixed.append(ref);keep.append(expanded(bounds(f),.5))
 holes=sorted((f for r,f in fps.items() if r.startswith('H')),key=lambda f:f.GetReference())
 for f,pos in zip(holes,[(4,4),(123,4),(4,90),(123,108)]):
  f.SetPosition(mm(*pos));fixed.append(f.GetReference());keep.append(expanded(bounds(f),1))
 for f in fps.values():
  if f.GetReference() in fixed:continue
  if (f.GetAttributes()&p.FP_SMD or f.GetReference().startswith('TP')) and f.IsOnLayer(p.F_Cu):f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
  f.Reference().SetVisible(False);f.Value().SetVisible(False)
 anchors={'controller':(61,22),'control_logic':(95,17),'dac_reference':(26,23),'analog_power':(14,19),'vca_and_output':(70,88),'panel_controls':(110,88)}
 for k in range(3):anchors['hold_bank_'+str(k)]=(24+k*40,88)
 for v in range(1,7):anchors['voice_'+str(v)]=(23+((v-1)%3)*40,39+((v-1)//3)*32)
 # Hash rectangular obstacles to make nearest-free placement fast.
 spatial={};rects=[]
 def add(a):
  i=len(rects);rects.append(a)
  for ix in range(math.floor(a[0]/5),math.floor(a[2]/5)+1):
   for iy in range(math.floor(a[1]/5),math.floor(a[3]/5)+1):spatial.setdefault((ix,iy),set()).add(i)
 def clear(a):
  if a[0]<.75 or a[1]<.75 or a[2]>W-.75 or a[3]>H-.75:return False
  ids=set()
  for ix in range(math.floor(a[0]/5),math.floor(a[2]/5)+1):
   for iy in range(math.floor(a[1]/5),math.floor(a[3]/5)+1):ids.update(spatial.get((ix,iy),()))
  return not any(overlap(a,rects[i]) for i in ids)
 for a in keep:add(a)
 pending=[f for r,f in fps.items() if r not in fixed]
 def area(f):a=bounds(f);return (a[2]-a[0])*(a[3]-a[1])
 # ICs first. Bypass and analog timing/hold caps before ordinary resistors.
 pending.sort(key=lambda f:(0 if f.GetReference().startswith(('U','Y','SW')) else 1 if f.GetReference().startswith('C') else 2,-area(f)))
 placed=set(fixed);nets={r:{a.GetNetname() for a in f.Pads() if a.GetNetname()} for r,f in fps.items()}
 globalnets={'GND','+12V_A','-12V_A','+5V_A','+3V3','+1V1','DAC_BUS','VREF_2V5','PWM_1V25','SPI_SCLK','SPI_MOSI','MUX_A0','MUX_A1','MUX_A2'}
 supply={'GND','+12V_A','-12V_A','+5V_A','+3V3','+1V1'}
 decouplers={};last=None
 for g,refs in groups.items():
  for r in refs:
   if r.startswith('U'):last=r
   elif r.startswith('C') and nets[r] and nets[r]<=supply and last:decouplers[r]=last
 moves=[]
 for idx,f in enumerate(pending):
  ref=f.GetReference();group=groupof.get(ref,'controller');target=anchors[group]
  near=[]
  owner=decouplers.get(ref)
  if owner in placed:
   rail=nets[ref]-{'GND'};near=[xy(a.GetPosition()) for a in fps[owner].Pads() if a.GetNetname() in rail]
  if not near and not ref.startswith('U'):
   shared=[]
   for r in groups.get(group,[]):
    if r in placed and (nets[ref]&nets[r])-globalnets:shared.append(xy(fps[r].GetPosition()))
   near=shared
  if near:target=(sum(x for x,y in near)/len(near),sum(y for x,y in near)/len(near))
  tx,ty=target;best=None
  # Grid positions sorted by proximity to electrical anchor.
  points=sorted(((x*.5,y*.5) for x in range(2,int(W*2)-1) for y in range(2,int(H*2)-1)),key=lambda a:(a[0]-tx)**2+(a[1]-ty)**2)
  for angle in ([0,90] if ref.startswith(('R','C','TP')) else [0]):
   f.SetOrientationDegrees(angle);f.SetPosition(mm(0,0));a=expanded(bounds(f),.25)
   for x,y in points:
    z=(a[0]+x,a[1]+y,a[2]+x,a[3]+y)
    if not clear(z):continue
    score=math.dist((x,y),target)
    if best is None or score<best[0]:best=(score,x,y,angle,z)
    break
  if best is None:raise RuntimeError('No space for '+ref)
  _,x,y,angle,z=best;f.SetOrientationDegrees(angle);f.SetPosition(mm(x,y));add(z);placed.add(ref);moves.append({'ref':ref,'position_mm':[x,y],'angle_deg':angle,'layer':b.GetLayerName(f.GetLayer())})
  if idx%50==0:print('Placed',idx+1,'of',len(pending),'last',ref,flush=True)
 for a,c in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
  d=p.PCB_SHAPE();d.SetShape(p.SHAPE_T_SEGMENT);d.SetStart(mm(*a));d.SetEnd(mm(*c));d.SetLayer(p.Edge_Cuts);d.SetWidth(p.FromMM(.05));b.Add(d)
 for i,(x,y) in enumerate(centers,1):
  d=p.PCB_SHAPE();d.SetShape(p.SHAPE_T_CIRCLE);d.SetCenter(mm(x,y));d.SetEnd(mm(x+10,y));d.SetLayer(b.GetLayerID('User.Drawings'));d.SetWidth(p.FromMM(.15));b.Add(d)
 for r in reserves:
  x,y,u,v=r['box_mm']
  for a,c in [((x,y),(u,y)),((u,y),(u,v)),((u,v),(x,v)),((x,v),(x,y))]:
   d=p.PCB_SHAPE();d.SetShape(p.SHAPE_T_SEGMENT);d.SetStart(mm(*a));d.SetEnd(mm(*c));d.SetLayer(b.GetLayerID('User.Drawings'));d.SetWidth(p.FromMM(.2));b.Add(d)
 for f in fps.values():
  for item in list(f.GraphicalItems()):
   if item.GetLayer() in (p.F_SilkS,p.B_SilkS):item.SetLayer(p.B_Fab if f.IsOnLayer(p.B_Cu) else p.F_Fab)
 b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 report={'board_mm':[W,H],'panel_offset_mm':PANEL_OFFSET,'pot_centers_board_mm':centers,'pot_centers_panel_mm':[(x+PANEL_OFFSET[0],y+PANEL_OFFSET[1]) for x,y in centers],'smd_side':'B.Cu','smd_component_count':sum(bool(f.GetAttributes()&p.FP_SMD) for f in fps.values()),'tht_solder_pad_edge_to_smd_body_mm':1.25,'smd_body_gap_mm':.5,'reserves':reserves,'moves':moves,'status':'placement feasibility; original desktop circuit retained, rack power and front I/O not implemented, unrouted'}
 (ROOT/'single-board-placement.json').write_text(json.dumps(report,indent=2)+'\n')
 print('Completed:',len(placed),'footprints placed on',W,H,'mm',flush=True)
if __name__=='__main__':main()
