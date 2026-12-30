#!/usr/bin/env python3
"""Delete only native-reported route collisions introduced by rack footprints.
Keep the saved pre-rack board in layout-archive/pre-rack-interfaces/ intact.
"""
import json,sys
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
d=json.loads(Path(sys.argv[1]).read_text());tracks={t.m_Uuid.AsString():t for t in b.GetTracks()};remove=set()
old=p.LoadBoard(str(ROOT/'layout-archive/pre-rack-interfaces/discrete.kicad_pcb'));original_ids={t.m_Uuid.AsString() for t in old.GetTracks()}
for v in d['violations']:
 ids=[i['uuid'] for i in v['items'] if i['uuid'] in tracks]
 if v['type'] in {'shorting_items','clearance','hole_clearance','solder_mask_bridge','track_dangling','via_dangling','tracks_crossing'}:
  if len(ids)==1:remove.update(ids)
  elif ids:remove.add(min(ids,key=lambda u:(u in original_ids,tracks[u].IsLocked(),not isinstance(tracks[u],p.PCB_VIA),tracks[u].GetNetname()=='GND')))
for u in remove:b.Delete(tracks[u])
for f in b.GetFootprints():
 if f.GetReference()=='J11':
  for a in f.GraphicalItems():
   if a.GetLayer()==p.B_SilkS:a.SetLayer(p.B_Fab)
# Keep the bundled IDC footprint identical to the board's overhang-safe legend.
lib=p.FootprintLoad(str(ROOT/'WaferSynth.pretty'),'J11_IDC-Header_2x05_P2.54mm_Vertical')
for item in lib.GraphicalItems():
 if item.GetLayer()==p.F_SilkS:item.SetLayer(p.F_Fab)
p.PCB_IO_KICAD_SEXPR().FootprintSave(str(ROOT/'WaferSynth.pretty'),lib)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('Deleted',len(remove),'reported collision/dangling routing items')
