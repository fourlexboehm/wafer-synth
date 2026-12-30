#!/usr/bin/env python3
"""Reproducible circuit-based placement; run with KiCad's bundled Python.
Moves footprints only. Does not route or change electrical connectivity.
"""
import json, math
from pathlib import Path
import pcbnew as p
import wx
app = wx.App(False)
wx.Log.EnableLogging(False)
ROOT = Path(__file__).resolve().parent
POWER = {'GND', '+3V3', '+5V_A', '+12V_A', '-12V_A', 'VBUS', '+1V1'}
GLOBAL = POWER | {'VREF_2V5', 'PWM_1V25', 'DAC_BUS', 'MUX_A0', 'MUX_A1', 'MUX_A2', 'SPI_SCLK', 'SPI_MOSI'}
W, H = 190, 190

def mm(x, y): return p.VECTOR2I(p.FromMM(x), p.FromMM(y))
def xy(pos): return p.ToMM(pos.x), p.ToMM(pos.y)
def rect(fp):
    b = fp.GetBoundingBox(False, False)
    return tuple(p.ToMM(v) for v in (b.GetX(), b.GetY(), b.GetRight(), b.GetBottom()))
def overlap(a, b, gap=.45):
    return a[0] < b[2]+gap and a[2]+gap > b[0] and a[1] < b[3]+gap and a[3]+gap > b[1]
def main():
    board = p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
    assert not list(board.GetTracks()), 'Refuse to move a routed board'
    groups = json.loads((ROOT/'groups.json').read_text())
    carrier=p.LoadBoard(str(ROOT.parent/'kicad/rp2040/rp2040.kicad_pcb'))
    controller_pos={f.GetReference():xy(f.GetPosition()) for f in carrier.GetFootprints()}
    fp = {f.GetReference(): f for f in board.GetFootprints()}
    nets = {r: {a.GetNetname() for a in f.Pads() if a.GetNetname()} for r,f in fp.items()}
    regions = {'controller': (4,4,60,40), 'control_logic': (66,4,60,36),
               'dac_reference': (130,4,56,36), 'analog_power': (4,162,54,23),
               'vca_and_output': (64,162,122,23)}
    for bank in range(3): regions['hold_bank_'+str(bank)] = (4+bank*62,44,58,27)
    for v in range(1,7): regions['voice_'+str(v)] = (4+((v-1)%3)*62,76+((v-1)//3)*42,58,38)
    occupied=[]
    # Keep mounting hardware clear of connector approaches.
    holes=[f for r,f in fp.items() if r.startswith('H')]
    for f,pos in zip(sorted(holes,key=lambda f:f.GetReference()), [(4,158),(186,158),(4,186),(186,186)]):
        f.SetPosition(mm(*pos)); occupied.append(rect(f))
    report={}
    for group, refs in groups.items():
        x,y,w,h=regions[group]
        fixed=[r for r in refs if r.startswith(('U','J','SW','Y'))]
        ics=[r for r in fixed if r.startswith('U')]
        anchors={}
        if group.startswith('voice_'):
            anchors.update({r:(x+8+i*14,y+15) for i,r in enumerate(ics)})
        elif group.startswith('hold_bank_'):
            anchors.update({ics[0]:(x+29,y+6),ics[1]:(x+13,y+19),ics[2]:(x+45,y+19)})
        elif group=='controller':
            anchors={'U1':(x+22,y+18),'U3':(x+40,y+13),'U4':(x+48,y+28),
                     'Y1':(x+22,y+31),'J3':(x+8,y+2),'J4':(x+47,y+3),
                     'SW1':(x+6,y+28),'SW2':(x+6,y+36)}
        elif group=='control_logic':
            anchors.update({r:(x+10+i*19,y+16) for i,r in enumerate(ics)})
        elif group=='dac_reference':
            anchors.update({r:(x+12+i*27,y+15) for i,r in enumerate(ics)})
        elif group=='vca_and_output':
            anchors.update({r:(x+12+i*26,y+11) for i,r in enumerate(ics)})
        for r in fixed:
            if r not in anchors:
                anchors[r]=(x+6,y+3) if group=='analog_power' else (x+w-3,y+8)
            f=fp[r];f.SetPosition(mm(*anchors[r]))
            if r.startswith('J') and group in ('analog_power','vca_and_output'): f.SetOrientationDegrees(0)
            if any(overlap(rect(f),b) for b in occupied): raise RuntimeError('Fixed overlap '+r)
            occupied.append(rect(f))
        # Capacitors emitted immediately after an IC belong to that IC's supply pins.
        decouplers={};last_ic=None
        for r in refs:
            if r.startswith('U'): last_ic=r
            elif r.startswith('C') and nets[r] and nets[r] <= POWER and last_ic:
                owners=[ic for ic in ics if (nets[r]-{'GND'}) & nets[ic]]
                if group=='controller' and owners:
                    decouplers[r]=min(owners,key=lambda ic:math.dist(controller_pos.get(r,xy(fp[r].GetPosition())),controller_pos.get(ic,xy(fp[ic].GetPosition()))))
                elif last_ic in owners: decouplers[r]=last_ic
        pending=[r for r in refs if r not in fixed]
        def targets(r):
            if r in decouplers:
                owner=decouplers[r]
                rail=nets[r]-{'GND'}
                pads=[xy(a.GetPosition()) for a in fp[owner].Pads() if a.GetNetname() in rail]
                return [(pos,5) for pos in pads] or [(xy(fp[owner].GetPosition()),5)]
            result=[]
            for other in refs:
                if other==r or other not in placed: continue
                shared=(nets[r]&nets[other])-GLOBAL
                if shared:
                    result.extend((xy(a.GetPosition()),2 if other.startswith('U') else 1)
                                  for a in fp[other].Pads() if a.GetNetname() in shared)
            return result or [((x+w/2,y+h/2),.1)]
        placed=set(fixed)
        # Place bypass and sensitive capacitors before other passives.
        pending.sort(key=lambda r:(0 if r in decouplers else 1 if r.startswith('C') else 2,
                                  -len(nets[r]-GLOBAL),refs.index(r)))
        for r in pending:
            f=fp[r]; points=targets(r);best=None
            local_occupied=[b for b in occupied if overlap(b,(x,y,x+w,y+h),1)]
            for angle in ((270,) if r=='C104' else (0,90)):
                f.SetOrientationDegrees(angle);f.SetPosition(mm(0,0));bounds=rect(f)
                for ix in range(math.ceil(w/0.8)):
                    px=x+ix*.8
                    if px+bounds[0]<x or px+bounds[2]>x+w: continue
                    for iy in range(math.ceil(h/.8)):
                        py=y+iy*.8
                        box=(px+bounds[0],py+bounds[1],px+bounds[2],py+bounds[3])
                        if box[1]<y or box[3]>y+h or any(overlap(box,b) for b in local_occupied):continue
                        score=sum(weight*math.hypot(px-pos[0],py-pos[1]) for pos,weight in points)
                        if best is None or score<best[0]:best=(score,px,py,angle)
            if best is None: raise RuntimeError('No room for '+r+' in '+group)
            _,px,py,angle=best;f.SetOrientationDegrees(angle);f.SetPosition(mm(px,py));occupied.append(rect(f));placed.add(r)
        distances=[]
        for r,owner in decouplers.items():
            rail=nets[r]-{'GND'}
            distances.append((r,owner,min((math.dist(xy(a.GetPosition()),xy(b.GetPosition()))
                              for a in fp[r].Pads() for b in fp[owner].Pads()
                              if a.GetNetname()==b.GetNetname() and a.GetNetname() in rail),default=0)))
        report[group]={'region_mm':regions[group], 'bypass_pad_distances_mm':distances}
    for drawing in list(board.GetDrawings()):
        if drawing.GetLayer()==p.Edge_Cuts: board.Remove(drawing)
        elif isinstance(drawing,p.PCB_TEXT): drawing.SetPosition(mm(95,189)); drawing.SetText('DISCRETE SYNTH / PLACEMENT DRAFT - UNROUTED')
    for a,b in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
        shape=p.PCB_SHAPE();shape.SetShape(p.SHAPE_T_SEGMENT);shape.SetStart(mm(*a));shape.SetEnd(mm(*b));shape.SetLayer(p.Edge_Cuts);shape.SetWidth(p.FromMM(.05));board.Add(shape)
    layout_path=ROOT/'controller_placement.json'
    if layout_path.exists():
        for ref,(x,y,angle) in json.loads(layout_path.read_text()).items():
            fp[ref].SetPosition(mm(x,y));fp[ref].SetOrientationDegrees(angle)
            fp[ref].Reference().SetVisible(False);fp[ref].Value().SetVisible(False)
    board.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),board)
    (ROOT/'placement_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Placed',sum(map(len,groups.values())),'components on',W,'x',H,'mm board')
if __name__=='__main__':main()
