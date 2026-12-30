#!/usr/bin/env python3
"""PDK resistor/MOS switch fine DAC: all-code DC INL/DNL, no buffer/current converter."""
import argparse
import json
import hashlib
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)
import subprocess
import tempfile
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD')
p.add_argument('--taper',action=argparse.BooleanOptionalAction,default=True)
p.add_argument('--switch-scale',type=int,default=128)
p.add_argument('--output',type=Path,default=RESULTS/'fine_dac_results.json')
p.add_argument('--full-corners',action='store_true')
a=p.parse_args()
models=a.pdk.resolve()/'libs.tech/ngspice'
if not (models/'sm141064.ngspice').exists(): raise SystemExit('Missing PDK')
rows=[]
cases=[('typical',27)]
if a.full_corners: cases += [('ff',27),('ss',27),('typical',0),('typical',70)]
for corner,temp in cases:
    with tempfile.TemporaryDirectory(prefix='wafer-fine-dac-') as tmp:
        work=Path(tmp)
        bits='\n'.join(f'Bb{i} b{i} 0 V=5*(floor(V(code)/{2**i})-2*floor(V(code)/{2**(i+1)}))\nBbn{i} bn{i} 0 V=5-V(b{i})' for i in range(12))
        deck=f'''* Fine DAC all-code static transfer with ideal reference and digital drivers
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" {corner}
.lib "{models/'sm141064.ngspice'}" res_typical
.param sw_stat_global=0 sw_stat_mismatch=0
.include "{HERE/'fine_dac12.spice'}"
.param dac_switch_scale={a.switch_scale} dac_taper={int(a.taper)}
.temp {temp}
.options reltol=1e-6 abstol=1e-15 vntol=1e-9
Vdd vdd 0 5
Vref ref 0 2.5
Vcode code 0 0
{bits}
Xd out ref vdd 0 {' '.join(f'b{i} bn{i}' for i in range(12))} fine_dac12
Rload out 0 1e12
.control
set wr_singlescale
set wr_vecnames
set numdgt=12
dc Vcode 0 4095 1
wrdata transfer.dat v(out) i(Vref)
quit
.endc
.end
'''
        (work/'test.spice').write_text(deck)
        proc=subprocess.run(['ngspice','-b','test.spice'],cwd=work,capture_output=True,text=True)
        if proc.returncode or not (work/'transfer.dat').exists(): raise SystemExit(proc.stdout+proc.stderr)
        data=[[float(v) for v in line.split()] for line in (work/'transfer.dat').read_text().splitlines()[1:]]
        if len(data)!=4096: raise SystemExit(f'Expected 4096 codes, got {len(data)}')
        values=[r[1] for r in data];lsb=(values[-1]-values[0])/4095
        inl=[(v-values[0])/lsb-i for i,v in enumerate(values)]
        dnl=[(values[i+1]-values[i])/lsb-1 for i in range(4095)]
        # Fine-current mapping uses I=Ibase*(1+Vdac/Vref), with ideal downstream stages.
        ideal_errors=[1200*math.log2((1+v/2.5)/(1+i/4096)) for i,v in enumerate(values)]
        row=dict(taper=a.taper,switch_scale=a.switch_scale,corner=corner,temperature_c=temp,codes=4096,zero_v=values[0],fullscale_v=values[-1],
                 endpoint_lsb_v=lsb,max_abs_inl_lsb=max(map(abs,inl)),min_dnl_lsb=min(dnl),max_dnl_lsb=max(dnl),
                 monotonic=min(dnl)>-1,peak_abs_untrimmed_fine_pitch_error_cents=max(map(abs,ideal_errors)),
                 max_reference_current_a=max(abs(r[2]) for r in data))
        rows.append(row);print(json.dumps(row),flush=True)
a.output.write_text(json.dumps(dict(note='Unbuffered resistor/MOS-switch DAC. Ideal voltage references/digital drivers. No mismatch, noise, settling, octave scaling, voltage-to-current converter or extraction. res_typical used for all runs; FET corner sections do not necessarily vary 6V devices.',netlist_sha256=hashlib.sha256((HERE/'fine_dac12.spice').read_bytes()).hexdigest(),cases=rows),indent=2)+'\n')
