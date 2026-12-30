#!/usr/bin/env python3
"""Export/import this carrier's routing; preserves source design and USB geometry."""
import argparse,json,re,sys
from pathlib import Path
import pcbnew as p
import wx
APP=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'routing';WORK.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT.parent/'eurorack'))
from import_session import import_routes,synchronize_nc
BOARD=ROOT/'wafersynth.kicad_pcb'
def planes(b):
    for z in list(b.Zones()):b.Delete(z)
    for layer in (p.In1_Cu,p.In2_Cu):
        z=p.ZONE(b);z.SetLayer(layer);z.SetNet(b.FindNet('GND'));z.SetLocalClearance(p.FromMM(.2));z.SetMinThickness(p.FromMM(.2));z.SetPadConnection(p.ZONE_CONNECTION_FULL);z.SetIslandRemovalMode(0);z.SetMinIslandArea(10**12)
        poly=z.Outline();poly.NewOutline()
        for x,y in [(.5,.5),(126.5,.5),(126.5,111.5),(.5,111.5)]:poly.Append(int(p.FromMM(x)),int(p.FromMM(y)))
        b.Add(z)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones())
args=argparse.ArgumentParser();args.add_argument('action',choices=['prepare','finish']);a=args.parse_args()
b=p.LoadBoard(str(BOARD))
if a.action=='prepare':
    for drawing in b.GetDrawings():
        if isinstance(drawing,p.PCB_TEXT):drawing.SetLayer(p.B_Fab)
    # Save exact initial geometry including fixed USB tracks; SES imports afresh.
    p.SaveBoard(str(WORK/'before-routing.kicad_pcb'),b)
    synchronize_nc(b,WORK/'wafersynth.net')
    planes(b);p.SaveBoard(str(BOARD),b)
    assert p.ExportSpecctraDSN(b,str(WORK/'wafersynth.dsn'))
    f=WORK/'wafersynth.dsn';s=f.read_text();s=re.sub(r'^\s*\(plane GND .*\)\s*$','',s,flags=re.M);s=s.replace('(type power)','(type signal)').replace('(circuit\n','(circuit\n        (use_layer F.Cu B.Cu)\n');f.write_text(s)
else:
    for t in list(b.GetTracks()):b.Delete(t)
    for z in list(b.Zones()):b.Delete(z)
    import_routes(b,WORK/'wafersynth.ses')
    synchronize_nc(b,WORK/'wafersynth.net');planes(b);p.SaveBoard(str(BOARD),b)
print(a.action,'complete')
