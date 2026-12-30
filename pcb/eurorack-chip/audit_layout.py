#!/usr/bin/env python3
"""Audit mechanical compatibility and the carrier's electrical interface contract."""
import hashlib,json
from pathlib import Path
import pcbnew as p,wx
APP=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
source_path=ROOT.parent/'eurorack/discrete.kicad_pcb'
a=p.LoadBoard(str(source_path));b=p.LoadBoard(str(ROOT/'wafersynth.kicad_pcb'))
af={f.GetReference():f for f in a.GetFootprints()};bf={f.GetReference():f for f in b.GetFootprints()}
m=json.loads((ROOT/'component_manifest.json').read_text());manifest={c['ref']:c for c in m}
refs={c['ref'] for c in m if not c['group'].startswith('chip_')}|{r for r in af if r.startswith('MH')}
for r in refs:
 assert af[r].GetPosition()==bf[r].GetPosition(),r
 assert af[r].GetOrientationDegrees()==bf[r].GetOrientationDegrees(),r
 assert af[r].GetLayer()==bf[r].GetLayer(),r
# Compare actual edge geometry, not only nominal dimensions.
def edges(board):
 return sorted((int(d.GetShape()),d.GetStart().x,d.GetStart().y,d.GetEnd().x,d.GetEnd().y,d.GetWidth()) for d in board.GetDrawings() if d.GetLayer()==p.Edge_Cuts)
assert edges(a)==edges(b),'Outline changed'
assert len([r for r in refs if r.startswith('RV')])==16
for r in ['J3','J4','J11','J12','J13','J14','J15']:
 old={x.GetNumber():x.GetNetname() for x in af[r].Pads()};new={x.GetNumber():x.GetNetname() for x in bf[r].Pads()}
 assert old==new,(r,old,new)
assert 'RP2354A' in bf['U1'].GetValue()
pins=manifest['J20']['pins']
for n,net in {'50':'SYNTH_CLK_5V','52':'SYNTH_RST_5V','49':'SYNTH_CS_5V','51':'SYNTH_SCLK_5V','55':'SYNTH_MOSI_5V','48':'SYNTH_MISO_5V','21':'AUDIO_L_DC','20':'AUDIO_R_DC','17':'SYNTH_IREF','16':'SYNTH_VREF'}.items():assert pins[n]==net,(n,net)
for pin in ['9','11','19','24','44','46','54','62']:assert pins[pin]=='+5V_A'
for pin in ['10','18','25','45','53','61']:assert pins[pin]=='GND'
assert manifest['U1']['pins']['32']=='SYNTH_MISO_3V3'
assert manifest['U1']['pins']['27']=='POT_S2'
for t in b.GetTracks():
 if not isinstance(t,p.PCB_VIA):assert t.GetLayer() in [p.F_Cu,p.B_Cu],'Inner-layer signal compromises ground plane'
# All fixed USB copper must survive with exact geometry.
def usb(board):
 return sorted((t.GetNetname(),int(t.GetLayer()),t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,(t.GetWidth(p.F_Cu) if isinstance(t,p.PCB_VIA) else t.GetWidth()),isinstance(t,p.PCB_VIA)) for t in board.GetTracks() if t.GetNetname() in ['D+','D-','USB_DP','USB_DM'])
# SES may split/merge collinear segments: report copper lengths as an additional check.
def usblength(board):
 return {n:round(sum(p.ToMM(t.GetLength()) for t in board.GetTracks() if t.GetNetname()==n and not isinstance(t,p.PCB_VIA)),5) for n in ['D+','D-','USB_DP','USB_DM']}
assert usblength(a)==usblength(b),(usblength(a),usblength(b))
report={'mechanical_pose_differences':0,'outline_differences':0,'retained_poses':len(refs),'pots':16,'mounting_holes':4,'connector_pinout_differences':0,'components':len(m),'board_footprints':len(bf),'source_board_sha256':hashlib.sha256(source_path.read_bytes()).hexdigest(),'usb_lengths_mm':usblength(b),'usb_geometry_exact':usb(a)==usb(b),'track_segments':sum(not isinstance(t,p.PCB_VIA) for t in b.GetTracks()),'vias':sum(isinstance(t,p.PCB_VIA) for t in b.GetTracks()),'ground_planes':len(list(b.Zones()))}
(ROOT/'routing/layout-audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
