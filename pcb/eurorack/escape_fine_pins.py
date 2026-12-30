"""Create collision-checked local pin escapes before routing long connections.
Each successful escape is saved; rerun native DRC before using it for fabrication.
"""
from finish_bridges import p,ROOT,route,xy,box,distance
import finish_bridges as grid
import math,argparse
parser=argparse.ArgumentParser();parser.add_argument('ref');parser.add_argument('pad');args=parser.parse_args()
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
f=next(f for f in b.GetFootprints() if f.GetReference()==args.ref);pad=next(a for a in f.Pads() if a.GetNumber()==args.pad);net=pad.GetNetname();start=xy(pad.GetPosition())
# A through via must clear copper on every layer, SMT pads and mechanical holes.
pads=[(a,box(a)) for f in b.GetFootprints() for a in f.Pads() if math.dist(xy(a.GetPosition()),start)<7]
tracks=[t for t in b.GetTracks() if (math.dist(xy(t.GetPosition()),start)<8 if isinstance(t,p.PCB_VIA) else distance(start,xy(t.GetStart()),xy(t.GetEnd()))<7)]
def legal(q):
 for a,r in pads:
  gap=.475 if a.GetAttribute()==p.PAD_ATTRIB_NPTH else .335
  if r[0]-gap<q[0]<r[2]+gap and r[1]-gap<q[1]<r[3]+gap:return False
 for t in tracks:
  cl=.15 if t.GetNetname() in {'+12V_A','-12V_A','+5V_A','D+','D-'} or t.GetNetname().startswith('RACK_') else .1
  if isinstance(t,p.PCB_VIA):
   if math.dist(q,xy(t.GetPosition()))<p.ToMM(t.GetWidth(p.F_Cu))/2+.225+cl+.01:return False
  elif distance(q,xy(t.GetStart()),xy(t.GetEnd()))<p.ToMM(t.GetWidth())/2+.225+cl+.01:return False
 return True
candidates=[]
for ix in range(-60,61):
 for iy in range(-60,61):
  q=(round(start[0]+ix*.05,4),round(start[1]+iy*.05,4))
  if math.dist(q,start)<=3 and legal(q):candidates.append(q)
candidates.sort(key=lambda q:math.dist(q,start));print(net,'legal via candidates',len(candidates),flush=True)
grid.STEP=.025;grid.WIDTH=.1;grid.CLEAR=.1
# Try separated candidate positions rather than many neighboring cells.
tried=[];saved=False
for q in candidates:
 if any(math.dist(q,a)<.25 for a in tried):continue
 tried.append(q)
 try:result=route(b,net,start,q,1,0,margin=1)
 except (AssertionError,RuntimeError) as e:
  print('Escape candidate rejected',q,str(e),flush=True)
  if len(tried)>=30:break
  continue
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 print('Saved escape',args.ref,args.pad,q,flush=True);saved=True;break
if not saved:raise RuntimeError('No reachable legal escape')
