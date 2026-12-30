#!/usr/bin/env python3
"""Bundle the placement study's intentional fabrication-layer graphics."""
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
count=0
for f in b.GetFootprints():
 if str(f.GetFPID().GetLibNickname())!='WaferSynth':continue
 c=f.Duplicate()
 if c.IsOnLayer(p.B_Cu):c.Flip(c.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
 c.SetOrientationDegrees(0);c.SetPosition(p.VECTOR2I(0,0))
 p.PCB_IO_KICAD_SEXPR().FootprintSave(str(ROOT/'WaferSynth.pretty'),c);count+=1
print('Bundled',count,'placement footprints')
