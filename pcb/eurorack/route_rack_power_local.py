#!/usr/bin/env python3
"""Route the local buck switch/bootstrap/feedback paths before global repair."""
from pathlib import Path
import json,wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text();fps={f.GetReference():f for f in b.GetFootprints()}
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def route(net,points,width):
 for a,c in zip(points,points[1:]):
  t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(width));t.SetLayer(p.B_Cu);t.SetNet(b.FindNet(net));t.SetLocked(True);b.Add(t)
fps['C229'].SetPosition(mm(42.1375,104.95));fps['C229'].SetOrientationDegrees(270)
route('BUCK_BOOT',[(42.1375,101.95),(42.1375,104.175)],.2)
route('BUCK_SW',[(39.8625,101),(38.75,101),(38.75,103.6),(40.125,104.975),(42.1375,104.975),(45.5,104.975),(45.525,105)],.4)
route('BUCK_SW',[(42.1375,104.975),(42.1375,105.725)],.4)
route('+12V_A',[(39.8625,100.05),(38.75,100.05),(37.325,101.475),(36.5,101.475)],.4)
route('BUCK_FB',[(42.1375,100.05),(42.1375,98.5),(41.825,98.1875),(41.825,97),(44.175,97)],.15)
route('BUCK_FB',[(41.825,97),(41.825,94.8),(41.775,94.75)],.15)
route('+5V_D',[(50.975,105),(54.475,105),(55,104.475),(59,104.475)],.5)
route('+5V_D',[(59,104.475),(61.4625,104.475),(62.9375,103)],.5)
route('+5V_A',[(65.0625,103),(66.525,104.475),(68,104.475)],.4)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
