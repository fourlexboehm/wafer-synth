"""Export revised placement with a digital routing layer and conservative edge envelope."""
from pathlib import Path
import json,re
from route import prepare,ROOT,WORK
prepare()
s=(WORK/'discrete.dsn').read_text()
# Default 0.15 mm signals; wide supply rails and USB retain their own rules.
assert s.count('(width 200)')==2
s=s.replace('(width 200)','(width 150)')
allowed=set(json.loads((ROOT/'connections.json').read_text())['U1'].values())-{'USB_DP','USB_DM','XIN','XOUT','+3V3','+1V1','GND','QSPI_SS','POT_ADC','RUN',None}
allowed|={'SHIFT_CHAIN'}|{'WAVE_'+str(v)+'_'+str(bit) for v in range(1,7) for bit in [0,1]}
m=re.search(r'\(class kicad_default (.*?)\n\s*\(circuit',s,re.S);assert m
names=re.findall(r'"(?:\\.|[^"\\])*"|\S+',m[1]);chosen=[t for t in names if (json.loads(t) if t.startswith('"') else t) in allowed]
s=s[:m.start(1)]+' '.join(t for t in names if t not in chosen)+s[m.end(1):]
idx=s.index('  (wiring');before=s[:idx];end=before.rfind('  )')
s=before[:end]+'    (class DigitalDistribution '+' '.join(chosen)+'\n      (circuit (use_layer F.Cu In2.Cu B.Cu) (use_via "Via[0-3]_450:200_um"))\n      (rule (width 150) (clearance 100)))\n'+before[end:]+s[idx:]
(WORK/'discrete.dsn').write_text(s)
(WORK/'inner_signal_nets.json').write_text(json.dumps(sorted(allowed),indent=2)+'\n')
print('Prepared revised full route:',len(chosen),'digital nets may use In2; In1 reserved for GND')
