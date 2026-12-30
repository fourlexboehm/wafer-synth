#!/usr/bin/env python3
"""Route the four final connections with a conservative two-layer grid search.
Run with KiCad Python and re-run native DRC after this operation.
"""
import array,heapq,json,math
from pathlib import Path
import wx;app=wx.App(False);wx.Log.EnableLogging(False)
import pcbnew as p
ROOT=Path(__file__).resolve().parent
STEP=.1;WIDTH=.1;CLEAR=.1;SAFE=.01

def xy(v):return p.ToMM(v.x),p.ToMM(v.y)
def box(a):
 r=a.GetBoundingBox();return tuple(p.ToMM(v) for v in (r.GetX(),r.GetY(),r.GetRight(),r.GetBottom()))
def distance(q,a,c):
 dx,dy=c[0]-a[0],c[1]-a[1];den=dx*dx+dy*dy
 t=max(0,min(1,((q[0]-a[0])*dx+(q[1]-a[1])*dy)/den)) if den else 0
 return math.hypot(q[0]-a[0]-t*dx,q[1]-a[1]-t*dy)
def route(b,net,start,end,sl=0,el=0,margin=8):
 xmin=max(.6,math.floor((min(start[0],end[0])-margin)/STEP)*STEP)
 ymin=max(.6,math.floor((min(start[1],end[1])-margin)/STEP)*STEP)
 xmax=min(126.4,max(start[0],end[0])+margin);ymax=min(111.4,max(start[1],end[1])+margin)
 nx=math.ceil((xmax-xmin)/STEP)+1;ny=math.ceil((ymax-ymin)/STEP)+1;n=nx*ny
 inner_allowed=set(json.loads((ROOT/'routing/inner_signal_nets.json').read_text()))
 layers=(p.F_Cu,p.B_Cu,p.In2_Cu) if net in inner_allowed else (p.F_Cu,p.B_Cu)
 blocked=[bytearray(n) for _ in layers];vblocked=bytearray(n);existing_holes={}
 def inside(q):return xmin<=q[0]<=xmax and ymin<=q[1]<=ymax
 def index(q):return round((q[1]-ymin)/STEP)*nx+round((q[0]-xmin)/STEP)
 def point(k):return xmin+(k%nx)*STEP,ymin+(k//nx)*STEP
 def raster(rectangle,test,masks):
  ix0=max(0,math.floor((rectangle[0]-xmin)/STEP));ix1=min(nx-1,math.ceil((rectangle[2]-xmin)/STEP))
  iy0=max(0,math.floor((rectangle[1]-ymin)/STEP));iy1=min(ny-1,math.ceil((rectangle[3]-ymin)/STEP))
  for iy in range(iy0,iy1+1):
   for ix in range(ix0,ix1+1):
    k=iy*nx+ix;q=(xmin+ix*STEP,ymin+iy*STEP)
    if test(q):
     for mask in masks:mask[k]=1
 def expanded(r,amount):return r[0]-amount,r[1]-amount,r[2]+amount,r[3]+amount
 def required(name):return max(CLEAR,.15 if name in {'+12V_A','-12V_A','+5V_A','D+','D-','USB_DP','USB_DM'} or name.startswith('RACK_') else .1)
 for fp in b.GetFootprints():
  for pad in fp.Pads():
   if pad.GetAttribute()==p.PAD_ATTRIB_NPTH:
    rr=expanded(box(pad),.25+WIDTH/2+SAFE)
    raster(rr,lambda q,rr=rr:rr[0]<=q[0]<=rr[2] and rr[1]<=q[1]<=rr[3],blocked)
    rr=expanded(box(pad),.25+.225+SAFE)
    raster(rr,lambda q,rr=rr:rr[0]<=q[0]<=rr[2] and rr[1]<=q[1]<=rr[3],[vblocked])
    continue
   padlayers=[i for i,l in enumerate(layers) if pad.IsOnLayer(l)]
   if not padlayers:continue
   r=box(pad)
   if pad.GetNetname()==net and pad.GetAttribute()==p.PAD_ATTRIB_PTH:
    k=index(xy(pad.GetPosition()))
    if inside(xy(pad.GetPosition())) and 0<=k<n:existing_holes[k]=xy(pad.GetPosition())
   if pad.GetNetname()!=net:
    rr=expanded(r,required(pad.GetNetname())+WIDTH/2+SAFE)
    raster(rr,lambda q,rr=rr:rr[0]<=q[0]<=rr[2] and rr[1]<=q[1]<=rr[3],[blocked[l] for l in padlayers])
   # New holes must stay out of every exposed SMT pad, including this net.
   rr=expanded(r,.225+CLEAR+SAFE)
   raster(rr,lambda q,rr=rr:rr[0]<=q[0]<=rr[2] and rr[1]<=q[1]<=rr[3],[vblocked])
 for item in b.GetTracks():
  if isinstance(item,p.PCB_VIA):
   q=xy(item.GetPosition());rad=p.ToMM(item.GetWidth(p.F_Cu))/2
   if item.GetNetname()==net:
    k=index(q)
    if inside(q) and 0<=k<n:existing_holes[k]=q
   if item.GetNetname()!=net:
    guard=rad+required(item.GetNetname())+WIDTH/2+SAFE;r=(q[0]-guard,q[1]-guard,q[0]+guard,q[1]+guard)
    raster(r,lambda a,q=q,g=guard:math.dist(a,q)<g,blocked)
   guard=rad+.225+required(item.GetNetname())+SAFE;r=(q[0]-guard,q[1]-guard,q[0]+guard,q[1]+guard)
   raster(r,lambda a,q=q,g=guard:math.dist(a,q)<g,[vblocked])
  else:
   if item.GetNetname()==net:continue
   a=xy(item.GetStart());c=xy(item.GetEnd());rad=p.ToMM(item.GetWidth())/2
   # Every new via crosses all copper layers, including In2 signals even when
   # this net itself is restricted to the outer layers.
   checks=[(rad+required(item.GetNetname())+.225+SAFE,[vblocked])]
   if item.GetLayer() in layers:
    checks.append((rad+required(item.GetNetname())+WIDTH/2+SAFE,[blocked[layers.index(item.GetLayer())]]))
   for guard,masks in checks:
    r=(min(a[0],c[0])-guard,min(a[1],c[1])-guard,max(a[0],c[0])+guard,max(a[1],c[1])+guard)
    raster(r,lambda q,a=a,c=c,g=guard:distance(q,a,c)<g,masks)
 # Reuse existing plated holes for layer changes. These are real copper
 # anchors, not proposed new drills subject to the new-via exclusion grid.
 for k in existing_holes:
  for mask in blocked:mask[k]=0
 s=index(start)+sl*n;goal=index(end)+el*n
 assert not blocked[sl][s%n],(net,'start blocked',point(s%n))
 assert not blocked[el][goal%n],(net,'end blocked',point(goal%n))
 parent={s:None};cost={s:0.};queue=[]
 def heuristic(k):return math.dist(point(k%n),point(goal%n))/STEP+(8 if k//n!=el else 0)
 heapq.heappush(queue,(heuristic(s),0.,s));found=False
 moves=((-1,0,1),(1,0,1),(0,-1,1),(0,1,1),(-1,-1,math.sqrt(2)),(-1,1,math.sqrt(2)),(1,-1,math.sqrt(2)),(1,1,math.sqrt(2)))
 while queue:
  _,g,k=heapq.heappop(queue)
  if g!=cost[k]:continue
  if k==goal:found=True;break
  layer=k//n;cell=k%n;x=cell%nx;y=cell//nx
  neighbors=[]
  for dx,dy,weight in moves:
   xx=x+dx;yy=y+dy
   if not (0<=xx<nx and 0<=yy<ny):continue
   c=yy*nx+xx
   if blocked[layer][c]:continue
   if dx and dy and (blocked[layer][y*nx+xx] or blocked[layer][yy*nx+x]):continue
   neighbors.append((layer*n+c,weight))
  if cell in existing_holes or (not vblocked[cell] and (.75<=point(cell)[0]<=126.25 and .75<=point(cell)[1]<=111.25)):
   for other in range(len(layers)):
    if other!=layer and not blocked[other][cell]:neighbors.append((other*n+cell,25.))
  for j,weight in neighbors:
   ng=g+weight
   if ng<cost.get(j,float('inf')):
    cost[j]=ng;parent[j]=k;heapq.heappush(queue,(ng+heuristic(j),ng,j))
 if not found:
  parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="700" viewBox="16 16 14 10"><rect x="16" y="16" width="14" height="10" fill="black"/>']
  for cell in range(n):
   x,y=point(cell)
   if not (16<x<30 and 16<y<26):continue
   color='gray' if blocked[0][cell] else 'white'
   if cell in cost:color='yellow'
   if not vblocked[cell] and not blocked[0][cell] and not blocked[1][cell]:color='cyan'
   parts.append(f'<rect x="{x-.045}" y="{y-.045}" width=".09" height=".09" fill="{color}"/>')
  parts.append(f'<circle cx="{start[0]}" cy="{start[1]}" r=".15" fill="red"/></svg>')
  Path('/tmp/discrete-routing/escape-mask.svg').write_text(''.join(parts))
  print('Reached layers:',{l:sum(k//n==l for k in cost) for l in (0,1)},flush=True)
  raise RuntimeError('No route for '+net+'; explored '+str(len(cost))+' states')
 path=[];k=goal
 while k is not None:path.append((k//n,existing_holes.get(k%n,point(k%n))));k=parent[k]
 path.reverse();path=[(sl,start),*path,(el,end)]
 # Collapse collinear grid runs, preserving layer transitions.
 simple=[]
 for item in path:
  if simple and item==simple[-1]:continue
  while len(simple)>1 and simple[-2][0]==simple[-1][0]==item[0]:
   a=simple[-2][1];c=simple[-1][1];d=item[1]
   if abs((c[0]-a[0])*(d[1]-c[1])-(c[1]-a[1])*(d[0]-c[0]))>1e-8:break
   simple.pop()
  simple.append(item)
 info=b.FindNet(net);length=0;vcount=0
 for (l,a),(m,c) in zip(simple,simple[1:]):
  if l!=m:
   if index(a) in existing_holes:continue
   via=p.PCB_VIA(b);via.SetPosition(p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1])));via.SetWidth(p.FromMM(.45));via.SetDrill(p.FromMM(.2));via.SetViaType(p.VIATYPE_THROUGH);via.SetLayerPair(p.F_Cu,p.B_Cu);via.SetNet(info);b.Add(via);vcount+=1
  elif math.dist(a,c)>1e-8:
   t=p.PCB_TRACK(b);t.SetStart(p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1])));t.SetEnd(p.VECTOR2I(p.FromMM(c[0]),p.FromMM(c[1])));t.SetWidth(p.FromMM(WIDTH));t.SetLayer(layers[l]);t.SetNet(info);b.Add(t);length+=math.dist(a,c)
 print(net,'bridged:',round(length,2),'mm;',vcount,'vias',flush=True)
 return {'net':net,'length_mm':length,'vias':vcount,'points':simple}

def main():
 project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
 assert any(f.GetReference()=='U1' and 'RP2040' in f.GetValue() for f in b.GetFootprints()), 'Historical RP2040 bridge routine; use bridge_open_connections.py for RP2354A'
 cap=next(fp for fp in b.GetFootprints() if fp.GetReference()=='C104')
 if abs(cap.GetOrientationDegrees()-90)<.1:
  cap.SetOrientationDegrees(270)
 for item in list(b.GetTracks()):
  if item.GetNetname() in ('FC4A_2','FC4B_2'):b.Delete(item)
 for t in b.GetTracks():
  if not isinstance(t,p.PCB_VIA) and t.GetWidth()<p.FromMM(.1):t.SetWidth(p.FromMM(.1))
 report=[]
 t=p.PCB_TRACK(b);t.SetStart(p.VECTOR2I(p.FromMM(13.6889),p.FromMM(.6031)));t.SetEnd(p.VECTOR2I(p.FromMM(13.6889),p.FromMM(.9533)));t.SetWidth(p.FromMM(.1));t.SetLayer(p.F_Cu);t.SetNet(b.FindNet('VBUS'));b.Add(t)
 print('VBUS bridged directly',flush=True)
 for args in [('FC4A_2',(97.2,90.425),(99.4,90.6825),0,0,4),('FC4B_2',(97.2,91.975),(99.4,91.3175),0,0,4),('TUNE_2',(33.1262,5.8983),(26.7035,12.321),0,1,6),('TUNE_3',(22.5625,20.6),(111.1375,21.3),0,0,25)]:
  report.append(route(b,*args))
  b.BuildConnectivity()
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 (ROOT/'routing'/'final_bridges.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
