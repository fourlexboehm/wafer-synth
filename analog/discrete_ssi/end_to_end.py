#!/usr/bin/env python3
"""Manifest-linked SSI functional circuit checks; not hardware signoff."""
from circuit import *

results={'scope':'Manifest-linked external circuits plus functional SSI surrogate and ideal opamps. No vendor SSI model, MCU firmware, noise/THD/temperature/PEX/USB/power-converter validation.','manifest_sha256':hashlib.sha256((PCB/'component_manifest.json').read_bytes()).hexdigest(),'cases':[]}
# Input-level checks include PWM extremes. AC coupling can nearly double the
# positive peak for narrow pulses, so checking only a centered sine is insufficient.
for duty in (.05,.5,.95):
 body=f'''Vwave wave 0 PULSE(0 2.5 1u 100n 100n {duty/1000} 1m)
Cwave wave wave_ac {C('WAVE_OUT_1','WAVE_AC_1')}
Rbleed wave_ac 0 {R('WAVE_AC_1','GND')}
Rin wave_ac fin {R('WAVE_AC_1','FILTER_IN_1')}
Rshunt fin 0 {R('FILTER_IN_1','GND')}
Cfin fin 0 {C('FILTER_IN_1','GND')}
'''
 d=simulate('input_pwm_'+str(duty),body,'tran 500n 120m\n'+metrics({'fin':'fin'},'90m','120m'))
 results['cases'].append({'test':'PWM input peak','duty':duty,'peak_mv':1000*peak(d,'fin'),'pass':peak(d,'fin')<.05})
# Stress the real filter->VCA->mix->master->line network independently of
# any guessed filter gm. SSI2144 output current is the injection boundary.
for current in (100e-6,400e-6,520e-6):
 d=simulate('six_current_'+str(current),output_circuit([current]*6),'tran 2u 60m\n'+metrics({'voice':'va1','mix':'mixL','line':'lineL','out':'outL'}))
 peaks={k:peak(d,k) for k in ('voice','mix','line','out')}
 results['cases'].append({'test':'Six phase-aligned voice current stress','filter_current_peak_ua':current*1e6,'peaks_v':peaks,'pass':max(peaks.values())<8.0,'assumption':'Ideal linear opamps; 8 V peak is an engineering headroom budget at protected rack rails, not a guaranteed NE5532 swing.'})
# Check current-mode VCA and master attenuation law with a real external path.
for stage in ('voice','master'):
 for cv in (0,1.65,3.3):
  d=simulate(f'atten_{stage}_{cv}',output_circuit([100e-6]*6,cv if stage=='voice' else 0,cv if stage=='master' else 0),'tran 2u 60m\n'+metrics({'out':'outL'}))
  results['cases'].append({'test':'Functional VCA attenuation','stage':stage,'control_v':cv,'line_peak_v':peak(d,'out'),'model_attenuation_db':-cv/.033,'pass':abs(peak(d,'out')/(results['cases'][3]['peaks_v']['out']*10**(-cv/.033/20))-1)<.001,'scope':'Verifies the assumed -33 mV/dB law in the circuit; does not measure SSI2164 mute leakage or feedthrough.'})
# Full functional audio path: wave -> actual input coupling -> four identical
# buffered RC poles with feedback -> parameterized limited output current ->
# actual VCA/mixer/line network. Neither gm nor absolute pole frequency is a
# measured SSI value. Sweep gm over a deliberate range instead of inventing one.
for wave in ('tri','saw','pulse'):
 for fc,q in ((200,0),(2000,0),(20000,0),(2000,3.5)):
  def filt(v,gm):
   hz=[130.8128,164.8138,195.9977,261.6256,329.6276,391.9954][v-1]
   t=1/hz
   if wave=='tri':source=f'PULSE(0 2.5 0 {t/2-1e-7} {t/2-1e-7} 100n {t})'
   elif wave=='saw':source=f'PULSE(0 2.5 0 {t-2e-7} 100n 100n {t})'
   else:source=f'PULSE(0 2.5 0 100n 100n {t/2-1e-7} {t})'
   l=[f'Vw{v} w{v} 0 {source}',f'Cw{v} w{v} wa{v} {C(f"WAVE_OUT_{v}",f"WAVE_AC_{v}")}',f'Rwb{v} wa{v} 0 {R(f"WAVE_AC_{v}","GND")}',f'Rwi{v} wa{v} fin{v} {R(f"WAVE_AC_{v}",f"FILTER_IN_{v}")}',f'Rwg{v} fin{v} 0 {R(f"FILTER_IN_{v}","GND")}',f'Cwg{v} fin{v} 0 {C(f"FILTER_IN_{v}","GND")}',f'Bfb{v} drive{v} 0 V=0.05*tanh((v(fin{v})-{q}*v(p{v}4))/0.05)']
   for n in range(1,5):
    src=f'drive{v}' if n==1 else f'p{v}{n-1}'
    l += [f'Epole{v}{n} b{v}{n} 0 {src} 0 1',f'Rpole{v}{n} b{v}{n} p{v}{n} 1k',f'Cpole{v}{n} p{v}{n} 0 {1/(2*math.pi*fc*1000)}']
   l += [f'Bfo{v} 0 fo{v} I=520u*tanh({gm}*v(p{v}4)/520u)']
   return l
  for gm in (.002,.02):
   name=f'functional_{wave}_{fc}_{q}_{gm}'.replace('.','p')
   d=simulate(name,output_circuit([gm]*6,filter_body=filt),'tran 2u 100m\n'+metrics({'voice':'va1','line':'lineL','out':'outL'},'60m','100m'))
   peaks={k:peak(d,k) for k in ('voice','line','out')}
   results['cases'].append({'test':'Functional six-voice audio path','waveform':wave,'pole_hz_assumed':fc,'feedback_assumed':q,'output_gm_assumed_s':gm,'peaks_v':peaks,'pass':max(peaks.values())<8,'scope':'Four-pole surrogate, assumed saturation/feedback/gm; not SSI frequency, distortion, noise or timbre evidence.'})
# One representative hold node with the actual shared 100R charge path, 10nF
# hold cap and pitch gain. A 15us acquisition in a 20.833us slot allows a
# 24-channel 2kHz scheduler. Switch Ron is a typical model assumption.
pitch_gain=1+R('PITCH_CV_1','PITCH_FB_1')/R('PITCH_FB_1','GND')
for leakage in (1e-9,4e-9,20e-9):
 for charge in (-20e-12,-1e-12,0,1e-12,20e-12):
  # Charge impulse is injected after opening the mux: pulse area is charge.
  body=f'''Vdac dac 0 2.5
Rcharge dac bus {R('DAC_DRIVE','DAC_BUS')}
Ssel bus hold en 0 sw
.model sw SW(Ron=2.5 Roff=1e15 Vt=1 Vh=0.1)
Ven en 0 PULSE(0 3.3 5u 1n 1n 15u 500u)
Chold hold 0 {C('HOLD_PITCH_1','GND')} IC=0
Ileak hold 0 {leakage}
Icharge 0 hold PULSE(0 {charge/100e-9} 20.1u 1n 1n 99n 500u)
Epitch pitch 0 hold 0 {pitch_gain}
'''
  commands='tran 100n 499u uic\nmeas tran acquired FIND v(hold) AT=19.9u\nmeas tran held FIND v(hold) AT=499u'
  trace=BUILD/f'hold_{leakage}_{charge}.dat'
  d=simulate(f'hold_{leakage}_{charge}',body,commands+f'\nwrdata {trace} v(hold)')
  points=[tuple(map(float,line.split())) for line in trace.read_text().splitlines()]
  def at(t):
   for (a,x),(b,y) in zip(points,points[1:]):
    if a<=t<=b:return x+(y-x)*(t-a)/(b-a)
   raise ValueError(t)
  d['acquired']=at(19.9e-6);d['held']=at(499e-6)
  err=(d['held']-2.5)*pitch_gain*1200
  results['cases'].append({'test':'Hold sensitivity','leakage_assumed_na':leakage*1e9,'charge_assumed_pc':charge*1e12,'acquisition_error_uv':(d['acquired']-2.5)*1e6,'pitch_error_cents':err,'pass':abs(err)<1,'scope':'Sensitivity scenarios, not guaranteed component limits; includes modeled charge/leakage and pitch buffer gain but excludes DAC settling/offset/noise, opamp dynamics, PCB leakage and charge-injection dependence on other channels.'})
# Tolerance corners for input drive and broadened cutoff (independent equations).
ri=R('WAVE_AC_1','FILTER_IN_1');rg=R('FILTER_IN_1','GND')
results['input_peak_corner_mv']=1000*2.51/2*(rg*1.01)/(ri*.99+rg*1.01)
rc=R('CUTOFF_INV_1','FREQ_IN_1');rr=R('VREF_2V5','FREQ_IN_1');rb=R('FREQ_IN_1','GND')
lo=(2.5/rr-5/rc)/(1/rr+1/rc+1/rb);hi=(2.5/rr)/(1/rr+1/rc+1/rb)
results['cutoff_nominal_endpoints_mv']=[lo*1000,hi*1000]
results['cutoff_span_octaves_at_19mv']=(hi-lo)/.019
results['summary']={'cases':len(results['cases']),'checks_failed':sum(not x['pass'] for x in results['cases']),'meaning':'Failed hold sensitivity cases are unresolved physical limits, not a claim that all other hardware has passed.'}
(HERE/'end_to_end_results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results['summary']))
for x in results['cases']:
 if not x['pass']:print('UNRESOLVED',x)
