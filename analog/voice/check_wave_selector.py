"""Characterize transistor waveform selector using ideal triangle/phase fixtures."""
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'voice'
RESULTS.mkdir(parents=True, exist_ok=True)
import json,re,subprocess,tempfile
HERE=Path(__file__).resolve().parent
models=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD/libs.tech/ngspice'
results=[]
expected=[(2.35,2.65),(2.35,2.65),(3.25,1.75),(2.5,2.5)]
for mode,name in enumerate(['triangle','saw','pulse','mute']):
 with tempfile.TemporaryDirectory(prefix='wafer-wave-check-') as directory:
  work=Path(directory)
  sources='\n'.join(f'Vw{i} w{i} 0 {5*(i==mode)}\nVwn{i} wn{i} 0 {5*(i!=mode)}' for i in range(4))
  deck=f'''* GF180 waveform-selector characterization, ideal test inputs only
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.include "{HERE/'voice_resistors.spice'}"
.include "{HERE/'ota_voice_buffer.spice'}"
.include "{HERE/'ota_voice_amp.spice'}"
.include "{HERE/'wave_selector.spice'}"
.param sw_stat_global=0 sw_stat_mismatch=0
.options klu method=gear reltol=1e-5 abstol=1e-12
Vdd vdd 0 5
Vref ref 0 2.5
Vtri tri 0 PWL(0 1.75 5m 3.25 10m 1.75)
Vq q 0 PWL(0 5 5m 5 5.0001m 0 10m 0)
Ibuf vdd ibuf 72u
{sources}
Xwave tri q wave ref ibuf vdd 0 {' '.join(f'w{i} wn{i}' for i in range(4))} voice_wave_selector
.tran 4u 10m
.meas tran rise_sample FIND v(wave) AT=2m
.meas tran fall_sample FIND v(wave) AT=7m
.meas tran output_pp PP v(wave) FROM=1m TO=9m
.control
run
quit
.endc
.end
'''
  (work/'test.spice').write_text(deck)
  run=subprocess.run(['ngspice','-b','test.spice'],cwd=work,capture_output=True,text=True)
  log=run.stdout+run.stderr
  if run.returncode or 'aborted' in log:raise RuntimeError(log[-3000:])
  row={'waveform':name,'expected_samples_v':expected[mode]}
  for key in ['rise_sample','fall_sample','output_pp']:
   match=re.search(rf'^{key}\s*=\s*([\deE.+-]+)',log,re.M)
   if not match:raise RuntimeError(log[-3000:])
   row[key]=float(match[1])
  row['max_sample_error_v']=max(abs(row[k]-target) for k,target in zip(['rise_sample','fall_sample'],expected[mode]))
  if row['max_sample_error_v']>.08 or (mode==3 and row['output_pp']>.001):raise RuntimeError(row)
  results.append(row);print(json.dumps(row),flush=True)
(RESULTS/'wave_selector_results.json').write_text(json.dumps({'success':True,'scope':'Transistor selector, ideal input triangle/phase/bias/reference fixtures; no noise/mismatch/PEX, no THD qualification.','cases':results},indent=2)+'\n')
