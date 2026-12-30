#!/usr/bin/env python3
"""Export seeded routing for remaining signals, preserving USB and ground.
The inner ground planes remain in KiCad; their already-connected outer routing
is fixed and omitted plane polygons avoid Freerouting's expensive plane graph.
"""
import json,re,shutil
from pathlib import Path
import wx;app=wx.App(False);wx.Log.EnableLogging(False)
import pcbnew as p
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'routing'
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
shutil.copy2(ROOT/'discrete.kicad_pcb',WORK/'cleanup-input.kicad_pcb')
for track in b.GetTracks():
 if track.GetNetname() in {'GND','D+','D-','USB_DP','USB_DM'}:track.SetLocked(True)
for zone in list(b.Zones()):b.Remove(zone)
path=WORK/'cleanup.dsn'
assert p.ExportSpecctraDSN(b,str(path))
s=path.read_text().replace('(clearance 200)','(clearance 150)')
match=re.search(r'\(class kicad_default (.*?)\n\s*\(circuit',s,re.S)
assert match
classes=[('AnalogPower',['+12V_A','-12V_A','+5V_A'],400),('DigitalPower',['+3V3','+1V1','VBUS'],250),('Ground',['GND'],200)]
exclude={name for _,names,_ in classes for name in names}
tokens=re.findall(r'"(?:\\.|[^"\\])*"|\S+',match[1])
tokens=[token for token in tokens if (json.loads(token) if token.startswith('"') else token) not in exclude]
s=s[:match.start(1)]+' '.join(tokens)+s[match.end(1):]
offset=s.index('  (wiring');close=s.rfind('  )',0,offset)
extra=''.join(f'    (class {name} '+ ' '.join(nets)+f' (circuit (use_via "Via[0-3]_600:300_um")) (rule (width {width}) (clearance 150)))\n' for name,nets,width in classes)
s=s[:close]+extra+s[close:];path.write_text(s)
print('Exported seeded cleanup routing:',path)
