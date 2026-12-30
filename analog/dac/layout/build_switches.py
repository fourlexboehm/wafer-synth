#!/usr/bin/env python3
"""PDK MOS switch-bank area trials. Unconnected fingers; not LVS-ready cells."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
SOURCE=Path(__file__).resolve().parent
HERE=SOURCE.parents[2]/"build/layout/dac-trials"
HERE.mkdir(parents=True,exist_ok=True)
p=argparse.ArgumentParser()
p.add_argument('--pdk',type=Path,default=SOURCE.parents[2]/'pdk/gf180mcu/gf180mcuD')
a=p.parse_args();pdk=a.pdk.resolve()
lines=[]
for kind,w in [('n',4),('p',8)]:
    for scale in (1,2,4,8,16,32,64,128):
        name=f'dac_{kind}switch_{scale}'
        nf=min(scale,16);m=scale//nf
        device='nfet' if kind=='n' else 'pfet'
        lines += [f'load {name} -silent','box remove','box values 0 0 0 0',
                  f'gf180mcu::{device}_06v0_draw [dict merge [gf180mcu::{device}_06v0_defaults] {{w {w}.0 l 0.7 nf {nf} m {m} guard 1}}]',
                  f'save {name}','drc check','drc catchup',
                  f'puts "SW_DRC {kind} {scale} [drc list count total]"','select top cell',
                  f'puts "SW_BOX {kind} {scale} [box values]"',f'gds write {name}.gds']
lines += ['quit -noprompt']
(HERE/'build_switches.tcl').write_text('\n'.join(lines)+'\n')
with tempfile.TemporaryDirectory(prefix='wafer-dac-switch-layout-') as tmp:
    proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),str(HERE/'build_switches.tcl')],
        cwd=tmp,env=dict(os.environ,PDK_ROOT=str(pdk.parent)),capture_output=True,text=True)
    generated={f.name:f.read_bytes() for f in Path(tmp).iterdir() if f.suffix in ('.mag','.gds')}
log=proc.stdout+proc.stderr;(HERE/'switch_drc.log').write_text(log)
checks=re.findall(r'SW_DRC ([np]) (\d+) (\d+)',log)
if proc.returncode or len(checks)!=16 or any(int(v[2]) for v in checks) or 'Error' in log: raise SystemExit(log)
rows=[]
for kind,scale,*box in re.findall(r'SW_BOX ([np]) (\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log):
    bounds=[int(x)*.005 for x in box]
    width=bounds[2]-bounds[0];height=bounds[3]-bounds[1]
    rows.append(dict(kind=kind,scale=int(scale),width_um=width,height_um=height,area_um2=width*height,local_magic_drc=0))
assert len(rows)==16
assert len(generated)==32
for name,data in generated.items(): (HERE/name).write_bytes(data)
areas={(x['kind'],x['scale']):x['area_um2'] for x in rows}
constant=24*(areas['n',128]+areas['p',128])/1e6
scales=[max(1,128//2**(11-i)) for i in range(12)]
tapered=sum(2*(areas['n',s]+areas['p',s]) for s in scales)/1e6
(HERE/'switch_area.json').write_text(json.dumps(dict(status='Unrouted device-bank trials; guard rings included, no gates/source/drain interconnect, no LVS/PEX/signoff.',
    devices=rows,constant_128_switch_area_per_voice_mm2=constant,
    tapered_switch_area_per_voice_mm2=tapered,tapered_multiplicities_lsb_to_msb=scales),indent=2)+'\n')
print(f'PASS: 16 switch-bank local DRC checks; constant area {constant:.5f}, tapered {tapered:.5f} mm2 per fine DAC, excluding routing/drivers')
