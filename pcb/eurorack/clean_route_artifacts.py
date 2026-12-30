#!/usr/bin/env python3
"""Remove native-DRC dangling/edge artifacts and one conflicting track per pair.
Never modifies footprints or design rules. Rerun native DRC after each use.
"""
import json,sys
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
report=json.loads(Path(sys.argv[1]).read_text());project=(ROOT/'discrete.kicad_pro').read_text()
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));items={t.m_Uuid.AsString():t for t in b.GetTracks()};remove=set()
rails={'GND','+12V_A','-12V_A','+5V_A','+3V3','+1V1','VBUS'}
for v in report['violations']:
 candidates=[i['uuid'] for i in v['items'] if i['uuid'] in items]
 if v['type'] in {'track_dangling','via_dangling','copper_edge_clearance'}:remove.update(candidates)
 elif v['type']=='clearance' and candidates:
  # Prefer rerouting a signal trace over deleting a power via/branch.
  candidate=min(candidates,key=lambda u:(isinstance(items[u],p.PCB_VIA),items[u].GetNetname() in rails,p.ToMM(items[u].GetLength()) if not isinstance(items[u],p.PCB_VIA) else 0))
  remove.add(candidate)
for u in remove:b.Delete(items[u])
if remove:
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('Removed',len(remove),'native-DRC route artifacts; recheck connectivity and DRC')
