#!/usr/bin/env python3
"""Check actual main-board alignment and mechanical-panel export provenance."""
import hashlib,json,math,zipfile
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
HERE=Path(__file__).resolve().parent
m=json.loads((HERE/'mechanical.json').read_text());board=p.LoadBoard(str(HERE/'six-voice-faceplate.kicad_pcb'));main=p.LoadBoard(str(HERE.parent/'discrete.kicad_pcb'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(HERE.parent/'discrete.kicad_pcb')==m['main_pcb_sha256']
assert not list(board.GetTracks()) and not list(board.Zones())
assert board.GetCopperLayerCount()==2 and abs(p.ToMM(board.GetDesignSettings().GetBoardThickness())-2)<1e-6
fp={f.GetReference():f for f in board.GetFootprints()};mainfp={f.GetReference():f for f in main.GetFootprints()}
assert len(fp)==32
for i,center in enumerate(m['pot_centers_panel_mm'],1):
 a=next(iter(fp['POT'+str(i)].Pads()));assert a.GetAttribute()==p.PAD_ATTRIB_NPTH
 assert abs(p.ToMM(a.GetDrillSize().x)-6.5)<1e-6
 f=mainfp['RV'+str(i)];actual=(p.ToMM(f.GetPosition().x)+7+m['main_pcb_offset_mm'][0],p.ToMM(f.GetPosition().y)-2.5+m['main_pcb_offset_mm'][1])
 assert math.dist(actual,center)<.001
for h in m['holes']:
 f=fp[h['ref']];assert math.dist([p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],h['center_mm'])<.001
 assert next(iter(f.Pads())).GetAttribute()==p.PAD_ATTRIB_NPTH
# Main and faceplate mounting bores match; 5mm maximum standoff body clears
# both faces' component bodies. Use nylon hardware and insulating washers.
mounting=json.loads((HERE.parent/'mounting-holes.json').read_text())
for mount in mounting['mounts']:
 ref=mount['ref'];x,y=mount['board_mm'];f=mainfp[ref]
 assert f.GetAttributes() & p.FP_BOARD_ONLY
 assert math.dist([p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],[x,y])<.001
 assert abs(p.ToMM(next(iter(f.Pads())).GetDrillSize().x)-2.7)<1e-6
 assert math.dist([p.ToMM(fp[ref].GetPosition().x),p.ToMM(fp[ref].GetPosition().y)],mount['panel_mm'])<.001
 for other in main.GetFootprints():
  if other.GetReference().startswith('MH'):continue
  q=other.GetBoundingBox(False,False);a=[p.ToMM(v) for v in [q.GetLeft(),q.GetTop(),q.GetRight(),q.GetBottom()]]
  assert math.hypot(max(a[0]-x,0,x-a[2]),max(a[1]-y,0,y-a[3]))>=2.5,(ref,other.GetReference())
 assert all(math.dist(mount['panel_mm'],c)>=13.2 for c in m['pot_centers_panel_mm'])
export=json.loads((HERE/'fabrication/export_manifest.json').read_text())
assert sha(HERE/'six-voice-faceplate.kicad_pcb')==export['faceplate_sha256']
assert all(sha(HERE/'fabrication'/n)==v for n,v in export['files'].items())
with zipfile.ZipFile(HERE/'fabrication/six-voice-faceplate-gerbers.zip') as z:assert z.testzip() is None
print('PASS: 16 main-PCB shaft alignments, all 32 NPTH holes, 2mm/two-layer inert panel, four aligned main-PCB standoff bores and body-clearance checks, export hashes and ZIP CRC.')
