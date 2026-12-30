"""Check the four-pole voice filter: cutoff range, noise, distortion, resonance,
common-mode stability, and full-scale cutoff/resonance across PVT."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, math, re, subprocess, tempfile

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'voice'
RESULTS.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
models = HERE.parents[1] / 'pdk/gf180mcu/gf180mcuD/libs.tech/ngspice'
# Branch currents from the quad cutoff converter (1/4 scale): ~codes 45, 450, 4095.
CUTOFFS = [.32e-6, 3.2e-6, 29.4e-6]
RESONANCE = 1.0      # ires/icut for the resonance check (~+7 dB peak)
FOLLOWER = 35e-6     # per state follower; synth_voice sources 8x this


def deck(analysis, icut, k=0., corner='typical', temp=27, vdd=5., source='DC 2.5 AC 1'):
    return f'''* Voice filter check, ideal bias currents
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" {corner}
.lib "{models/'sm141064.ngspice'}" res_typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.include "{HERE/'voice_filter.spice'}"
.param sw_stat_global=0 sw_stat_mismatch=0
.temp {temp}
Vdd vdd 0 {vdd}
Vref ref 0 2.5
Vin in 0 {source}
''' + ''.join(f'Ic{i} vdd ic{i} {icut}\n' for i in range(1, 5)) + f'''Ir vdd ir {k*icut}
Ib vdd ib {8*FOLLOWER}
Xf in lpp lpm bpp bpm hpp hpm ic1 ic2 ic3 ic4 ir ib ref vdd 0 voice_filter
.control
{analysis}
quit
.endc
.end
'''


def run(text):
    with tempfile.TemporaryDirectory(prefix='wafer-filter-check-') as directory:
        work = Path(directory)
        (work/'test.spice').write_text(text)
        result = subprocess.run(['ngspice', '-b', 'test.spice'], cwd=work, capture_output=True, text=True)
        log = result.stdout + result.stderr
        if result.returncode or re.search(r'(^Error|aborted|failed)', log, re.M):
            raise RuntimeError(log[-3000:])
        return log


def value(log, name):
    match = re.search(rf'^{name}\s*=\s*([\deE.+-]+)', log, re.M)
    if not match:
        raise RuntimeError(f'missing {name}: {log[-3000:]}')
    return float(match[1])


AC = '''op
print v(xf.s1p) v(xf.s4m) v(lpp)-v(lpm)
ac dec 40 5 200k
let lp=db(v(lpp)-v(lpm))
let lpr=lp-lp[0]
meas ac lp_dc find lp at=10
meas ac lp_peak max lpr
meas ac f3db_hz when lpr=-3 fall=last
let bp=db(v(bpp)-v(bpm))
let hp=db(v(hpp)-v(hpm))
meas ac bp_peak max bp
meas ac hp_hf find hp at=150k'''


def small_signal(icut, k=0., **pvt):
    log = run(deck(AC + ('' if pvt else '''
noise v(lpp,lpm) Vin dec 20 20 20k
setplot noise2
print onoise_total'''), icut, k, **pvt))
    row = dict(cutoff_branch_current_a=icut, resonance_ratio=k, **pvt,
               dc_common_mode_v=value(log, r'v\(xf\.s1p\)'), lp_dc_offset_v=value(log, r'v\(lpp\)-v\(lpm\)'),
               lp_dc_gain_db=value(log, 'lp_dc'), lp_peak_db=value(log, 'lp_peak'), f3db_hz=value(log, 'f3db_hz'),
               hp_highfrequency_db=value(log, 'hp_hf'))
    if not pvt:
        row['lp_noise_v_rms'] = value(log, 'onoise_total')
    return row


def thd(icut, freq, mode):
    """THD of a 0.6 V peak single-ended sine at the selected tap."""
    period = 1/freq
    log = run(deck(f'''tran {period/200} {12*period} {4*period} {period/200}
fourier {freq} v({mode}p)-v({mode}m)''', icut, source=f'SIN(2.5 .6 {freq})'))
    return float(re.search(r'THD:\s*([\deE.+-]+)\s*%', log)[1])


def common_mode_step(icut):
    """Inject Ib/10 into both stage-2 state wires and require the common mode
    to settle flat (the floating-cap CMFB oscillated before the grounded caps)."""
    stop = max(40e-6, 6.4e-4*1e-6/icut)
    log = run(deck(f'''tran {stop/4000} {stop} 0 {stop/4000}
let cm=(v(xf.s2p)+v(xf.s2m))/2
meas tran settled_max max cm from={.7*stop} to={stop}
meas tran settled_min min cm from={.7*stop} to={stop}''', icut).replace(
        'Xf in', f'Ia 0 xf.s2p PULSE(0 {icut/10} 2u 10n 10n 1 2)\nIb2 0 xf.s2m PULSE(0 {icut/10} 2u 10n 10n 1 2)\nXf in'))
    return value(log, 'settled_max') - value(log, 'settled_min')


with ThreadPoolExecutor(12) as pool:
    flat = [pool.submit(small_signal, icut) for icut in CUTOFFS]
    resonant = [pool.submit(small_signal, icut, RESONANCE) for icut in CUTOFFS]
    steps = [pool.submit(common_mode_step, icut) for icut in CUTOFFS]
    cases = [f.result() for f in flat]
    distortion = [dict(lp_f3_half=pool.submit(thd, icut, row['f3db_hz']/2, 'lp'),
                       lp_f3=pool.submit(thd, icut, row['f3db_hz'], 'lp'),
                       hp_2f3=pool.submit(thd, icut, 2*row['f3db_hz'], 'hp')) for icut, row in zip(CUTOFFS, cases)]
    pvt = [pool.submit(small_signal, CUTOFFS[-1], k, corner=c, temp=t, vdd=v)
           for c in ['typical', 'ff', 'ss', 'fs', 'sf'] for t in [0, 70] for v in [4.75, 5.25] for k in [0, RESONANCE]]
    for row, d, r, s in zip(cases, distortion, resonant, steps):
        row.update({f'thd_pct_{key}': f.result() for key, f in d.items()})
        r = r.result()
        row.update(resonant_peak_db=r['lp_peak_db'], resonant_dc_gain_db=r['lp_dc_gain_db'],
                   common_mode_settled_ripple_v=s.result(),
                   snr_db=20*math.log10(1.2/20/math.sqrt(2)/row['lp_noise_v_rms']))
        print(json.dumps(row), flush=True)
    corners = [f.result() for f in pvt]
f3db = [row['f3db_hz'] for row in cases]
full = [row['f3db_hz'] for row in corners if row['resonance_ratio'] == 0]
peaks = [row['lp_peak_db'] for row in corners if row['resonance_ratio'] > 0]
checks = {'cutoff_rises': all(b > 4*a for a, b in zip(f3db, f3db[1:])),
          'full_scale_above_8khz_all_pvt': min(full) > 8e3,
          'resonance_present_all_pvt': min(peaks) > 3,
          'bass_kept_with_resonance': all(abs(r['resonant_dc_gain_db'] - r['lp_dc_gain_db']) < .1 for r in cases),
          'common_mode_settles': all(r['common_mode_settled_ripple_v'] < .005 for r in cases),
          'common_mode_near_ref': all(abs(r['dc_common_mode_v'] - 2.5) < .1 for r in cases + corners),
          'lp_thd_below_0p5pct': all(r['thd_pct_lp_f3_half'] < .5 and r['thd_pct_lp_f3'] < .5 for r in cases),
          'dc_offset_below_5mv': all(abs(r['lp_dc_offset_v']) < .005 for r in cases)}
summary = dict(full_scale_f3db_hz=[min(full), max(full)], resonant_peak_db=[min(peaks), max(peaks)])
print(json.dumps(summary))
(RESULTS/'filter_results.json').write_text(json.dumps({'success': all(checks.values()), 'checks': checks, 'pvt_summary': summary,
    'scope': 'Small-signal AC, 20 Hz-20 kHz LP output noise, 0.6 V-peak THD and a common-mode step at three cutoff '
             'currents (TT/27 C); full-scale cutoff and resonance over TT/FF/SS/FS/SF, 0/70 C, 4.75/5.25 V. Ideal bias '
             'currents; no mismatch/PEX.', 'cases': cases, 'pvt': corners}, indent=2) + '\n')
if not all(checks.values()):
    raise SystemExit(f'filter checks failed: {checks}')
