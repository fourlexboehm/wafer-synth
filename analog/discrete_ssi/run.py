#!/usr/bin/env python3
"""Run current PCB external-network SPICE checks; SSI internals are not modeled."""
import hashlib, json, math, re, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
BUILD=HERE.parents[1]/'build'/'discrete_ssi'
BUILD.mkdir(parents=True,exist_ok=True)
template=(HERE/'external_voice.spice').read_text()
manifest_path=HERE.parents[1]/'pcb/eurorack/component_manifest.json'
manifest=json.loads(manifest_path.read_text())
for a,b,value in [('WAVE_AC_1','FILTER_IN_1','12k'),('CUTOFF_INV_1','FREQ_IN_1','24.9k'),('VREF_2V5','FREQ_IN_1','24.9k')]:
 parts=[x for x in manifest if x['ref'].startswith('R') and set(x['pins'].values())=={a,b}]
 assert len(parts)==1 and parts[0]['val'].split()[0]==value, 'Deck needs synchronizing with current board'

rows=[]
for cv in (0.0,0.625,1.25,1.875,2.5):
 stem=f'cv_{cv:.3f}'.replace('.','p')
 deck=BUILD/(stem+'.spice');ac=BUILD/(stem+'-ac.dat');tran=BUILD/(stem+'-tran.dat')
 deck.write_text(template.replace('.param CV=1.25',f'.param CV={cv}').replace('__AC_FILE__',str(ac)).replace('__TRAN_FILE__',str(tran)))
 proc=subprocess.run(['ngspice','-b',str(deck)],capture_output=True,text=True,timeout=30)
 log=proc.stdout+'\n'+proc.stderr
 (BUILD/(stem+'.log')).write_text(log)
 if proc.returncode or not ac.exists() or not tran.exists():raise RuntimeError(f'ngspice failed for {cv} V: {log[-2000:]}')
 def measure(key):
  m=re.search(r'^'+re.escape(key)+r'\s*=\s*([+-]?[0-9.]+(?:e[+-]?\d+)?)',log,re.I|re.M)
  if not m:raise RuntimeError(f'missing {key} in {stem} log')
  return float(m.group(1))
 freqs=[];db=[]
 for line in ac.read_text().splitlines():
  x=line.split()
  if len(x)>=2:freqs.append(float(x[0]));db.append(float(x[1]))
 # The absolute input amplitude is 1.25 V from SSI2131; determine the
 # physical attenuation of the PCB network at 1 kHz.
 idx=min(range(len(freqs)),key=lambda k:abs(freqs[k]-1000))
 ratio=10**(db[idx]/20)
 samples=[]
 for line in tran.read_text().splitlines():
  x=line.split()
  if len(x)>=2 and float(x[0])>=15e-3:samples.append(float(x[1]))
 row={'cutoff_cv_v':cv,'ssi2144_freq_pin_mv':measure('v(freq)')*1000,
      'cutoff_opamp_output_v':measure('v(cut_inv)'),
      'ssi2144_q_pin_current_ua':measure('i(v_q)')*1e6,
      'ssi2144_input_peak_mv_at_1khz':ratio*1000,
      'ssi2144_input_peak_mv_transient':(max(samples)-min(samples))*500,
      'signal_attenuation_db_at_1khz':db[idx]-20*math.log10(1.25)}
 rows.append(row)
assert all(-120<r['ssi2144_freq_pin_mv']<150 for r in rows)
assert max(r['ssi2144_input_peak_mv_at_1khz'] for r in rows)<50
result={'manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),'model':'Actual external R/C network from generate.py; ideal SSI pin interfaces and ideal NE5532 closed-loop gain. No SSI internal transistor/behavioral macro model.',
        'assumptions':{'ssi2131_output':'0–2.5 V, 1 kHz sine surrogate; actual triangle/saw/pulse not modeled','control_dac_range_v':[0,2.5],'ssi2144_q_pin':'ideal virtual ground','ssi2144_input_pin':'infinite impedance nominal proxy','ideal_opamp':'-2 cutoff summer'},
        'results':rows,'sources':['https://www.soundsemiconductor.com/downloads/ssi2131datasheet.pdf','https://www.soundsemiconductor.com/downloads/ssi2144datasheet.pdf','https://www.soundsemiconductor.com/downloads/ssi2164datasheet.pdf']}
(HERE/'external_voice_results.json').write_text(json.dumps(result,indent=2)+'\n')
for r in rows:print(f"CV={r['cutoff_cv_v']:.3f}V  filter ctrl={r['ssi2144_freq_pin_mv']:+.2f}mV  Q current={r['ssi2144_q_pin_current_ua']:.1f}uA  signal={r['ssi2144_input_peak_mv_at_1khz']:.2f}mVpk")
