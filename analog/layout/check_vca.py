#!/usr/bin/env python3
"""Nominal schematic/extracted VCA DC and audio-band AC comparison."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,re,subprocess,math
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'vca');a=p.parse_args();out=a.output.resolve();models=a.pdk.resolve()/'libs.tech/ngspice'
ref=(HERE.parent/'voice/voice_vca.spice').read_text().replace('voice_vca','voice_vca_ref')
header=f'''* Schematic vs routed VCA, nominal ideal-bias/load fixtures
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
{ref}
.include "{out/'voice_vca_cap.spice'}"
.param sw_stat_global=0 sw_stat_mismatch=0
.temp 27
.options klu reltol=1e-7 abstol=1e-13
Vdd vdd 0 5
Vref ref 0 2.5
Vin scaled 0 DC 2.5 AC .001
Iamp0 vdd bias0 40u
Iamp1 vdd bias1 40u
Xref scaled ref out0 bias0 ref vdd 0 voice_vca_ref
Xlayout scaled ref out1 bias1 ref vdd 0 voice_vca
Rload0 out0 ref 100k
Rload1 out1 ref 100k
'''
results={}
for kind,analysis,vectors in [('dc','.dc Vin 2.49 2.51 .001','v(out0) v(out1)'),('ac','.ac dec 20 20 20000','v(out0) v(out1)')]:
 deck=out/(kind+'.cir');deck.write_text(header+analysis+f'''\n.control
run
set wr_singlescale
set wr_vecnames
set numdgt=12
wrdata {kind}.txt {vectors}
quit
.endc
.end
''')
 proc=subprocess.run(['ngspice','-b',str(deck)],cwd=out,capture_output=True,text=True);log=proc.stdout+proc.stderr;(out/(kind+'.log')).write_text(log)
 if proc.returncode or 'aborted' in log or 'Error' in log:raise SystemExit(log)
 data=[list(map(float,l.split())) for l in (out/(kind+'.txt')).read_text().splitlines()[1:]]
 assert data and all(math.isfinite(v) for r in data for v in r)
 if kind=='dc':
  results['dc_max_output_difference_v']=max(abs(r[1]-r[2]) for r in data)
  results['dc_extracted_output_range_v']=[min(r[2] for r in data),max(r[2] for r in data)]
 else:
  gainerrs=[];phaseerrs=[]
  for r in data:
   original=complex(r[1],r[2]);layout=complex(r[3],r[4]);ratio=layout/original
   gainerrs.append(abs(20*math.log10(abs(ratio))));phaseerrs.append(abs(math.degrees(math.atan2(ratio.imag,ratio.real))))
  results['ac_max_gain_difference_db']=max(gainerrs);results['ac_max_phase_difference_degrees']=max(phaseerrs)
  near=min(data,key=lambda r:abs(r[0]-1000));results['near_1khz_frequency_hz']=near[0];results['near_1khz_extracted_gain_v_per_v']=abs(complex(near[3],near[4]))/.001
passed=results['dc_max_output_difference_v']<.01 and results['ac_max_gain_difference_db']<.5 and results['ac_max_phase_difference_degrees']<5
report={'success':passed,'conditions':{'temperature_c':27,'supply_v':5,'reference_v':2.5,'bias_per_vca_a':40e-6,'load_ohm':100000,'dc_input_range_v':[2.49,2.51],'ac_range_hz':[20,20000]},'scope':'Schematic vs capacitance/junction-extracted routed VCA prototype. DC and small-signal AC only; ideal biases/supplies, no interconnect resistance, corners, mismatch, large-signal THD/noise or whole-voice signoff.','results':results}
(out/'electrical_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not passed:raise SystemExit('VCA extracted comparison failed')
