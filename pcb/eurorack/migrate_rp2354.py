#!/usr/bin/env python3
"""One-time migration retaining analog placement/routes from preserved RP2040 PCB.
Requires generated RP2354 schematic/PCB and an explicit --previous board path.
"""
import argparse,json
from pathlib import Path
import wx
import pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent

def main(previous):
    project=ROOT/'discrete.kicad_pro'
    oldsettings=previous.with_suffix('.kicad_pro').read_text()
    new=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
    b=p.LoadBoard(str(previous))
    oldfp={f.GetReference():f for f in b.GetFootprints()}
    oldpositions={r:(f.GetPosition(),f.GetOrientationDegrees()) for r,f in oldfp.items()}
    groups=json.loads((ROOT/'groups.json').read_text());controller=set(groups['controller'])
    for t in list(b.GetTracks()):
        a,c=t.GetStart(),t.GetEnd()
        if t.GetNetname().startswith('QSPI_') or any(p.ToMM(pt.x)<65 and p.ToMM(pt.y)<43 for pt in (a,c)):
            b.Delete(t)
    for r in controller|{'U3'}:
        if r in oldfp:b.Delete(oldfp[r])
    placements=json.loads((ROOT/'controller_placement.json').read_text())
    for f in new.GetFootprints():
        r=f.GetReference()
        if r not in controller:continue
        clone=f.Duplicate();clone.SetParent(b)
        if r in oldpositions:clone.SetPosition(oldpositions[r][0]);clone.SetOrientationDegrees(oldpositions[r][1])
        if r in placements:
            x,y,angle=placements[r];clone.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)));clone.SetOrientationDegrees(angle)
        for pad in clone.Pads():
            name=pad.GetNetname()
            if name:
                net=b.FindNet(name)
                if net is None:net=p.NETINFO_ITEM(b,name);b.Add(net)
                pad.SetNet(net)
            else:pad.SetNetCode(0)
        clone.Reference().SetVisible(False);clone.Value().SetVisible(False)
        b.Add(clone)
    # USB termination paths depend on the new package's USB pin coordinates.
    from route_usb import apply
    (ROOT/'routing/usb_route.json').write_text(json.dumps(apply(b),indent=2)+'\n')
    import subprocess
    netlist=ROOT/'routing/discrete.net'
    subprocess.run(['/Applications/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist',str(ROOT/'discrete.kicad_sch'),'-o',str(netlist)],check=True,capture_output=True)
    from import_session import synchronize_nc
    synchronize_nc(b,netlist)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b)
    project.write_text(oldsettings)
    print('Migrated controller; retained',len(list(b.GetTracks())),'analog/outside-controller routing items')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--previous',type=Path,required=True)
    main(parser.parse_args().previous)
