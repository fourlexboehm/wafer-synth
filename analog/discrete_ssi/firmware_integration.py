#!/usr/bin/env python3
"""Production MIDI/control/refresh code -> ngspice 24-channel hold network.
The SSI gain law is functional; this is not a complete physical synth model.
"""
import csv
from circuit import *

fixture = ROOT/'tb/ssi_integration_trace.cpp'
binary = BUILD/'ssi_integration_trace'
subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',str(fixture),'-o',str(binary)],check=True)
trace = subprocess.run([str(binary)],check=True,capture_output=True,text=True).stdout
(BUILD/'firmware_events.csv').write_text(trace)
commands=[(0,0.)]; gates=[[(0,0.)] for _ in range(24)]; expected_codes={}
for t,kind,slot,value in csv.reader(trace.splitlines()):
 t=int(t)*1e-6; slot=int(slot); value=int(value)
 if kind=='E':
  if t<=.025: expected_codes[slot]=value
  continue
 points=commands if kind=='D' else gates[slot]
 voltage=value*2.5/65536 if kind=='D' else value*3.3
 points.extend([(t,points[-1][1]),(t+1e-9,voltage)])
def pwl(points):
 assert all(b[0]>a[0] for a,b in zip(points,points[1:]))
 return 'PWL('+ ' '.join(f'{t:.12g} {v:.12g}' for t,v in points)+')'
body=[f'Vcommand command 0 {pwl(commands)}',
      'Rsettle command settled 1k','Csettle settled 0 500p',
      'Ebuffer drive 0 settled 0 1',
      f'Rcharge drive bus {R("DAC_DRIVE","DAC_BUS")}',
      'Cbus bus 0 195p','.model mux SW(Ron=4.5 Roff=1e15 Vt=1 Vh=.1)']
for slot in range(24):
 voice=slot//4+1; typ=('PITCH','CUTOFF','RES','AMP')[slot%4]
 node=f'HOLD_{typ}_{voice}'
 # Verify the fixture's ordering against the actual mux pin/net mapping.
 mux=next(x for x in manifest if x['ref']==('U15','U18','U21')[slot//8])
 pin=('4','5','6','7','12','11','10','9')[slot%8]
 assert mux['pins'][pin]==node,(slot,node,mux['pins'][pin])
 body += [f'Ven{slot} en{slot} 0 {pwl(gates[slot])}',
          f'S{slot} bus h{slot} en{slot} 0 mux',
          f'Ch{slot} h{slot} 0 {C(node,"GND")*1.02} IC=0',
          f'Il{slot} h{slot} 0 1n']
 if slot%4==3:
  gain=1+R(f'AMP_CV_{voice}',f'AMP_FB_{voice}')/R(f'AMP_FB_{voice}','GND')
  body += [f'Bgain{voice} gain{voice} 0 V=exp(-v(h{slot})*{gain}*ln(10)/(.033*20))']
measure=[]
for v in range(1,7):
 for label,t in [('on',.025),('released',.095)]:
  measure.append(f'meas tran gain{v}_{label} FIND v(gain{v}) AT={t}')
data=simulate('firmware_hold_integration','\n'.join(body),
              'tran 1u 100m 0 1u uic\n'+'\n'.join(measure))
checks=[]
for v in range(1,7):
 expected=10**(-(expected_codes[4*(v-1)+3]*2.5/65536)*1.32/(.033*20))
 checks += [{'test':f'voice {v} MIDI attack/hold gain','actual':data[f'gain{v}_on'],
             'expected_from_firmware_code':expected,'pass':abs(data[f'gain{v}_on']/expected-1)<.005},
            {'test':f'voice {v} MIDI note-off release gain','actual':data[f'gain{v}_released'],
             'pass':data[f'gain{v}_released']<2e-5}]
# Actual master mute divider includes TWO nominal 10k SSI2164 control loads.
# Use a DC sweep measurement so the output is parsed consistently by ngspice.
mute=simulate('loaded_master_mute',
 f'Vrail rail 0 5\nRup rail mute {R("+5V_A","MASTER_MUTE_CV")}\n'
 f'Rdown mute 0 {R("MASTER_MUTE_CV","GND")}\nRvcL mute 0 10k\nRvcR mute 0 10k',
 'dc Vrail 4.9 5.1 .01\nmeas dc mute_v FIND v(mute) AT=5')['mute_v']
checks.append({'test':'loaded startup mute reaches nominal 100 dB control voltage',
               'voltage_v':mute,'typical_attenuation_db':mute/.033,'pass':mute>=3.3})
result={'manifest_sha256':hashlib.sha256((PCB/'component_manifest.json').read_bytes()).hexdigest(),
        'fixture_sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),
        'firmware_source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [ROOT/'mcu/ssi_rp2354/engine.h',ROOT/'mcu/ssi_rp2354/refresh_protocol.h',
                                           ROOT/'mcu/shared/midi_stream.h',ROOT/'mcu/shared/voice_allocator.h',
                                           ROOT/'mcu/shared/patch_defaults.h']},
        'scope':'Actual production parser, allocator, envelopes, DAC packet and refresh_slot code; ngspice actual 24 hold capacitors and charge resistor. Synthetic calibration, 2us SPI, ideal buffer, assumed 0.5us DAC settling, 4.5 ohm mux Ron, 1nA leakage, 195pF bus and nominal SSI gain/10k control impedance. Excludes charge injection/coupling (separate sensitivity suite), hardware drivers, USB/UART transport, oscillator/filter audio internals, noise and temperature.',
        'checks':checks,'passed':sum(x['pass'] for x in checks),'failed':sum(not x['pass'] for x in checks)}
(HERE/'firmware_integration_results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
assert not result['failed'], 'Firmware/held-control integration checks failed'
