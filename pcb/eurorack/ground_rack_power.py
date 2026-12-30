#!/usr/bin/env python3
"""Short local ground returns from the buck/input capacitors to filled planes."""
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
for points in [[(39.8625,101.95),(40,102.0875),(40,103)],[(35.5,104.225),(36.5,104.225)],[(36.5,98.525),(37.8,98.525)]]:
 for a,c in zip(points,points[1:]):
  t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(.4));t.SetLayer(p.B_Cu);t.SetNet(b.FindNet('GND'));t.SetLocked(True);b.Add(t)
 v=p.PCB_VIA(b);v.SetPosition(mm(*points[-1]));v.SetWidth(p.FromMM(.45));v.SetDrill(p.FromMM(.2));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNet(b.FindNet('GND'));v.SetLocked(True);b.Add(v)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
