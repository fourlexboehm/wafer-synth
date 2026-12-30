#!/usr/bin/env python3
"""Finish native-DRC SCLK open and increase clearance at one supply via."""
import json,sys
from pathlib import Path
import pcbnew as p
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'eurorack'))
import finish_bridges as grid
grid.ROOT=ROOT;grid.CLEAR=.1;grid.WIDTH=.1;grid.STEP=.025
(ROOT/'routing/inner_signal_nets.json').write_text('[]\n')
b=p.LoadBoard(str(ROOT/'wafersynth.kicad_pcb'))
v=next(t for t in b.GetTracks() if isinstance(t,p.PCB_VIA) and t.GetNetname()=='+5V_D' and abs(p.ToMM(t.GetPosition().x)-44.9299)<.001 and abs(p.ToMM(t.GetPosition().y)-66.9501)<.001)
old=v.GetPosition();new=p.VECTOR2I(old.x-p.FromMM(.12),old.y)
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA) or t.GetNetname()!=v.GetNetname():continue
 if t.GetStart()==old:t.SetStart(new)
 if t.GetEnd()==old:t.SetEnd(new)
v.SetPosition(new)
result=grid.route(b,'SYNTH_SCLK_5V',(54.175,54.8839),(65.2,59.96),0,1,margin=8)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'wafersynth.kicad_pcb'),b)
(ROOT/'routing/local-finishing.json').write_text(json.dumps({'via_shift_mm':[-.12,0],'bridge':result},indent=2)+'\n')
