"""Fine-grid escape for the two newly assigned MCU pins to In2 digital routing."""
from finish_bridges import p,ROOT,route,xy,box,distance
import finish_bridges as grid
import json
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text();u=next(f for f in b.GetFootprints() if f.GetReference()=='U1')
grid.STEP=.025;grid.WIDTH=.1;grid.CLEAR=.1
for net,pin,target in [('MIDI_RX','35',(60.5,24.8)),('USB_VBUS_SENSE','36',(60.5,25.2))]:
 a=next(a for a in u.Pads() if a.GetNumber()==pin);v=a.GetPosition();start=(p.ToMM(v.x),p.ToMM(v.y))
 def free(q):
  for f in b.GetFootprints():
   for a in f.Pads():
    if a.IsOnLayer(p.In2_Cu) and a.GetNetname()!=net:
     r=box(a)
     if r[0]-.16<=q[0]<=r[2]+.16 and r[1]-.16<=q[1]<=r[3]+.16:return False
  for t in b.GetTracks():
   if t.GetNetname()==net:continue
   if isinstance(t,p.PCB_VIA):
    if distance(q,xy(t.GetPosition()),xy(t.GetPosition()))<.4:return False
   elif t.GetLayer()==p.In2_Cu:
    if distance(q,xy(t.GetStart()),xy(t.GetEnd()))<p.ToMM(t.GetWidth())/2+.16:return False
  return True
 candidates=sorted([(x*.25,y*.25) for x in range(237,251) for y in range(92,113)],key=lambda q:(q[0]-start[0])**2+(q[1]-start[1])**2)
 for target in candidates:
  if not free(target):continue
  try:route(b,net,start,target,1,2,margin=3);break
  except (RuntimeError,AssertionError) as e:print('Escape retry',net,target,e,flush=True)
 else:print('Escape unresolved',net,flush=True);continue
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
