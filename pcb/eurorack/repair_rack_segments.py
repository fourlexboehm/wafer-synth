"""Repair only the displaced controller distribution segments on In2."""
from finish_bridges import p,ROOT,route,xy
import finish_bridges as grid
import json
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
remove={'4f3b0693-2d51-459f-a611-6b4f7829e1b0','01700391-3e74-4fda-b45a-862fed9d9f72','0c5187fc-9180-4c10-b52c-b0fd36f2b287','1cffbdd6-04f1-4dac-87ec-f32d63dc4b0d'}
d=json.loads((ROOT/'routing/rack-refined-drc.json').read_text());tracks={t.m_Uuid.AsString():t for t in b.GetTracks()}
for v in d['violations']:
 if v['type'] in {'shorting_items','hole_clearance','solder_mask_bridge','tracks_crossing'}:
  for i in v['items']:
   u=i['uuid']
   if u in tracks and tracks[u].GetNetname() in {'LINE_R','PITCH_CV_3'}:remove.add(u)
for u in remove:
 if u in tracks:b.Delete(tracks[u])
f=next(f for f in b.GetFootprints() if f.GetReference()=='D2');pads={xy(a.GetPosition()):(a.GetNetname(),a.GetPosition()) for a in f.Pads()}
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):continue
 for get,setter in [(t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)]:
  q=get();key=xy(q)
  if key in pads and t.GetNetname()==pads[key][0]:setter(p.VECTOR2I(q.x,q.y+p.FromMM(1)))
f.SetPosition(p.VECTOR2I(f.GetPosition().x,f.GetPosition().y+p.FromMM(1)))
def save():
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
save();grid.STEP=.05;grid.WIDTH=.1;grid.CLEAR=.1
for net,a,c in [('SPI_SCLK',(56.9,21.8172),(60.75,25.5)),('TUNE_6',(41.6541,14.9569),(53.5863,3.0247)),('TUNE_6',(53.5863,3.0247),(98.3127,3.0247))]:
 print('Local distribution repair',net,a,c,flush=True)
 try:route(b,net,a,c,2,2,margin=10)
 except (AssertionError,RuntimeError) as e:print('Local repair unresolved',e,flush=True);continue
 save()
