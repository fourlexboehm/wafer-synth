"""Preserve routed progress; enable In2 for digital distribution only."""
import json,re
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'routing'
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
report=json.loads((WORK/'drc.json').read_text())
# Drop only dangling vias reported by KiCad; keep every useful routed segment.
remove={i['uuid'] for v in report['violations'] if v['type']=='via_dangling' or v['type']=='copper_edge_clearance' for i in v['items']}
# Remove the single conflicting signal segment for rerouting; retain power branch.
remove|={i['uuid'] for v in report['violations'] if v['type']=='clearance' for i in v['items'] if '[WAVE_AC_4]' in i['description']}
for t in list(b.GetTracks()):
 if t.m_Uuid.AsString() in remove:b.Delete(t)
for z in list(b.Zones()):b.Delete(z)
# Inner layer carries long digital control distribution, not timing/hold/audio nets.
allowed={n for n in json.loads((ROOT/'connections.json').read_text())['U1'].values() if n and n not in {'USB_DP','USB_DM','XIN','XOUT','+3V3','+1V1','GND','QSPI_SS','POT_ADC','RUN'}}
allowed|={'SHIFT_CHAIN'}|{'WAVE_'+str(v)+'_'+str(bit) for v in range(1,7) for bit in [0,1]}
path=WORK/'congestion-retry.dsn';assert p.ExportSpecctraDSN(b,str(path))
s=path.read_text().replace('(type power)','(type signal)')
s=re.sub(r'^\s*\(plane GND .*\)\s*$', '',s,flags=re.M)
s=s.replace('(circuit\n','(circuit\n        (use_layer F.Cu B.Cu)\n')
# Remove digital nets from their original default class and assign explicit third-layer class.
m=re.search(r'\(class kicad_default (.*?)\n\s*\(circuit',s,re.S);assert m
names=re.findall(r'"(?:\\.|[^"\\])*"|\S+',m[1]);chosen=[t for t in names if (json.loads(t) if t.startswith('"') else t) in allowed]
remaining=[t for t in names if t not in chosen]
s=s[:m.start(1)]+' '.join(remaining)+s[m.end(1):]
idx=s.index('  (wiring');before=s[:idx];end=before.rfind('  )')
extra='    (class DigitalDistribution '+' '.join(chosen)+'\n      (circuit (use_layer F.Cu In2.Cu B.Cu) (use_via "Via[0-3]_450:200_um"))\n      (rule (width 150) (clearance 100)))\n'
s=before[:end]+extra+before[end:]+s[idx:];path.write_text(s)
(WORK/'inner_signal_nets.json').write_text(json.dumps(sorted(allowed),indent=2)+'\n')
print('Exported seeded routing; added In2 for',len(chosen),'digital nets; In1 remains ground reference')
