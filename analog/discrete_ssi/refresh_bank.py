#!/usr/bin/env python3
"""Simulate all 24 actual held-control nodes on one shared DAC bus.
Uses explicit settling/charge/leakage/coupling assumptions, not vendor models.
"""
import argparse
import bisect,hashlib,json,math,re,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--desktop', action='store_true')
desktop = parser.parse_args().desktop
PCB = ROOT/'pcb'/('discrete' if desktop else 'eurorack')
BUILD = ROOT/'build/discrete_ssi'/('desktop_refresh' if desktop else 'refresh_bank')
BUILD.mkdir(parents=True, exist_ok=True)
manifest_path=PCB/'component_manifest.json';manifest=json.loads(manifest_path.read_text())
def value(s):
 m=re.fullmatch(r'([\d.]+)([pnumkMR]?)',s.split()[0]);assert m,s
 return float(m[1])*{'':1,'R':1,'p':1e-12,'n':1e-9,'u':1e-6,'m':1e-3,'k':1e3,'M':1e6}[m[2]]
def component(a,b,prefix):
 xs=[x for x in manifest if x['ref'].startswith(prefix) and set(x['pins'].values())=={a,b}];assert len(xs)==1,(a,b)
 return value(xs[0]['val'])
entries=[]
for bank,muxref in enumerate(('U15','U18','U21')):
 mux=next(x for x in manifest if x['ref']==muxref);assert 'TMUX1108' in mux['val']
 for address,pin in enumerate(('4','5','6','7','12','11','10','9')):
  node=mux['pins'][pin];typ,voice=node[5:].rsplit('_',1)
  entries.append({'bank':bank,'address':address,'mux':muxref,'node':node,'type':typ,'voice':int(voice),'cap_f':component(node,'GND','C')})
assert len({x['node'] for x in entries})==24
rcharge=component('DAC_DRIVE','DAC_BUS','R')
gain=1+component('PITCH_CV_1','PITCH_FB_1','R')/component('PITCH_FB_1','GND','R')
pitch_indices=[i for i,x in enumerate(entries) if x['type']=='PITCH'];targets={i:[.1,.5,.9,1.3,1.7,2.4][entries[i]['voice']-1] for i in pitch_indices}
def pwl(points):
 assert all(b[0]>a[0] for a,b in zip(points,points[1:])),points
 return 'PWL('+ ' '.join(f'{t:.12g} {v:.12g}' for t,v in points)+')'
def quantize(v):return min(65535,max(0,round(v/2.5*65536)))*2.5/65536
cases=[
 {'name':'nominal','rate':2000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':0},
 {'name':'coupling_0p2pf','rate':2000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2},
 {'name':'coupling_1pf','rate':2000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':1},
 {'name':'refresh_1khz','rate':1000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2},
 {'name':'refresh_4khz','rate':4000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2},
 {'name':'note_jump_2khz','rate':2000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2,'note_jump':True},
 {'name':'note_jump_4khz','rate':4000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2,'note_jump':True},
 {'name':'slow_dac','rate':2000,'tau_us':1,'leak_na':1,'q_pc':-1,'coupling_pf':.2},
 {'name':'leak_charge_stress','rate':2000,'tau_us':.5,'leak_na':20,'q_pc':-20,'coupling_pf':1},
 {'name':'unsafe_dac_write_while_enabled','rate':2000,'tau_us':.5,'leak_na':1,'q_pc':-1,'coupling_pf':.2,'unsafe':True},
]
if desktop:
 baseline = next(c for c in cases if c['name']=='coupling_0p2pf')
 cases.insert(-1, dict(baseline, name='leakage_only_20na', leak_na=20))
 cases.insert(-1, dict(baseline, name='injection_only_20pc', q_pc=-20))
 for delay in (1, 2):
  cases.insert(-1, dict(next(c for c in cases if c['name']=='note_jump_2khz'),
                        name=f'late_write_{delay}us', delay_us=delay))
results=[]
for case in cases:
 frame=1/case['rate'];slot=frame/24;end=6*frame;guard=6e-6;close_before=0.833333333e-6
 def target(i,cycle):return 2.5-targets[i] if case.get('note_jump') and cycle%2 else targets[i]
 delay = case.get('delay_us', 0)
 if delay:
  guard = 7e-6
 command=[(0,0)];gates={i:[(0,0)] for i in range(24)};impulses={i:[(0,0)] for i in range(24)};last=0
 for cycle in range(6):
  for i,e in enumerate(entries):
   start=cycle*frame+i*slot
   desired=target(i,cycle) if i in targets else (2.5 if (i+cycle)%2 else 0)
   v=quantize(desired);update=start+(1.2+delay)*1e-6;ramp=max(20e-9,abs(v-last)/2e6)
   command.extend([(update,last),(update+ramp,v)]);last=v
   on=start+guard;off=start+slot-close_before
   gates[i].extend([(on,0),(on+1e-9,3.3),(off,3.3),(off+1e-9,0)])
   q=case['q_pc']*1e-12;amp=q/100e-9
   impulses[i].extend([(off+20e-9,0),(off+21e-9,amp),(off+120e-9,amp),(off+121e-9,0)])
  # The invalid case intentionally reselects pitch 1 while writing the next DAC
  # word, demonstrating why the disable/write/settle/address/enable order matters.
 if case.get('unsafe'):
  gates[0]=[(0,3.3),(end,3.3)]
 body=['* '+case['name'],f'Vcommand cmd 0 {pwl(command)}',f'Rsettle cmd settled 1k',f'Csettle settled 0 {case["tau_us"]*1e-9}',
       'Rbuffer settled bsmall 1k','Cbuffer bsmall 0 15.9p','Ebuffer drive 0 bsmall 0 1',f'Rcharge drive bus {rcharge}','Cbus bus 0 195p',
       '.model mux SW(Ron=4.5 Roff=1e15 Vt=1 Vh=.1)']
 for i,e in enumerate(entries):
  body += [f'Vgate{i} en{i} 0 {pwl(gates[i])}',f'S{i} bus h{i} en{i} 0 mux',f'C{i} h{i} 0 {e["cap_f"]*1.02} IC=0',f'Ileak{i} h{i} 0 {case["leak_na"]*1e-9}',f'Icharge{i} 0 h{i} {pwl(impulses[i])}']
  if case['coupling_pf']:body.append(f'Ccouple{i} bus h{i} {case["coupling_pf"]*1e-12}')
 trace=BUILD/(case['name']+'.dat');deck=BUILD/(case['name']+'.spice')
 commands=f'tran 100n {end:.12g} 0 100n uic\nwrdata {trace} '+' '.join(f'v(h{i})' for i in pitch_indices)
 deck.write_text('\n'.join(body)+'\n.control\nset noaskquit\nset numdgt=15\nset wr_singlescale\n'+commands+'\nquit\n.endc\n.end\n')
 p=subprocess.run(['ngspice','-b',str(deck)],capture_output=True,text=True,timeout=60)
 log=p.stdout+'\n'+p.stderr;(BUILD/(case['name']+'.log')).write_text(log)
 if p.returncode or 'Error:' in log or not trace.exists():raise RuntimeError(log[-2000:])
 records=[list(map(float,line.split())) for line in trace.read_text().splitlines()]
 assert all(len(x)==7 for x in records),len(records[0])
 times=[r[0] for r in records]
 def sample(t,j):
  k=bisect.bisect_left(times,t);a,b=records[k-1],records[k]
  return a[j+1]+(b[j+1]-a[j+1])*(t-a[0])/(b[0]-a[0])
 voices=[]
 for j,i in enumerate(pitch_indices):
  # Once a channel has acquired its target for the second time, evaluate its
  # held interval only; large startup/note-change acquisition ramps are separate.
  maximum=0;acquired=[];squared=0;weight=0;ratio_integral=0;min_error=math.inf;max_error=-math.inf
  for cycle in range(2,5):
   start=cycle*frame+i*slot;off=start+slot-close_before
   acquired.append((sample(off-100e-9,j)-target(i,cycle))*gain*1200)
   stop=(cycle+1)*frame+i*slot+guard
   a=bisect.bisect_left(times,off+200e-9);b=bisect.bisect_right(times,stop)
   for k in range(a,b-1):
    dt=times[k+1]-times[k];err=(records[k][j+1]-target(i,cycle))*gain*1200
    min_error=min(min_error,err);max_error=max(max_error,err);maximum=max(maximum,abs(err));squared+=err*err*dt;weight+=dt;ratio_integral+=2**(err/1200)*dt
  voices.append({'voice':entries[i]['voice'],'max_held_error_cents':maximum,'max_acquisition_error_cents':max(map(abs,acquired)),
                 'best_static_trim_residual_cents':(max_error-min_error)/2,'best_static_trim_offset_cents':(max_error+min_error)/2,'rms_held_error_cents':math.sqrt(squared/weight),'ideal_vco_average_error_cents':1200*math.log2(ratio_integral/weight)})
 worst=max(x['max_held_error_cents'] for x in voices)
 results.append({**case,'slot_us':slot*1e6,'acquisition_us':(slot-close_before-guard)*1e6,'voices':voices,'max_held_error_cents':worst,'within_one_cent_model_goal':worst<1,'within_one_cent_after_ideal_static_trim':max(v['best_static_trim_residual_cents'] for v in voices)<1})
 print(case['name'],f'{worst:.3f} cents',flush=True)
record={'manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),'entries':entries,'results':results,'dac_pitch_lsb_cents':gain*2.5/65536*1200,
 'resistor_slope_corner_cents_at_six_octaves':[( (1+(gain-1)*.999/1.001)/gain*.999/1.001-1)*7200,((1+(gain-1)*1.001/.999)/gain*1.001/.999-1)*7200],
 'proposed_schedule':{'full_bank_refresh_hz':2000,'slot_us':1e6/48000,'spi_clock_hz':20000000,'spi_frame_bits':24,'all_muxes_disabled_before_write':True,'acquire_start_us':6,'acquire_end_us':20,'release_before_next_slot_us':.833333,'audio_run_must_remain_low_until_all_channels_primed':True,'status':'Implemented by the initial SSI firmware; host-tested but untested on hardware'},
 'assumptions':{'dac':'Quantized 16-bit 2.5 V range; 24-bit SPI at 20 MHz, 2 V/us commanded ramp, 0.5/1 us first-order settling proxies. TI 5 us settling is typical under specified conditions, not a guaranteed full-scale bound.',
 'mux':'4.5 ohm Ron (published up to 85 C); 10nF C0G at +2% tolerance; 195pF common-bus capacitance proxy; selected channel ideal switch plus specified sensitivity assumptions.',
 'buffer':'Ideal follower plus 10 MHz single-pole proxy. Does not model actual capacitive-load stability/current limit, PSRR, offset, noise or thermal behavior.',
 'feedthrough':'Explicit assumed D-S coupling of 0, 0.2 or 1 pF. Published pin capacitances are not substituted for D-S coupling. Charge injection is explicit -1 or -20pC sensitivity.',
 'pitch':'2.4 gain from manifest and assumed calibrated 1 V/oct; ideal VCO integrates exponential control law. SSI2131 transistor nonlinearity/drift/startup not modeled.',
 'scope':'24 real capacitor values/topology; valid switch schedule and deliberate invalid schedule. Actual production refresh sequencing is tested separately by firmware_integration.py; this sensitivity suite uses a synthetic schedule.'},
 'sources':['https://www.ti.com/lit/ds/symlink/dac80501.pdf','https://www.ti.com/lit/ds/symlink/tmux1108.pdf','https://www.ti.com/lit/ds/symlink/opa2192.pdf']}
((BUILD if desktop else HERE)/'refresh_bank_results.json').write_text(json.dumps(record,indent=2)+'\n')
# These are regression checks on modeled protocol, not hardware qualification.
assert results[0]['within_one_cent_model_goal']
assert not results[-1]['within_one_cent_model_goal']
print('Saved 24-channel refresh outcomes; no hardware qualification claimed.')
