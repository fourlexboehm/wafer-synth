#!/usr/bin/env python3
"""Recursively remove open track tails using KiCad's native connectivity test."""
import sys,wx,pcbnew as p
from pathlib import Path
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text();total=0
items={t.m_Uuid.AsString():t for t in b.GetTracks()};candidates=set(items)
for i in range(1000):
 b.BuildConnectivity();cn=b.GetConnectivity()
 leaves=[items[u] for u in candidates if u in items and (not isinstance(items[u],p.PCB_VIA) or '--tracks-only' not in sys.argv) and cn.TestTrackEndpointDangling(items[u],False)]
 if not leaves:
  # GetConnectedTracks does not include vias, so revisit the full board
  # before concluding that the local work queue has removed every tail.
  if candidates!=set(items):
   candidates=set(items);continue
  break
 if i%25==0:print("Pruning pass",i,"leaves",len(leaves),flush=True)
 neighbors={a.m_Uuid.AsString() for t in leaves for a in cn.GetConnectedTracks(t)}
 for t in leaves:
  items.pop(t.m_Uuid.AsString(),None);b.Delete(t)
 candidates=neighbors & items.keys()
 total+=len(leaves)
else:raise RuntimeError('Native leaf pruning did not converge')
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('Pruned',total,'dangling track/via items in',i,'connectivity passes')
