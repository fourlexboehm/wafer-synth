#!/usr/bin/env python3
"""Bridge remaining native DRC opens with collision-checked grid routes.
Re-run native DRC after each invocation; only the report's remaining opens are used.
"""
import argparse,json,math
from pathlib import Path
from finish_bridges import p,route,xy,ROOT
import finish_bridges as grid

def main(report_path,step=.1,width=None,only=None,margin=30):
    project=(ROOT/'discrete.kicad_pro').read_text()
    b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
    b.BuildConnectivity()
    objects={a.m_Uuid.AsString():a for f in b.GetFootprints() for a in f.Pads()}
    objects.update({a.m_Uuid.AsString():a for a in b.GetTracks()})
    def endpoints(a):
        if isinstance(a,p.PCB_VIA):return [(xy(a.GetPosition()),i) for i in [0,1]]
        if isinstance(a,p.PCB_TRACK):
            layer={p.F_Cu:0,p.B_Cu:1,p.In2_Cu:2}[a.GetLayer()]
            return [(xy(a.GetStart()),layer),(xy(a.GetEnd()),layer)]
        return [(xy(a.GetPosition()),0 if a.IsOnLayer(p.F_Cu) else 1)]
    def islands(a,c):
        # KiCad's GetConnectedTracks excludes vias. Add the reverse links from
        # every via so the walk follows physical connections across layers.
        cn=b.GetConnectivity();via_map={}
        for v in b.GetTracks():
            if not isinstance(v,p.PCB_VIA) or v.GetNetname()!=a.GetNetname():continue
            for t in list(cn.GetConnectedTracks(v))+list(cn.GetConnectedPads(v)):
                via_map.setdefault(t.m_Uuid.AsString(),[]).append(v)
        def walk(start):
            seen={};stack=[start]
            while stack:
                t=stack.pop();u=t.m_Uuid.AsString()
                if u in seen:continue
                seen[u]=t
                neighbors=list(cn.GetConnectedTracks(t))+list(cn.GetConnectedPads(t))+via_map.get(u,[])
                stack.extend(x for x in neighbors if x.GetNetname()==start.GetNetname() and x.m_Uuid.AsString() not in seen)
            return seen
        return walk(a),walk(c)
    def anchors(members):
        vias=[t for t in members.values() if isinstance(t,p.PCB_VIA)]
        # A real through-via permits a transition to any allowed layer.
        if vias:return [(xy(t.GetPosition()),0) for t in vias]
        pads=[t for t in members.values() if isinstance(t,p.PAD)]
        if pads:return [e for t in pads for e in endpoints(t)]
        return list({e for t in members.values() for e in endpoints(t)})
    results=[]
    priority={net:i for i,net in enumerate(['XOUT','TUNE_1','TUNE_4','TUNE_6','SPI_SCLK','WAVE_OE_N'])}
    opens=json.loads(report_path.read_text())['unconnected_items']
    opens.sort(key=lambda v:priority.get(objects[v['items'][0]['uuid']].GetNetname(),200 if objects[v['items'][0]['uuid']].GetNetname()=='GND' else 100))
    for violation in opens:
        details=violation['items']
        if len(details)!=2:raise ValueError('Expected two endpoints')
        a,c=[objects[item['uuid']] for item in details]
        net=a.GetNetname();assert net==c.GetNetname()
        if only and net not in only:continue
        grid.WIDTH=(.16 if net in ('D+','D-','USB_DP','USB_DM') else .4 if net in ('+12V_A','-12V_A','+5V_A') or net.startswith('RACK_') else .25 if net in ('+5V_D','+3V3','+1V1','GND') else .1)
        if width is not None:grid.WIDTH=width
        grid.CLEAR=.15 if net in ('D+','D-','USB_DP','USB_DM') or net in ('+12V_A','-12V_A','+5V_A','+5V_D') or net.startswith('RACK_') else .1
        print('Routing',net,details[0]['description'],'to',details[1]['description'],flush=True)
        left,right=islands(a,c)
        if left.keys() & right.keys():
            print('Already physically connected:',net,flush=True);continue
        pairs=[(math.dist(x,y),x,y,l,m) for x,l in anchors(left) for y,m in anchors(right)]
        grid.STEP=step
        for _,x,y,l,m in sorted(pairs)[:12]:
            try:
                result=route(b,net,x,y,l,m,margin=5 if net=='GND' else margin)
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
    parser.add_argument('--step',type=float,default=.1)
    parser.add_argument('--width',type=float)
    parser.add_argument('--net',action='append')
    parser.add_argument('--margin',type=float,default=30)
    args=parser.parse_args();main(args.report,args.step,args.width,args.net,args.margin)
