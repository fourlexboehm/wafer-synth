#!/usr/bin/env python3
"""Pack only the added chip circuitry, respecting fixed backside parts and THT pads."""
import json,math
from pathlib import Path
import pcbnew as p,wx
APP=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'wafersynth.kicad_pcb'));m=json.loads((ROOT/'component_manifest.json').read_text());f={x.GetReference():x for x in b.GetFootprints()}
new={c['ref'] for c in m if c['group'].startswith('chip_')}
assert all(t.GetNetname() in {'D+','D-','USB_DP','USB_DM'} for t in b.GetTracks()), 'Refusing to move parts on routed output'
def rect(bb):return tuple(p.ToMM(x) for x in (bb.GetX(),bb.GetY(),bb.GetRight(),bb.GetBottom()))
def inflate(r,margin):return r[0]-margin,r[1]-margin,r[2]+margin,r[3]+margin
def overlaps(a,z):return a[0]<z[2] and a[2]>z[0] and a[1]<z[3] and a[3]>z[1]
occupied=[]
for ref,fp in f.items():
 if ref in new:continue
 if fp.GetLayer()==p.B_Cu:occupied.append(inflate(rect(fp.GetBoundingBox(False,False)),.2))
 else:
  for pad in fp.Pads():occupied.append(inflate(rect(pad.GetBoundingBox()),.35))
preferred={'J20':(74,61.5),'U70':(57,61),'C300':(52,57),'R300':(61,57),'R301':(61,60),'R302':(48,53),'R303':(48,56),'R304':(48,59),'R305':(48,62),'R306':(48,65),'R307':(61,65),'R308':(58,67),'R309':(86,65),'R310':(86,56),'U71':(91,57),'C301':(91,62),'C302':(91,66),'C303':(66,52),'C304':(72,52),'C305':(78,52),'C306':(66,71),'C307':(74,71),'C308':(78,88),'C309':(78,94),'R311':(84,88),'R312':(84,94),'TP30':(97,57),'TP31':(97,65),'TP32':(57,72),'TP33':(52,72),'TP34':(72,88),'TP35':(72,94)}
order=sorted(new,key=lambda r:(0 if r=='J20' else 1 if r=='U70' else 2 if r=='U71' else 3, r))
for ref in order:
 fp=f[ref];x0,y0=preferred[ref];bb=rect(fp.GetBoundingBox(False,False));pos=fp.GetPosition();old=(p.ToMM(pos.x),p.ToMM(pos.y));delta=(bb[0]-old[0],bb[1]-old[1],bb[2]-old[0],bb[3]-old[1])
 candidates=sorted(((x0+dx*.5,y0+dy*.5) for dx in range(-24,25) for dy in range(-24,25)),key=lambda xy:(xy[0]-x0)**2+(xy[1]-y0)**2)
 for x,y in candidates:
  box=(x+delta[0],y+delta[1],x+delta[2],y+delta[3])
  if box[0]<2 or box[1]<2 or box[2]>125 or box[3]>110:continue
  if any(overlaps(inflate(box,.15),z) for z in occupied):continue
  fp.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)));occupied.append(inflate(box,.15));break
 else:raise RuntimeError('No legal position for '+ref)
 print(ref, x,y)
for c in m:
 fp=f[c['ref']];c['pos']=[p.ToMM(fp.GetPosition().x),p.ToMM(fp.GetPosition().y)];c['angle']=fp.GetOrientationDegrees()
(ROOT/'component_manifest.json').write_text(json.dumps(m,indent=2)+'\n');b.BuildConnectivity();p.SaveBoard(str(ROOT/'wafersynth.kicad_pcb'),b)
