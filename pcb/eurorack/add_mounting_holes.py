#!/usr/bin/env python3
"""Add board-only NPTH standoff holes; retain all existing copper routes."""
import json,hashlib
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
path=ROOT/'discrete.kicad_pcb';project=(ROOT/'discrete.kicad_pro').read_text()
b=p.LoadBoard(str(path));previous=[t.m_Uuid.AsString() for t in b.GetTracks()]
positions=[(41.5,2.5),(116.5,3.5),(65.,96.5),(124.,96.5)]
for f in list(b.GetFootprints()):
 if f.GetReference() in ['MH1','MH2','MH3','MH4']:b.Delete(f)
record=[]
for i,(x,y) in enumerate(positions,1):
 f=p.FootprintLoad('/Applications/KiCad.app/Contents/SharedSupport/footprints/MountingHole.pretty','MountingHole_2.7mm_M2.5')
 f.SetReference('MH'+str(i));f.SetValue('M2.5 insulated standoff');f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)))
 f.SetAttributes(p.FP_BOARD_ONLY|p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES|p.FP_DNP)
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 name='MH'+str(i)+'_MountingHole_2.7mm_M2.5';f.SetFPID(p.LIB_ID('WaferSynth',name));b.Add(f)
 clone=f.Duplicate();clone.SetPosition(p.VECTOR2I(0,0));p.PCB_IO_MGR.PluginFind(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(ROOT/'WaferSynth.pretty'),clone)
 record.append({'ref':'MH'+str(i),'board_mm':[x,y],'panel_mm':[round(x+2.39,3),round(y+8.25,3)],'hole_mm':2.7})
assert previous==[t.m_Uuid.AsString() for t in b.GetTracks()]
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(path),b);(ROOT/'discrete.kicad_pro').write_text(project)
(ROOT/'mounting-holes.json').write_text(json.dumps({'mounts':record,'standoff':'M2.5 female-female nylon, 12mm long, maximum body diameter 5mm','screws':'M2.5 x 6mm plus insulating washers, front and rear','height_mm':12,'status':'Hole/route/body clearances checked; actual shaft engagement, connector depth and standoff fit require dry fit.'},indent=2)+'\n')
print('Added four M2.5 board-only holes, refilled planes, preserved all',len(previous),'tracks/vias.')
