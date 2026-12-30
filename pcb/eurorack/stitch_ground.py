#!/usr/bin/env python3
"""Add short, collision-checked ground-plane connections beside capacitors.
Ordinary vias stay outside exposed SMT pad copper. Native DRC is mandatory
following this geometric preflight, including after any future board edits.
"""
import json,math
from pathlib import Path
import wx;app=wx.App(False);wx.Log.EnableLogging(False)
import pcbnew as p
ROOT=Path(__file__).resolve().parent

def xy(v):return p.ToMM(v.x),p.ToMM(v.y)
def rect(item):
 b=item.GetBoundingBox();return tuple(p.ToMM(v) for v in (b.GetX(),b.GetY(),b.GetRight(),b.GetBottom()))
def point_box(q,r):return math.hypot(max(r[0]-q[0],0,q[0]-r[2]),max(r[1]-q[1],0,q[1]-r[3]))
def point_line(q,a,b):
 dx,dy=b[0]-a[0],b[1]-a[1];d=dx*dx+dy*dy
 t=max(0,min(1,((q[0]-a[0])*dx+(q[1]-a[1])*dy)/d)) if d else 0
 return math.hypot(q[0]-a[0]-t*dx,q[1]-a[1]-t*dy)
def hits_box(a,b,r,pad):
 r=(r[0]-pad,r[1]-pad,r[2]+pad,r[3]+pad);lo,hi=0.,1.
 for x,delta,mn,mx in ((a[0],b[0]-a[0],r[0],r[2]),(a[1],b[1]-a[1],r[1],r[3])):
  if abs(delta)<1e-12:
   if x<mn or x>mx:return False
  else:
   left,right=sorted(((mn-x)/delta,(mx-x)/delta));lo=max(lo,left);hi=min(hi,right)
   if lo>hi:return False
 return True
def line_distance(a,b,c,d):
 def cross(q,r,s):return (r[0]-q[0])*(s[1]-q[1])-(r[1]-q[1])*(s[0]-q[0])
 if cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0:return 0
 return min(point_line(a,c,d),point_line(b,c,d),point_line(c,a,b),point_line(d,a,b))
def main():
 project=(ROOT/'discrete.kicad_pro').read_text()
 b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));ground=b.FindNet('GND')
 pads=[];targets=[]
 for fp in b.GetFootprints():
  for a in fp.Pads():
   if not (a.IsOnLayer(p.F_Cu) or a.IsOnLayer(p.B_Cu)):continue
   info=(rect(a),a.GetNetname(),a.IsOnLayer(p.F_Cu),a.GetDrillSize().x>0);pads.append(info)
   if a.GetNetname()=='GND' and not a.GetDrillSize().x and (fp.GetReference().startswith('C') or fp.GetReference() in ('U1','U2','U4','J3','SW1','SW2','R14','R15')):
    targets.append((fp.GetReference(),a.GetNumber(),xy(a.GetPosition()),xy(fp.GetPosition())))
 traces=[];vias=[]
 for t in b.GetTracks():
  if isinstance(t,p.PCB_VIA):vias.append((xy(t.GetPosition()),t.GetNetname(),p.ToMM(t.GetWidth(p.F_Cu))/2))
  else:traces.append((xy(t.GetStart()),xy(t.GetEnd()),t.GetNetname(),t.GetLayer(),p.ToMM(t.GetWidth())/2))
 added=[];skipped=[];failed=[]
 for ref,num,a,origin in targets:
  if ref!='C22' and any(net=='GND' and math.dist(a,q)<2.0 for q,net,_ in vias):skipped.append((ref,num));continue
  localpads=[item for item in pads if point_box(a,item[0])<5]
  localtraces=[t for t in traces if point_line(a,t[0],t[1])<5]
  localvias=[v for v in vias if math.dist(a,v[0])<5]
  start=math.atan2(a[1]-origin[1],a[0]-origin[0]);candidate=None
  for radius in (1.1,1.4,1.8,2.2,2.6,3.0):
   for step in (0,1,-1,2,-2,3,-3,4,-4,5,-5,6,-6,7,-7,8,-8,9,-9,10,-10,11,-11,12):
    angle=start+step*math.pi/12;q=(round(a[0]+radius*math.cos(angle),3),round(a[1]+radius*math.sin(angle),3))
    if not (.85<q[0]<189.15 and .85<q[1]<189.15):continue
    if any(point_box(q,r)<(.35 if net=='GND' else .46) for r,net,_,_ in localpads):continue
    if any(net!='GND' and front and hits_box(a,q,r,.26) for r,net,front,_ in localpads):continue
    if any(math.dist(q,v)<size+.46 for v,net,size in localvias):continue
    if any(net!='GND' and point_line(q,c,d)<width+.46 for c,d,net,layer,width in localtraces):continue
    if any(net!='GND' and layer==p.F_Cu and line_distance(a,q,c,d)<width+.26 for c,d,net,layer,width in localtraces):continue
    if any(net!='GND' and point_line(v,a,q)<size+.26 for v,net,size in localvias):continue
    candidate=q;break
   if candidate:break
  if candidate is None:failed.append((ref,num));continue
  q=candidate;via=p.PCB_VIA(b);via.SetPosition(p.VECTOR2I(p.FromMM(q[0]),p.FromMM(q[1])));via.SetWidth(p.FromMM(.6));via.SetDrill(p.FromMM(.3));via.SetViaType(p.VIATYPE_THROUGH);via.SetLayerPair(p.F_Cu,p.B_Cu);via.SetNet(ground);b.Add(via)
  t=p.PCB_TRACK(b);t.SetStart(p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1])));t.SetEnd(via.GetPosition());t.SetWidth(p.FromMM(.2));t.SetLayer(p.F_Cu);t.SetNet(ground);b.Add(t)
  vias.append((q,'GND',.3));traces.append((a,q,'GND',p.F_Cu,.1));added.append({'ref':ref,'pad':num,'via_mm':q,'link_mm':math.dist(a,q)})
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 report={'added':added,'already_near_ground_via':skipped,'no_collision_free_direct_link':failed,'scope':'Geometric candidates conservatively avoid pads, holes, vias and foreign copper. Native DRC and bench tests remain required.'}
 (ROOT/'routing'/'ground_stitching.json').write_text(json.dumps(report,indent=2)+'\n')
 print('Added',len(added),'local ground connections;',len(skipped),'already within 2 mm;',len(failed),'kept existing ground routing')
if __name__=='__main__':main()
