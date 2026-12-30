#!/usr/bin/env python3
"""Remove only dangling tracks/vias identified by a native KiCad DRC report."""
import argparse,json
from pathlib import Path
import wx;app=wx.App(False);wx.Log.EnableLogging(False)
import pcbnew as p
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('report',type=Path);args=parser.parse_args()
project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
items={item.m_Uuid.AsString():item for item in b.GetTracks()};count=0
for violation in json.loads(args.report.read_text())['violations']:
 if violation['type'] not in ('track_dangling','via_dangling'):continue
 for detail in violation['items']:
  item=items.get(detail['uuid'])
  if item is not None:b.Delete(item);count+=1
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('Pruned',count,'dangling items; run native DRC again')
