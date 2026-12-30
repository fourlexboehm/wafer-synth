#!/usr/bin/env python3
"""Static physical coarse/fine pitch-current experiment; includes off branches."""
import argparse,json,math,subprocess,tempfile,hashlib
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--temperature',type=float,default=27);p.add_argument('--reset-fall-ns',type=float,default=100);p.add_argument('--ideal-current',action='store_true');p.add_argument('--clamped',action='store_true');p.add_argument('--step-factor',type=float,default=1);p.add_argument('--chgtol',type=float,default=1e-16);p.add_argument('--vco',action='store_true');p.add_argument('--gear',action='store_true');p.add_argument('--reference-rc',action='store_true');p.add_argument('--fine-code',type=int);p.add_argument('--octave',type=int);p.add_argument('--word',type=int);p.add_argument('--notes',nargs='+',type=int,default=[24,36,48,60,69,72,84,96,108,120]);p.add_argument('--output',type=Path,default=None);a=p.parse_args()
if (a.fine_code is None)!=(a.octave is None):p.error('fine-code and octave must be supplied together')
if a.fine_code is not None and (len(a.notes)!=1 or not 0<=a.fine_code<=4095 or not 0<=a.octave<=7):p.error('raw code requires one note, fine 0..4095 and octave 0..7')
if a.word is not None and (len(a.notes)!=1 or not 768<=a.word<=3840):p.error('word override requires one note and MIDI24..120 Q7.5')
if not math.isfinite(a.temperature):p.error('temperature must be finite')
if not math.isfinite(a.reset_fall_ns) or a.reset_fall_ns<=0:p.error('reset fall must be positive')
if not math.isfinite(a.step_factor) or a.step_factor<=0:p.error('step factor must be positive')
if not math.isfinite(a.chgtol) or a.chgtol<=0:p.error('chgtol must be positive')
current_netlist=HERE/('pitch_current_clamped.spice' if a.clamped else 'pitch_current.spice')
if not current_netlist.exists():p.error('missing current netlist; run build_pitch_current.py with matching variant')
output=a.output or RESULTS/('pitch_current_vco_results.json' if a.vco else 'pitch_current_results.json')
models=a.pdk.resolve()/'libs.tech/ngspice';result=[]
for note in a.notes:
 if not 24<=note<=120:p.error('notes must be 24..120')
 wanted=440*2**((note-69)/12);word=a.word if a.word is not None else note*32;octave=min(7,(word-768)//384);fine=min(4095,round((2**((word-768)/384-octave)-1)*4096))
 if a.fine_code is not None:octave=a.octave;fine=a.fine_code
 with tempfile.TemporaryDirectory(prefix='wafer-pitch-current-') as tmp:
  work=Path(tmp);sources='\n'.join(f'Vb{i} b{i} 0 {5*((fine>>i)&1)}\nVbn{i} bn{i} 0 {5*(1-((fine>>i)&1))}' for i in range(12))
  sources+='\n'+'\n'.join(f'Vo{i} o{i} 0 {5*(i==octave)}\nVon{i} on{i} 0 {5*(i!=octave)}' for i in range(8))
  vco='';analysis='op\nprint i(vcharge) i(vdischarge) v(vdac) v(xpitch.sum)'
  if a.vco:
   stop=max(10/wanted,.02);start=stop/2;step=min(1/wanted/1000,5e-7)*a.step_factor
   thresholds='Vlow low 0 1.75\nVhigh high 0 3.25'
   if a.reference_rc:thresholds='Vlow low_source 0 1.75\nVhigh high_source 0 3.25\nRlow low_source low 1k\nRhigh high_source high 1k\nClow low 0 1p\nChigh high 0 1p'
   vco_netlist=HERE.parent/'voice'/'voice_vco_observed.spice'
   vco=f'.include "{vco_netlist}"\n{thresholds}\nVrst rst 0 PWL(0 5 10u 5 {10e-6+a.reset_fall_ns*1e-9:.12g} 0)\nIcomp vdd ibcomp 1u\nXosc tri low high ibcomp icharge idischarge rst 0 vdd 0 q qb triangle_vco_observed'
   loads='Vcharge charge icharge 0\nVdischarge discharge idischarge 0'
   if a.ideal_current:loads=f'Vcharge charge 0 3.8\nVdischarge discharge 0 1.2\nIidealcharge icharge 0 {60e-12*wanted}\nIidealdischarge vdd idischarge {60e-12*wanted}'
   analysis+=f'\ntran {step:.12g} {stop:.12g}\nmeas tran period TRIG v(tri) VAL=2.5 RISE=1 TD={start} TARG v(tri) VAL=2.5 RISE=5 TD={start}\nmeas tran tri_pp PP v(tri) FROM={start} TO={stop}'
  else:loads='Vcharge charge 0 3.8\nVdischarge discharge 0 1.2'
  deck=f'''* Physical pitch DAC/current stage
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.include "{HERE/'fine_dac12.spice'}"
.include "{current_netlist}"
.temp {a.temperature}
.param sw_stat_global=0 sw_stat_mismatch=0 dac_taper=1 dac_switch_scale=128
.options chgtol={a.chgtol} reltol=1e-5 abstol=1e-15 vntol=1e-8 {'method=gear maxord=2' if a.gear else ''}
Vdd vdd 0 5
Vref ref 0 2.5
Iampbias ibias 0 10u
{sources}
{loads}
Xd vdac ref vdd 0 {' '.join(f'b{i} bn{i}' for i in range(12))} fine_dac12
Xpitch vdac charge discharge ibias ref vdd 0 {' '.join(f'o{i} on{i}' for i in range(8))} pitch_current
{vco}
.control
{analysis}
quit
.endc
.end
'''
  (work/'test.spice').write_text(deck);r=subprocess.run(['ngspice','-b','test.spice'],cwd=work,capture_output=True,text=True);log=r.stdout+r.stderr
  if r.returncode or 'simulation(s) aborted' in log:
   failure=dict(success=False,temperature_c=a.temperature,ideal_oscillator_current=a.ideal_current,reset_fall_ns=a.reset_fall_ns,note=note,input_word=word,octave=octave,fine=fine,clamped=a.clamped,chgtol=a.chgtol,step_factor=a.step_factor,integration_method='gear2' if a.gear else 'trapezoidal',error_tail=log[-5000:],completed_cases=result,netlist_sha256=hashlib.sha256(current_netlist.read_bytes()).hexdigest())
   output.write_text(json.dumps(failure,indent=2)+'\n')
   raise SystemExit('FAIL: transient incomplete; diagnostic saved to '+str(output))
  import re
  def value(key):
   m=re.search(re.escape(key)+r'\s*=\s*([\deE.+-]+)',log)
   if not m:raise RuntimeError(log[-5000:])
   return float(m[1])
  charge=-value('i(vcharge)');discharge=value('i(vdischarge)')
  row=dict(note=note,input_word=word,octave=octave,fine=fine,desired_hz=wanted,charge_a=charge,discharge_a=discharge,ideal_needed_a=60e-12*wanted,dac_v=value('v(vdac)'),summed_v=value('v(xpitch.sum)'))
  if a.vco:row.update(frequency_hz=4/value('period'),triangle_pp_v=value('tri_pp'));row['raw_pitch_error_cents']=1200*math.log2(row['frequency_hz']/wanted)
  result.append(row);print(json.dumps(row),flush=True)
report=dict(success=True,temperature_c=a.temperature,ideal_oscillator_current=a.ideal_current,reset_fall_ns=a.reset_fall_ns,clamped=a.clamped,chgtol=a.chgtol,step_factor=a.step_factor,netlist_sha256=hashlib.sha256(current_netlist.read_bytes()).hexdigest(),note='Physical ladder/current regulator/cascode reduction/eight switched octave branches including inactive devices. Ideal supply/reference, amplifier bias, digital rails and threshold references; typical models at the reported temperature, no mismatch/noise/PEX, no calibrated tuning claim. Static one-hot/fine inputs mapped by host; on-chip pitch decoder not integrated.',reference_rc=a.reference_rc,integration_method='gear2' if a.gear else 'trapezoidal',vco=a.vco,cases=result)
output=a.output or RESULTS/('pitch_current_vco_results.json' if a.vco else 'pitch_current_results.json');output.write_text(json.dumps(report,indent=2)+'\n')
assert all(x['charge_a']>0 and x['discharge_a']>0 for x in result)
print('PASS: physical pitch-current experiment completed; inspect accuracy separately')
