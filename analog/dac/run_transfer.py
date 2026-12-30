#!/usr/bin/env python3
"""PDK VCO range test driven by an IDEAL coarse/fine DAC; DAC circuitry not modeled."""
import argparse
import json
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
p = argparse.ArgumentParser()
p.add_argument('--pdk',type=Path,default=ROOT/'pdk/gf180mcu/gf180mcuD')
p.add_argument('--notes',nargs='+',type=int,default=[24,36,48,60,69,72,84,96,108,120])
p.add_argument('--refine',action='store_true')
p.add_argument('--cascode',action='store_true')
p.add_argument('--output',type=Path,default=None)
a = p.parse_args()
if a.output is None:
    a.output = RESULTS/('transfer_cascode_results.json' if a.cascode else 'transfer_results.json')
vco = HERE/'triangle_vco_cascode.spice' if a.cascode else HERE.parent/'gf180/triangle_vco.spice'
models = a.pdk.resolve()/'libs.tech/ngspice'
if not (models/'sm141064.ngspice').exists():
    raise SystemExit(f'Missing PDK models: {models}')
rows=[]
for note in a.notes:
    if not 24 <= note <= 120: raise SystemExit("Notes must be within 24..120")
    wanted=440*2**((note-69)/12)
    low=60e-12*440*2**((24-69)/12)
    octave=min(7,(note-24)//12)
    base=low*2**octave
    fine=round((60e-12*wanted/base-1)*4095)
    bias=base*(1+fine/4095)
    stop=max(8/wanted,.005)
    td=stop/2
    step=min(1/wanted/400,1e-6)
    if a.refine: step /= 10
    options = '.options reltol=1e-5 abstol=1e-15 vntol=1e-7' if a.refine else ''
    with tempfile.TemporaryDirectory(prefix='wafer-dac-transfer-') as tmp:
        deck=f'''* Ideal DAC driving actual GF180 experimental VCO
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.param sw_stat_global=0 sw_stat_mismatch=0
.include "{vco}"
.temp 27
{options}
Vdd vdd 0 5
Vlow low 0 1.75
Vhigh high 0 3.25
Ibcomp vdd ibcomp 1u
Icharge ibcharge 0 {bias}
Idischarge vdd ibdischarge {bias}
Vrst rst 0 PWL(0 5 10u 5 10.01u 0)
Xosc tri low high ibcomp ibcharge ibdischarge rst vdd 0 triangle_vco
.tran {step} {stop}
.meas tran period TRIG v(tri) VAL=2.5 RISE=1 TD={td} TARG v(tri) VAL=2.5 RISE=2 TD={td}
.meas tran vmax MAX v(tri) FROM={td} TO={stop}
.meas tran vmin MIN v(tri) FROM={td} TO={stop}
.end
'''
        path=Path(tmp)/'test.spice';path.write_text(deck)
        proc=subprocess.run(['ngspice','-b',str(path)],capture_output=True,text=True)
        log=proc.stdout+proc.stderr
        if re.search(r'^Error',log,re.M):
            raise SystemExit(log)
        match=re.search(r'^period\s*=\s*([\deE.+-]+)',log,re.M)
        row=dict(note=note,target_hz=wanted,octave=octave,fine_code=fine,
                 ideal_dac_current_a=bias,oscillates=bool(match))
        if match:
            measured=1/float(match[1])
            row.update(measured_hz=measured,error_cents=1200*math.log2(measured/wanted))
        else:
            row['failure']='No settled 2.5 V rising-edge period measured'
        rows.append(row)
        print(json.dumps(row),flush=True)
# One-point gain calibration is a diagnostic, not a full calibration algorithm.
anchor=next((r for r in rows if r['note']==69),None)
if anchor and anchor['oscillates']:
    gain=anchor['measured_hz']/anchor['target_hz']
    for row in rows:
        if row['oscillates']:
            row['residual_after_a4_gain_correction_cents']=1200*math.log2(row['measured_hz']/gain/row['target_hz'])
a.output.write_text(json.dumps(dict(note='TT 27 C only. Ideal DAC, thresholds and references. No mismatch, noise, extracted parasitics or calibration loop. Gain-correction residual is diagnostic only.',cascode_output=a.cascode,refined_timestep=a.refine,cases=rows),indent=2)+'\n')
