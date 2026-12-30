#!/usr/bin/env python3
"""Migrate a preserved validated board to the generated hybrid buffer manifest."""
import argparse,csv,json
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
LIB=Path('/Applications/KiCad.app/Contents/SharedSupport/footprints')

def main(previous):
    project=(ROOT/'discrete.kicad_pro').read_text()
    b=p.LoadBoard(str(previous))
    parts=json.loads((ROOT/'component_manifest.json').read_text())
    manifest={c['ref']:c for c in parts}
    changed={'U16','U17','U19','U20','U22','U23'}|{'U'+str(i) for i in range(52,58)}|{'C'+str(i) for i in range(213,225)}
    old={f.GetReference():f for f in b.GetFootprints()}
    boxes=[]
    for ref in changed & old.keys():
        f=old[ref];x,y=p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)
        boxes.append((x-6,y-6,x+6,y+6));b.Delete(f)
    for t in list(b.GetTracks()):
        if any(a<=p.ToMM(pt.x)<=c and d<=p.ToMM(pt.y)<=e for a,d,c,e in boxes for pt in (t.GetStart(),t.GetEnd())):
            b.Delete(t)
    for ref in sorted(changed):
        c=manifest[ref];lib,foot=c['fp'].split(':');f=p.FootprintLoad(str(LIB/(lib+'.pretty')),foot)
        bank=int(c['group'][-1]);base=17+62*bank
        if ref.startswith('U'):
            kind=c['val'].split()[1]
            dx,y={'pitch':(0,63),'cutoff':(16,63),'res':(32,63),'amp':(32,73)}[kind]
            x=base+dx
        else:
            i=(int(ref[1:])-213)%4;x=base+26+(i%2)*12;y=68+(i//2)*9
        f.SetReference(ref);f.SetValue(c['val']);f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)))
        f.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]));f.Reference().SetVisible(False);f.Value().SetVisible(False)
        for pad in f.Pads():
            name=c['pins'].get(pad.GetNumber())
            if name:pad.SetNet(b.FindNet(name))
        b.Add(f)
    # Keep the same local footprint names used by the schematic.
    for ref in changed:
        f=next(f for f in b.GetFootprints() if f.GetReference()==ref)
        clone=f.Duplicate();clone.SetPosition(p.VECTOR2I(0,0))
        p.FootprintSave(str(ROOT/'WaferSynth.pretty'),clone)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b)
    (ROOT/'discrete.kicad_pro').write_text(project)
    with (ROOT/'sourcing/bom.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow(['Reference','Value','Footprint','Status'])
        for c in parts:w.writerow([c['ref'],c['val'],c['localfp'],'DRAFT'])
    plan=json.loads((ROOT/'sourcing/assembly_plan.json').read_text())
    for ref in ['U16','U19','U22']:plan['part_overrides'][ref]={'MPN':'OPA2192IDR','LCSC ID':'C110074'}
    for ref in ['U17','U20','U23']+['U'+str(i) for i in range(52,58)]:plan['part_overrides'][ref]={'MPN':'TL072CDT','LCSC ID':'C6961'}
    for i in range(213,225):plan['part_overrides']['C'+str(i)]={'MPN':'CC0603KRX7R9BB104','LCSC ID':'C14663'}
    (ROOT/'sourcing/assembly_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    print('Migrated hybrid buffers; retained',len(list(b.GetTracks())),'routing items')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--previous',type=Path,required=True)
    main(parser.parse_args().previous)
