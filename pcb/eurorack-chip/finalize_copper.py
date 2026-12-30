#!/usr/bin/env python3
"""Restore exact USB primitives and finish conservative native drill clearance."""
from pathlib import Path
import pcbnew as p,wx
APP=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'wafersynth.kicad_pcb'));old=p.LoadBoard(str(ROOT.parent/'eurorack/discrete.kicad_pcb'))
for t in list(b.GetTracks()):
 if t.GetNetname() in {'D+','D-','USB_DP','USB_DM'}:b.Delete(t)
for t in old.GetTracks():
 if t.GetNetname() in {'D+','D-','USB_DP','USB_DM'}:
  clone=t.Duplicate();clone.SetParent(b);clone.SetNet(b.FindNet(t.GetNetname()));b.Add(clone)
v=next(t for t in b.GetTracks() if isinstance(t,p.PCB_VIA) and t.GetNetname()=='SYNTH_SCLK_5V' and abs(p.ToMM(t.GetPosition().x)-65.385)<.03 and abs(p.ToMM(t.GetPosition().y)-59.275)<.06)
origin=v.GetPosition();new=p.VECTOR2I(p.FromMM(65.385),p.FromMM(59.275))
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA) or t.GetNetname()!=v.GetNetname():continue
 if t.GetStart()==origin:t.SetStart(new)
 if t.GetEnd()==origin:t.SetEnd(new)
v.SetPosition(new)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'wafersynth.kicad_pcb'),b)
