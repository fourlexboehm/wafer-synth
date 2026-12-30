#!/usr/bin/env python3
"""PDK-backed OTA/resistor VCA characterization. Characterization is not analog signoff."""
import argparse
import json
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'voice'
RESULTS.mkdir(parents=True, exist_ok=True)
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--pdk', type=Path, default=ROOT / 'pdk/gf180mcu/gf180mcuD')
parser.add_argument('--output', type=Path, default=RESULTS / 'vca_results.json')
args = parser.parse_args()
models = args.pdk.resolve() / 'libs.tech/ngspice'
if not (models / 'sm141064.ngspice').exists():
    raise SystemExit(f'PDK models missing at {models}')

def rows(path):
    return [list(map(float, line.split())) for line in path.read_text().splitlines()]

def run(corner, temp, bias, amplitude=None):
    with tempfile.TemporaryDirectory(prefix='wafer-synth-filter-') as tmp:
        work = Path(tmp)
        transient = '' if amplitude is None else f'''
tran 4u 80m
wrdata transient.txt v(in) v(out)
'''
        deck = f'''* Cascoded GF180 voice VCA with P-poly resistor load
.include "{models / 'design.ngspice'}"
.lib "{models / 'sm141064.ngspice'}" {corner}
.lib "{models / 'sm141064.ngspice'}" mimcap_typical
.lib "{models / 'sm141064.ngspice'}" res_typical
.param sw_stat_global=0 sw_stat_mismatch=0
.include "{Path(__file__).parent / 'voice_vca.spice'}"
.temp {temp}
Vdd vdd 0 5
Vin in 0 DC 2.5 AC 1 SIN(2.5 {(amplitude or 0)/20} 500)
Ib vdd ibias {bias}
Vref ref 0 2.5
* Differential drive: inn mirrors in about ref, so (in - inn) is twice the
* /20 bench signal, the filter tap's 60 mV peak at 0.6 V full-scale input.
Einn inn 0 vol='5-v(in)'
Xvca in inn out ibias ref vdd 0 voice_vca
.control
op
print v(out) i(vdd)
ac dec 60 1 100000
wrdata ac.txt vm(out)
noise v(out) Vin dec 30 20 20000
setplot noise1
wrdata noise.txt onoise_spectrum
{transient}
.endc
.end
'''
        (work / 'test.spice').write_text(deck)
        proc = subprocess.run(['ngspice', '-b', 'test.spice'], cwd=work,
                              capture_output=True, text=True)
        log = proc.stdout + proc.stderr
        if proc.returncode or re.search(r'(^Error|aborted|failed)', log, re.M):
            raise SystemExit(log)
        data = rows(work / 'ac.txt')
        gain = data[0][1]
        pole = next((f for f, g in data if g < gain / math.sqrt(2)), None)
        def measured(name):
            match = re.search(rf'{re.escape(name)}\s*=\s*([\deE.+-]+)', log)
            if not match:
                raise SystemExit(f'Missing {name}: {log}')
            return float(match[1])
        noise = rows(work / 'noise.txt')
        variance = sum((b[0] - a[0]) * (a[1]**2 + b[1]**2) / 2
                       for a, b in zip(noise, noise[1:]))
        result = dict(corner=corner, temperature_c=temp, bias_a=bias, full_audio_gain_at_dc=gain/20,
                      pole_hz=pole, dc_gain=gain, dc_output_v=measured('v(out)'),
                      supply_a=abs(measured('i(vdd)')), noise_20_20k_vrms=math.sqrt(variance))
        if amplitude is not None:
            data = [r for r in rows(work / 'transient.txt') if r[0] >= 0.04]
            duration = data[-1][0] - data[0][0]
            harmonics = []
            for order in range(1, 6):
                omega = 2 * math.pi * 500 * order
                # Center around DC to avoid integrating a large common-mode offset.
                def value(row, trig):
                    return (row[3] - result['dc_output_v']) * trig(omega * row[0])
                integrals = [sum((b[0] - a[0]) * (value(a, trig) + value(b, trig)) / 2
                                 for a, b in zip(data, data[1:]))
                             for trig in (math.sin, math.cos)]
                harmonics.append(2 * math.hypot(*integrals) / duration)
            result.update(input_peak_v=amplitude, fundamental_peak_v=harmonics[0],
                          thd_2_to_5=math.sqrt(sum(h*h for h in harmonics[1:])) / harmonics[0])
        if not all(math.isfinite(v) for v in (gain, variance)):
            raise SystemExit(f'Invalid characterization: {result}')
        return result

results = [run(corner, temp, bias) for corner in ('typical',)
           for temp in (27,) for bias in (0, 1e-9, 1e-6, 10e-6, 100e-6)]
large_signal = [run('typical', 27, bias, amplitude)
                for bias in (1e-6, 10e-6, 100e-6) for amplitude in (0.1, 0.6)]
args.output.write_text(json.dumps(dict(pdk=str(args.pdk.resolve()),
    device_models='6V MOS; typical P-poly resistor',
    note='Ideal reference/volume bias; differential input from an ideal mirrored bench source (the filter mode tap supplies it in a voice). No envelope, DAC, mismatch or extraction. One VCA, not a complete voice.',
    small_signal=results, large_signal=large_signal), indent=2) + '\n')
print(f'Characterized {len(results)} corner/temperature/bias cases and {len(large_signal)} amplitude cases.')
for r in results:
    if r['corner'] == 'typical' and r['temperature_c'] == 27:
        print(f"bias {r['bias_a']*1e9:6.1f} nA: gain {r['full_audio_gain_at_dc']:.4f}; noise {r['noise_20_20k_vrms']*1e6:.1f} uVrms")
for r in large_signal:
    print(f"bias {r['bias_a']*1e9:4.0f} nA, input {r['input_peak_v']:.2f} Vpk: THD {100*r['thd_2_to_5']:.2f}%")
