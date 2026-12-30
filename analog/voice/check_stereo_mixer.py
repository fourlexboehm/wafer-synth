#!/usr/bin/env python3
"""Check count-dependent mixer connectivity and DC pan gains in SPICE.

Each case is measured against the all-at-reference output, so amplifier offset
(multiplied by the noise gain) is reported separately from the pan gains."""
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'voice'
RESULTS.mkdir(parents=True, exist_ok=True)
import json,re,subprocess,tempfile
from build_stereo_mixer import mixer
HERE=Path(__file__).resolve().parent;models=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD/libs.tech/ngspice';results=[]
for voices in [1,4,6,8]:
 zero=None
 for stimulus in ['zero','all','voice0']:
  with tempfile.TemporaryDirectory(prefix='wafer-mixer-') as directory:
   work=Path(directory);(work/'mixer.spice').write_text(mixer(voices))
   inputs=[2.6 if stimulus=='all' or (stimulus=='voice0' and i==0) else 2.5 for i in range(voices)]
   voltages='\n'.join(f'V{i} v{i} 0 {v}' for i,v in enumerate(inputs))
   deck=f'''* Generated voice-count mixer DC pan check, ideal reference/bias fixtures
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.include "{HERE/'voice_resistors.spice'}"
.include "{HERE/'ota_voice_amp.spice'}"
.include mixer.spice
.param sw_stat_global=0 sw_stat_mismatch=0
.options klu reltol=1e-6
.temp 27
Vdd vdd 0 5
Vref ref 0 2.5
Ibuf vdd ibuf 100u
{voltages}
Xmix {' '.join(f'v{i}' for i in range(voices))} left right ibuf ref vdd 0 voice_stereo_mixer
Rleft left ref 100k
Rright right ref 100k
.op
.control
run
print v(left) v(right)
quit
.endc
.end
'''
   (work/'test.cir').write_text(deck);proc=subprocess.run(['ngspice','-b','test.cir'],cwd=work,capture_output=True,text=True);log=proc.stdout+proc.stderr
   measured=[float(re.search(r'v\('+net+r'\)\s*=\s*([\deE.+-]+)',log).group(1)) for net in ['left','right']]
   if stimulus=='zero':
    zero=measured;offset=max(abs(v-2.5) for v in measured)
    results.append({'voices':voices,'stimulus':stimulus,'measured_v':measured,'offset_v':offset,'passed':not proc.returncode and offset<.03})
    continue
   expected=[]
   for channel in [0,1]:
    gains=[3 if i%2==channel else 1.5 for i in range(voices)]
    expected.append(-sum((v-2.5)*g for v,g in zip(inputs,gains)))
   deviation=[v-z for v,z in zip(measured,zero)]
   errors=[abs(d-e) for d,e in zip(deviation,expected)]
   passed=not proc.returncode and all(err<.01*abs(e)+.001 for err,e in zip(errors,expected))
   results.append({'voices':voices,'stimulus':stimulus,'expected_deviation_v':expected,'measured_deviation_v':deviation,'max_error_v':max(errors),'passed':passed})
report={'success':all(r['passed'] for r in results),'scope':'Nominal DC mixer checks only: generated input count, inverting 3/1.5 pan gains and amplifier offset. No complete N-voice audio render, noise/distortion or shared-reference-load qualification.','results':results}
(RESULTS/'stereo_mixer_count_results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not report['success']:raise SystemExit('Mixer checks failed')
