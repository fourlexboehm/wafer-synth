#!/usr/bin/env python3
"""Reproducible PDK resistor placement trial. NO interconnect/LVS or finished macro."""
import argparse
import json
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
logical=[f'leg{i}{half}' for i in range(12) for half in ('a','b')]+[f'link{i}' for i in range(1,12)]+['term0','term1']
assert len(logical)==37
pairs=[]
for y in range(10):
    for x in range(10):
        other=(9-x,9-y)
        if (y,x)<(other[1],other[0]):
            distance=(x-4.5)**2+(y-4.5)**2
            pairs.append((distance,(x,y),other))
pairs.sort()
placements=[]
for i,(_,first,second) in enumerate(pairs):
    role=logical[i] if i<37 else 'dummy'
    for half,(x,y) in enumerate((first,second)):
        placements.append(dict(instance=f'{role}_{i}_{half}',logical_unit=role,
                               half=half,x_um=x*8,y_um=y*38))
# Every electrically used R consists of a symmetric pair with the same centroid.
for role in logical:
    members=[v for v in placements if v['logical_unit']==role]
    assert sum(v['x_um'] for v in members)/2==36
    assert sum(v['y_um'] for v in members)/2==171
lines=['load dac_res_half -silent','box values 0 0 0 0',
       'gf180mcu::ppolyf_u_draw [dict merge [gf180mcu::ppolyf_u_defaults] {w 2.0 l 30.0 guard 1}]',
       'save dac_res_half','drc check','drc catchup',
       'puts "UNIT_DRC [drc list count total]"',
       'load fine_dac_res_placement -silent','box remove','box values 0 0 0 0']
for v in placements:
    lines += [f'box position {v["x_um"]}um {v["y_um"]}um',
              f'getcell dac_res_half child 0 0',f'identify {v["instance"]}']
lines+=['save fine_dac_res_placement','drc check','drc catchup',
        'puts "ARRAY_DRC [drc list count total]"','select top cell',
        'puts "ARRAY_BOX [box values]"','gds write fine_dac_res_placement.gds','quit -noprompt']
(HERE/'build.tcl').write_text('\n'.join(lines)+'\n')
# Set only the PDK root; preserve the caller's process environment.
import os
env=dict(os.environ,PDK_ROOT=str(pdk.parent))
with tempfile.TemporaryDirectory(prefix='wafer-dac-layout-') as tmp:
    proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),str(HERE/'build.tcl')],cwd=tmp,env=env,capture_output=True,text=True)
    generated={f.name:f.read_bytes() for f in Path(tmp).iterdir() if f.suffix in ('.mag','.gds')}
log=proc.stdout+proc.stderr
(HERE/'magic_drc.log').write_text(log)
if proc.returncode or any(v in log for v in ('Error',"There isn't",'not in the edit cell')): raise SystemExit(log)
counts={name:int(value) for name,value in re.findall(r'(UNIT_DRC|ARRAY_DRC) (\d+)',log)}
if len(counts)!=2 or any(counts.values()): raise SystemExit(log)
match=re.search(r'ARRAY_BOX (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log)
if not match: raise SystemExit(log)
bounds=[int(v)*.005 for v in match.groups()]
width,height=bounds[2]-bounds[0],bounds[3]-bounds[1]
assert width>50 and height>300, "Placement must contain the full array"
assert generated['fine_dac_res_placement.mag'].count(b'\nuse ') == 100
for name,data in generated.items(): (HERE/name).write_bytes(data)
(HERE/'placement.json').write_text(json.dumps(dict(status='UNROUTED placement trial; local Magic DRC only, no LVS/PEX/signoff',
     half_unit_geometry_um=dict(width=2,length=30),active_half_units=74,dummies=26,
     bounding_box_um=bounds,width_um=width,height_um=height,area_mm2=width*height/1e6,
     local_magic_drc=counts,placements=placements),indent=2)+'\n')
# Reviewable geometry illustration; not a mask or extracted layout rendering.
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="650" height="880" viewBox="0 0 650 880">',
     '<rect width="650" height="880" fill="#101820"/>',
     '<text x="25" y="30" fill="white" font-size="20">Fine DAC resistor placement trial</text>',
     '<text x="25" y="55" fill="#aebdca" font-size="14">74 active half-units + 26 dummies · UNROUTED · schematic view</text>']
for v in placements:
    x=40+v['x_um']*7;y=80+v['y_um']*2
    color='#52616b' if v['logical_unit']=='dummy' else '#45a8c4'
    svg.append(f'<rect x="{x}" y="{y}" width="30" height="65" fill="{color}"><title>{v["instance"]}</title></rect>')
svg+=['<text x="25" y="855" fill="white" font-size="15">Each R uses two identical units at symmetric positions; routing pending.</text>','</svg>']
(HERE/'placement.svg').write_text('\n'.join(svg)+'\n')
print(f'PASS: local Magic DRC zero; unrouted resistor trial {width:.2f} x {height:.2f} um, {width*height/1e6:.5f} mm2')
