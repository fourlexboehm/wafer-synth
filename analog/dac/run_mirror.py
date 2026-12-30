#!/usr/bin/env python3
"""DC compliance of the VCO's baseline mirrors; ideal reference currents, no DAC."""
import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)
import re
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD')
a=p.parse_args()
models=a.pdk.resolve()/'libs.tech/ngspice'
if not (models/'sm141064.ngspice').exists(): raise SystemExit('Missing PDK models')
rows=[]
for corner in ('typical','ff','ss'):
    for bias in (1.9621917397544896e-9,26.4e-9,100e-9,502.3210853771493e-9):
        with tempfile.TemporaryDirectory(prefix='wafer-dac-mirror-') as tmp:
            deck=f'''* Baseline mirror output-voltage compliance, not a finished DAC
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" {corner}
.param sw_stat_global=0 sw_stat_mismatch=0
.temp 27
Vdd vdd 0 5
Irefn vdd rn {bias}
Irefp rp 0 {bias}
Irefnc vdd rnc {bias}
Irefpc rpc 0 {bias}
.include "{HERE/'cascode_mirror.spice'}"
Xnc rnc outnc 0 dac_ncascode
Xpc rpc outpc vdd dac_pcascode
Eoutnc outnc 0 outn 0 1
Eoutpc outpc 0 outn 0 1
Xnr rn rn 0 0 nfet_06v0 w=2u l=4u
Xno outn rn 0 0 nfet_06v0 w=2u l=4u
Xpr rp rp vdd vdd pfet_06v0 w=2u l=4u
Xpo outp rp vdd vdd pfet_06v0 w=2u l=4u
Voutn outn 0 1.75
Eoutp outp 0 outn 0 1
.dc Voutn 1.70 3.30 0.05
.meas dc nlow FIND i(Voutn) AT=1.75
.meas dc nhigh FIND i(Voutn) AT=3.25
.meas dc plow FIND i(Eoutp) AT=1.75
.meas dc phigh FIND i(Eoutp) AT=3.25
.meas dc nclow FIND i(Eoutnc) AT=1.75
.meas dc nchigh FIND i(Eoutnc) AT=3.25
.meas dc pclow FIND i(Eoutpc) AT=1.75
.meas dc pchigh FIND i(Eoutpc) AT=3.25
.end
'''
            path=Path(tmp)/'test.spice';path.write_text(deck)
            proc=subprocess.run(['ngspice','-b',str(path)],capture_output=True,text=True)
            log=proc.stdout+proc.stderr
            if proc.returncode: raise SystemExit(log)
            row=dict(corner=corner,reference_current_a=bias)
            for device in ('n','p','nc','pc'):
                currents=[]
                for endpoint in ('low','high'):
                    m=re.search(rf'^{device}{endpoint}\s*=\s*([\deE.+-]+)',log,re.M)
                    if not m: raise SystemExit(log)
                    currents.append(abs(float(m[1])))
                row[device]=dict(current_at_1p75v_a=currents[0],current_at_3p25v_a=currents[1],
                    compliance_span_percent=100*abs(currents[1]-currents[0])/bias,
                    max_reference_error_percent=100*max(abs(x/bias-1) for x in currents))
            rows.append(row)
(RESULTS/'mirror_results.json').write_text(json.dumps(dict(note='Baseline and self-biased stacked cascode 2um/4um mirrors at 5V, 27C, ideal reference currents. No output switch, mismatch, noise, layout or calibration. Compliance span is not a direct pitch-error measurement.',cases=rows),indent=2)+'\n')
for r in rows: print(r)
