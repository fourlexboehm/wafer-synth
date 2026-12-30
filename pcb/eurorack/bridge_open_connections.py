#!/usr/bin/env python3
"""Bridge remaining native DRC opens with collision-checked grid routes.
Re-run native DRC after each invocation; only the report's remaining opens are used.
"""
import argparse,json,math
from pathlib import Path
from finish_bridges import p,route,xy,ROOT
import finish_bridges as grid

def main(report_path):
    project=(ROOT/'discrete.kicad_pro').read_text()
    b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
    objects={a.m_Uuid.AsString():a for f in b.GetFootprints() for a in f.Pads()}
    objects.update({a.m_Uuid.AsString():a for a in b.GetTracks()})
    def endpoints(a):
        if isinstance(a,p.PCB_VIA):return [(xy(a.GetPosition()),i) for i in [0,1]]
        if isinstance(a,p.PCB_TRACK):
            layer={p.F_Cu:0,p.B_Cu:1,p.In2_Cu:2}[a.GetLayer()]
            return [(xy(a.GetStart()),layer),(xy(a.GetEnd()),layer)]
        return [(xy(a.GetPosition()),0 if a.IsOnLayer(p.F_Cu) else 1)]
    results=[]
    priority={net:i for i,net in enumerate(['XOUT','TUNE_1','TUNE_4','TUNE_6','SPI_SCLK','WAVE_OE_N'])}
    opens=json.loads(report_path.read_text())['unconnected_items']
    opens.sort(key=lambda v:priority.get(objects[v['items'][0]['uuid']].GetNetname(),200 if objects[v['items'][0]['uuid']].GetNetname()=='GND' else 100))
    for violation in opens:
        details=violation['items']
        if len(details)!=2:raise ValueError('Expected two endpoints')
        a,c=[objects[item['uuid']] for item in details]
        net=a.GetNetname();assert net==c.GetNetname()
        grid.WIDTH=.16 if net in ('D+','D-','USB_DP','USB_DM') else .1
        grid.CLEAR=.15 if net in ('D+','D-','USB_DP','USB_DM') or net in ('+12V_A','-12V_A','+5V_A') else .1
        pairs=[(math.dist(x,y),x,y,l,m) for x,l in endpoints(a) for y,m in endpoints(c)]
        grid.STEP=.025 if net=='GND' else .1
        for _,x,y,l,m in sorted(pairs):
            try:
                result=route(b,net,x,y,l,m,margin=5 if net=='GND' else 12)
                break
            except (AssertionError,RuntimeError) as error:
                print('Retry endpoint:',net,str(error),flush=True)
        else:
            print('Unresolved:',net,flush=True)
            continue
        results.append(result)
        b.BuildConnectivity()
        p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b)
        (ROOT/'discrete.kicad_pro').write_text(project)
    if not results:print('No opens bridged; inspect the unresolved endpoints');return
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b)
    (ROOT/'discrete.kicad_pro').write_text(project)
    (ROOT/'routing/rp2354_bridges.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('report',type=Path)
    main(parser.parse_args().report)
