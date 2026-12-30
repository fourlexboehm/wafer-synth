#!/usr/bin/env python3
"""Migrate the reviewed desktop board; intentionally invalidates old routing.
Run once on the reviewed board after generate.py --schematic-only. Follow with
rerouting, DRC/parity, electrical/layout audits and gated fabrication export.
"""
import csv, json, math
from pathlib import Path
import pcbnew as p
import wx
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
LIB=Path('/Applications/KiCad.app/Contents/SharedSupport/footprints')
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def xy(v):return [p.ToMM(v.x),p.ToMM(v.y)]
def box(f):
 r=f.GetBoundingBox(False,False);return [p.ToMM(v) for v in (r.GetLeft(),r.GetTop(),r.GetRight(),r.GetBottom())]
def overlaps(a,b,gap=.25):return not (a[2]+gap<=b[0] or b[2]+gap<=a[0] or a[3]+gap<=b[1] or b[3]+gap<=a[1])
def hits_line(a,c,r,pad=.24):
 lo,hi=0.,1.
 for x,d,mn,mx in [(a[0],c[0]-a[0],r[0]-pad,r[2]+pad),(a[1],c[1]-a[1],r[1]-pad,r[3]+pad)]:
  if abs(d)<1e-12:
   if x<mn or x>mx:return False
  else:
   left,right=sorted(((mn-x)/d,(mx-x)/d));lo=max(lo,left);hi=min(hi,right)
   if lo>hi:return False
 return True
def main():
 project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
 parts=json.loads((ROOT/'component_manifest.json').read_text());manifest={c['ref']:c for c in parts}
 fs={f.GetReference():f for f in b.GetFootprints()};assert 'U59' not in fs,'Migration already applied'
 oldboxes={r:box(f) for r,f in fs.items()};oldpos={r:(xy(f.GetPosition()),f.GetOrientationDegrees()) for r,f in fs.items()}
 changes=[];placed=set()
 usb=[(xy(t.GetStart()),xy(t.GetEnd())) for t in b.GetTracks() if not isinstance(t,p.PCB_VIA) and t.GetLayer()==p.F_Cu and t.GetNetname() in {'D+','D-','USB_DP','USB_DM'}]
 def setpos(ref,x,y,angle=0):
  fs[ref].SetPosition(mm(x,y));fs[ref].SetOrientationDegrees(angle)
 def load(ref):
  c=manifest[ref];lib,name=c['fp'].split(':');f=p.FootprintLoad(str(LIB/(lib+'.pretty')),name)
  f.SetReference(ref);f.SetValue(c['val']);f.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]));f.Reference().SetVisible(False);f.Value().SetVisible(False)
  if ref in fs:b.Delete(fs[ref])
  b.Add(f);fs[ref]=f
  for pad in f.Pads():
   n=c['pins'].get(pad.GetNumber());pad.SetNet(b.FindNet(n)) if n else pad.SetNetCode(0)
  clone=f.Duplicate();clone.SetPosition(mm(0,0));p.FootprintSave(str(ROOT/'WaferSynth.pretty'),clone)
 for ref in ['J11','U59','C227']:load(ref)
 for ref,c in manifest.items():fs[ref].SetValue(c['val'])
 setpos('J11',10,172,90)
 # Six standoffs distributed over the full board, not four along one edge.
 mounts=[('H452',4,24),('H453',186,8),('H454',4,186),('H455',186,186),('MH5',4,95),('MH6',186,120)]
 for ref,x,y in mounts:
  if ref not in fs:
   f=p.FootprintLoad(str(LIB/'MountingHole.pretty'),'MountingHole_3.2mm_M3');f.SetReference(ref)
   f.SetAttributes(p.FP_BOARD_ONLY|p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES|p.FP_DNP);f.Reference().SetVisible(False);f.Value().SetVisible(False);b.Add(f);fs[ref]=f
  setpos(ref,x,y)
 reserves=[(x-9,y-9,x+9,y+9) for y in [45,85,125,165] for x in [30,70,110,150]]
 # Only these components may be repacked. Everything else stays in its circuit group.
 bypass=[('C28','U1','6'),('C23','U1','23'),('C24','U1','39')]
 bypass += [(r,'U1',pin) for r,pin in [('C16','1'),('C17','11'),('C18','20'),('C19','30'),('C20','38'),('C21','44'),('C22','46'),('C15','54')]]
 bypass += [('C25','U2','1'),('C26','U2','5'),('C27','U2','1'),('C14','U2','5')]
 bypass += [(r,u,pin) for u,r,pin in [('U10','C30','16'),('U11','C31','16'),('U12','C32','14'),('U13','C33','1'),('U14','C35','8'),('U14','C36','4'),('U15','C38','13'),('U18','C51','13'),('U21','C64','13'),('U58','C225','24'),('U59','C227','5')]]
 for u,c in [(16,43),(17,49),(52,213),(53,215),(19,56),(20,62),(54,217),(55,219),(22,69),(23,75),(56,221),(57,223),(48,191),(49,193),(50,195),(51,197)]:
  plus,minus=('16','9') if u in [48,49] else ('8','4')
  bypass += [(f'C{c}',f'U{u}',plus),(f'C{c+1}',f'U{u}',minus)]
 for v in range(6):
  u=24+4*v;c=77+19*v
  bypass += [(f'C{c}',f'U{u}','16'),(f'C{c+1}',f'U{u}','7'),(f'C{c+4}',f'U{u+1}','6'),(f'C{c+6}',f'U{u+2}','16'),(f'C{c+7}',f'U{u+2}','8'),(f'C{c+13}',f'U{u+3}','8'),(f'C{c+14}',f'U{u+3}','4')]
 # Held capacitor is placed at the buffer input, not at the end of a long routed stub.
 holds=[]
 for f in fs.values():
  if not f.GetReference().startswith('C'):continue
  for pad in f.Pads():
   n=pad.GetNetname()
   if n.startswith('HOLD_'):
    inp=next(((g.GetReference(),q.GetNumber()) for g in fs.values() if g.GetReference().startswith('U') and 'hold buffers' in g.GetValue() for q in g.Pads() if q.GetNetname()==n and q.GetNumber() in ['3','5']),None)
    assert inp is not None;holds.append((f.GetReference(),*inp))
 feedback=[]
 for f in fs.values():
  if not f.GetReference().startswith('R'):continue
  for pad in f.Pads():
   if '_FB_' not in pad.GetNetname():continue
   inp=next(( (g.GetReference(),q.GetNumber()) for g in fs.values() if g.GetReference().startswith('U') and 'hold buffers' in g.GetValue() for q in g.Pads() if q.GetNetname()==pad.GetNetname()),None)
   if inp:feedback.append((f.GetReference(),*inp))
 timing=[('C79','U24','8'),('C98','U28','8'),('C117','U32','8'),('C136','U36','8'),('C155','U40','8'),('C174','U44','8')]
 manual={'Y1':(25.8,31.2,270),'R13':(28.8,29.2,0),'C10':(22.4,30.4,90),'C11':(28.4,32.8,0),'U15':(16,50,180),'U18':(95,50,180),'U16':(16,57.2,0),'U19':(95,57.2,0),'U22':(164,51.3,0),'U59':(7.5,11.5,0)}
 movable={r for r,_,_ in bypass+holds+timing+feedback}|set(manual)
 def obstacles(ref):return reserves+[box(f) for r,f in fs.items() if r!=ref and (r not in movable or r in placed)]
 def free(ref):
  a=box(fs[ref]);return a[0]>.55 and a[1]>.55 and a[2]<189.45 and a[3]<189.45 and not any(overlaps(a,z) for z in obstacles(ref))
 for ref,(x,y,a) in manual.items():
  setpos(ref,x,y,a)
  if not free(ref):
   found=False
   for _,dx,dy in sorted((dx*dx+dy*dy,dx*.25,dy*.25) for dx in range(-12,13) for dy in range(-12,13)):
    setpos(ref,x+dx,y+dy,a)
    if free(ref):found=True;break
   assert found,('Manual placement blocked',ref)
  placed.add(ref)
 for ref,u,pin in bypass+holds+timing+feedback:
  f=fs[ref];target=next(a for a in fs[u].Pads() if a.GetNumber()==pin);tx,ty=xy(target.GetPosition())
  sig=next(a for a in f.Pads() if a.GetNetname()==target.GetNetname());best=None;obs=obstacles(ref)
  for angle in [0,90,180,270]:
   f.SetOrientationDegrees(angle);f.SetPosition(mm(0,0));sx,sy=xy(sig.GetPosition());bounds=box(f)
   for dx in range(-40 if ref.startswith('R') else -24,41 if ref.startswith('R') else 25):
    for dy in range(-40 if ref.startswith('R') else -24,41 if ref.startswith('R') else 25):
     x,y=tx+dx*.25,ty+dy*.25
     # Set signal pad near the target IC pad.
     a=(bounds[0]+x-sx,bounds[1]+y-sy,bounds[2]+x-sx,bounds[3]+y-sy)
     d=math.hypot(dx*.25,dy*.25)
     if d<.8 or (best and d>=best[0]):continue
     if a[0]<.55 or a[1]<.55 or a[2]>189.45 or a[3]>189.45:continue
     if any(overlaps(a,z) for z in obs) or any(hits_line(q,t,a) for q,t in usb):continue
     best=(d,x-sx,y-sy,angle)
  assert best,('No placement',ref,u)
  _,x,y,a=best;setpos(ref,x,y,a);placed.add(ref)
  changes.append({'ref':ref,'target':u+'.'+pin,'supply_or_signal_pad_distance_mm':best[0]})
 moved={r for r,f in fs.items() if r not in oldpos or oldpos[r]!=(xy(f.GetPosition()),f.GetOrientationDegrees())}
 ripnets={a.GetNetname() for r in moved for a in fs[r].Pads() if a.GetNetname() and a.GetNetname()!='GND' and not a.GetNetname().startswith('unconnected-')}
 # Keep the established USB main pair; its ESD branches are pre-routed separately.
 ripnets -= {'D+','D-','USB_DP','USB_DM'}
 changedboxes=[oldboxes[r] for r in moved if r in oldboxes]+[box(fs[r]) for r in moved]
 for t in list(b.GetTracks()):
  q=xy(t.GetPosition()) if isinstance(t,p.PCB_VIA) else None
  points=[q] if q else [xy(t.GetStart()),xy(t.GetEnd())]
  hit=any(a-.4<=x<=c+.4 and d-.4<=y<=e+.4 for a,d,c,e in changedboxes for x,y in points)
  if t.GetNetname() in ripnets or (hit and t.GetNetname() not in {'D+','D-','USB_DP','USB_DM'}):b.Delete(t)
 for z in list(b.Zones()):b.Delete(z)
 # Store the real placement, not generator packing coordinates.
 for c in parts:
  f=fs[c['ref']];c['pos']=xy(f.GetPosition());c['angle']=f.GetOrientationDegrees()
 (ROOT/'component_manifest.json').write_text(json.dumps(parts,indent=2)+'\n')
 with (ROOT/'sourcing/bom.csv').open('w',newline='') as out:
  w=csv.writer(out);w.writerow(['Reference','Value','Footprint','Status'])
  for c in parts:w.writerow([c['ref'],c['val'],c['localfp'],'PROTOTYPE - procurement review required'])
 for t in list(b.GetDrawings()):
  if isinstance(t,p.PCB_TEXT) and t.GetLayer()==p.F_SilkS:b.Delete(t)
 for text,x,y in [('CUSTOM POWER: +12 / GND / -12 / +5',40,183),('USB + ANALOG POWER REQUIRED',40,185.5),('DESKTOP REV D / ENGINEERING PROTOTYPE',95,188.5)]:
  t=p.PCB_TEXT(b);t.SetText(text);t.SetPosition(mm(x,y));t.SetTextSize(mm(.8,.8));t.SetTextThickness(p.FromMM(.12));t.SetLayer(p.F_SilkS if text.startswith('DESKTOP') else p.B_SilkS);t.SetMirrored(not text.startswith('DESKTOP'));b.Add(t)
 b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 (ROOT/'routing/desktop_placement_changes.json').write_text(json.dumps({'moved':sorted(moved),'local_capacitors':changes,'scope':'Placement/routing work in progress; run native DRC and release audits'},indent=2)+'\n')
 (ROOT/'mounting-holes.json').write_text(json.dumps({'board_mm':[190,190],'mounts':[{'reference':r,'center_mm':[x,y],'drill_mm':3.2} for r,x,y in mounts],'hardware':'M3 insulating standoffs/washer system; keep body diameter <=6mm. Length must be chosen from actual pot/panel stack.','status':'Full-board support pattern; enclosure/panel stack and pot-tab fit require dry fit.'},indent=2)+'\n')
 print('Moved',len(moved),'footprints;',len(list(b.GetTracks())),'retained routing items; rerouting required')
if __name__=='__main__':main()
