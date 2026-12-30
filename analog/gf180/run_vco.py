#!/usr/bin/env python3
"""Characterize experimental GF180 triangle oscillator with ideal bias currents."""
import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'gf180'
RESULTS.mkdir(parents=True, exist_ok=True)
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--pdk', type=Path, default=ROOT / 'pdk/gf180mcu/gf180mcuD')
parser.add_argument('--output', type=Path, default=RESULTS / 'vco_results.json')
args = parser.parse_args()
models = args.pdk.resolve() / 'libs.tech/ngspice'
if not (models / 'sm141064.ngspice').exists():
    raise SystemExit(f'PDK models missing at {models}')

def run(corner, temp, current):
    with tempfile.TemporaryDirectory(prefix='wafer-synth-vco-') as tmp:
        work = Path(tmp)
        deck = f'''* GF180 current-controlled triangle oscillator experiment
.include "{models / 'design.ngspice'}"
.lib "{models / 'sm141064.ngspice'}" {corner}
.lib "{models / 'sm141064.ngspice'}" mimcap_typical
.param sw_stat_global=0 sw_stat_mismatch=0
.include "{Path(__file__).parent / 'triangle_vco.spice'}"
.temp {temp}
Vdd vdd 0 5
Vlow low 0 1.75
Vhigh high 0 3.25
Ibcomp vdd ibcomp 1u
Icharge ibcharge 0 {current}
Idischarge vdd ibdischarge {current}
Vrst rst 0 PWL(0 5 10u 5 10.01u 0)
Xosc tri low high ibcomp ibcharge ibdischarge rst vdd 0 triangle_vco
.tran 1u 15m
.meas tran period TRIG v(tri) VAL=2.5 RISE=1 TD=5m TARG v(tri) VAL=2.5 RISE=2 TD=5m
.meas tran vmax MAX v(tri) FROM=5m TO=15m
.meas tran vmin MIN v(tri) FROM=5m TO=15m
.meas tran supply AVG i(Vdd) FROM=5m TO=15m
.end
'''
        (work / 'test.spice').write_text(deck)
        proc = subprocess.run(['ngspice', '-b', 'test.spice'], cwd=work,
                              capture_output=True, text=True)
        log = proc.stdout + proc.stderr
        if proc.returncode or re.search(r'(^Error|aborted|failed)', log, re.M):
            raise SystemExit(log)
        def measured(name):
            match = re.search(rf'^{name}\s*=\s*([\deE.+-]+)', log, re.M)
            if not match:
                raise SystemExit(f'Missing {name}: {log}')
            return float(match[1])
        result = dict(corner=corner, temperature_c=temp, control_current_a=current,
                      frequency_hz=1/measured('period'), min_v=measured('vmin'),
                      max_v=measured('vmax'), supply_a=abs(measured('supply')))
        if not 1 < result['min_v'] < 2.2 or not 2.8 < result['max_v'] < 4:
            raise SystemExit(f'Unexpected triangle range: {result}')
        return result

cases = [(corner, 27, current) for corner in ('typical', 'ff', 'ss')
         for current in (26.4e-9, 52.8e-9)]
cases += [('typical', temp, 26.4e-9) for temp in (0, 70)]
results = [run(*case) for case in cases]
args.output.write_text(json.dumps(dict(pdk=str(args.pdk.resolve()),
    note='Ideal thresholds/bias; reset-assisted startup. No mismatch, DAC, extracted parasitics or calibration.',
    cases=results), indent=2) + '\n')
print(f'PASS: reset-assisted oscillation in {len(results)} current/corner/temperature cases.')
for r in results:
    print(f"{r['corner']:7s} {r['temperature_c']:2d} C, {r['control_current_a']*1e9:.1f} nA: "
          f"{r['frequency_hz']:.1f} Hz, {r['min_v']:.3f}..{r['max_v']:.3f} V, "
          f"{r['supply_a']*1e6:.2f} uA")
