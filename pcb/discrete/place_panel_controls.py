#!/usr/bin/env python3
"""Add the 4x4 control panel and clear component bodies before full routing."""
import csv,json,math,subprocess
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
LIB=Path('/Applications/KiCad.app/Contents/SharedSupport/footprints')
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def box(f):
    a=f.GetBoundingBox(False,False)
    return tuple(p.ToMM(v) for v in (a.GetLeft(),a.GetTop(),a.GetRight(),a.GetBottom()))
def overlap(a,b,gap=.5):
    return not (a[2]+gap<=b[0] or b[2]+gap<=a[0] or a[3]+gap<=b[1] or b[3]+gap<=a[1])

def main():
    project=(ROOT/'discrete.kicad_pro').read_text()
    b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
    parts=json.loads((ROOT/'component_manifest.json').read_text())
    components={c['ref']:c for c in parts}
    for name in {n for c in parts for n in c['pins'].values() if n}:
        if b.FindNet(name) is None:b.Add(p.NETINFO_ITEM(b,name))
    fps={f.GetReference():f for f in b.GetFootprints()}
    centers=[(x,y) for y in [45,85,125,165] for x in [30,70,110,150]]
    newrefs=['RV'+str(i+1) for i in range(16)]+['U58','R216','C225','C226']
    for ref in newrefs:
        c=components[ref]
        if ref in fps:b.Delete(fps[ref])
        lib,foot=c['fp'].split(':');f=p.FootprintLoad(str(LIB/(lib+'.pretty')),foot)
        f.SetReference(ref);f.SetValue(c['val']);f.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]))
        if ref.startswith('RV'):
            x,y=centers[int(ref[2:])-1];f.SetPosition(mm(x-7,y+2.5))
            # Bourns rear-mount drawing: 1.8x2.2 mounting openings,
            # rotated with this footprint; use milled oval slots.
            for pad in f.Pads():
                if pad.GetNumber()=='MP':
                    pad.SetDrillShape(p.PAD_DRILL_SHAPE_OBLONG)
                    pad.SetDrillSize(mm(2.2,1.8))
                    pad.SetShape(p.PAD_SHAPE_OVAL);pad.SetSize(mm(4.4,4.0))
        else:f.SetPosition(mm(*{'U58':(50,45),'R216':(45,33),'C225':(56,45),'C226':(48,33)}[ref]))
        f.Reference().SetVisible(False);f.Value().SetVisible(False);b.Add(f);fps[ref]=f
        clone=f.Duplicate();clone.SetPosition(mm(0,0));p.FootprintSave(str(ROOT/'WaferSynth.pretty'),clone)
    for ref in newrefs+['U1']:
        for pad in fps[ref].Pads():
            name=components[ref]['pins'].get(pad.GetNumber())
            if name:pad.SetNet(b.FindNet(name))
            else:pad.SetNetCode(0)
    # Pots have priority. Reserve the body, mounting tabs and assembly access.
    reserves=[(x-9,y-9,x+9,y+9) for x,y in centers]
    moves=[]
    for f in sorted((f for f in fps.values() if not f.GetReference().startswith('RV')),key=lambda f:-(box(f)[2]-box(f)[0])*(box(f)[3]-box(f)[1])):
        a=box(f)
        ref=f.GetReference();origin=f.GetPosition();ox,oy=p.ToMM(origin.x),p.ToMM(origin.y)
        other=[box(g) for g in fps.values() if g!=f and not g.GetReference().startswith('RV')]
        if not any(overlap(a,z) for z in reserves+other):continue
        # Nearest free point keeps analog groups close; no arbitrary repacking.
        candidates=sorted(((dx*dx+dy*dy,dx,dy) for dx in range(-25,26) for dy in range(-25,26)),key=lambda a:a[0])
        for _,dx,dy in candidates:
            z=(a[0]+dx,a[1]+dy,a[2]+dx,a[3]+dy)
            if z[0]<1 or z[1]<1 or z[2]>189 or z[3]>189:continue
            if any(overlap(z,v) for v in reserves+other):continue
            f.SetPosition(mm(ox+dx,oy+dy));moves.append({'reference':ref,'from_mm':[ox,oy],'to_mm':[ox+dx,oy+dy]});break
        else:raise RuntimeError('No local position available for '+ref)
    # All old routes are deliberately removed: changed placement needs routing.
    for t in list(b.GetTracks()):b.Delete(t)
    for z in list(b.Zones()):b.Delete(z)
    for drawing in list(b.GetDrawings()):
        if isinstance(drawing,p.PCB_TEXT) or (isinstance(drawing,p.PCB_SHAPE) and drawing.GetLayer()==b.GetLayerID('User.Drawings')):b.Delete(drawing)
    for i,(x,y) in enumerate(centers):
        text=p.PCB_TEXT(b);text.SetText('POT '+str(i+1));text.SetPosition(mm(x,y+12));text.SetTextSize(mm(1,1));text.SetTextThickness(p.FromMM(.15));text.SetLayer(b.GetLayerID('User.Drawings'));b.Add(text)
        guide=p.PCB_SHAPE();guide.SetShape(p.SHAPE_T_CIRCLE);guide.SetCenter(mm(x,y));guide.SetEnd(mm(x+10,y));guide.SetLayer(b.GetLayerID('User.Drawings'));guide.SetWidth(p.FromMM(.2));b.Add(guide)
    b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
    plan={'board_mm':[190,190],'shaft_centers_mm':centers,'knob_diameter_mm':20,'pitch_mm':40,'body_reserve_mm':18,'moves':moves,'scope':'Unrouted electrical placement; panel/enclosure height and pot mechanical variant require final review'}
    (ROOT/'next-revision/pot-placement.json').write_text(json.dumps(plan,indent=2)+'\n')
    with (ROOT/'sourcing/bom.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow(['Reference','Value','Footprint','Status'])
        for c in parts:w.writerow([c['ref'],c['val'],c['localfp'],'DRAFT'])
    assembly=json.loads((ROOT/'sourcing/assembly_plan.json').read_text())
    for ref,mpn,code in [('U58','CD74HC4067M96','C496123'),('R216','0603WAF1001T5E','C21190'),('C225','CC0603KRX7R9BB104','C14663'),('C226','CL10B102KB8NNNC','C1588')]:
        assembly['part_overrides'][ref]={'MPN':mpn,'LCSC ID':code}
    # Preserve complete exports; hand-assembly preference is recorded in notes.
    (ROOT/'sourcing/assembly_plan.json').write_text(json.dumps(assembly,indent=2)+'\n')
    print('Placed 16 pots and scanner; relocated',len(moves),'components; full routing pending')

if __name__=='__main__':main()
