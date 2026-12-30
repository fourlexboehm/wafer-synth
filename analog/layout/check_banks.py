#!/usr/bin/env python3
"""Extracted bank switching/compliance fixtures; no full DAC accuracy claim."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,subprocess,json,math
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'banks');a=p.parse_args();out=a.output.resolve();models=a.pdk.resolve()/'libs.tech/ngspice'
metadata=json.loads((out/'checks.json').read_text());results=[]
for kind in ('n','p'):
 for size in (1,16,128):
  name=f'bank_{kind}_{size}';model='nfet_06v0' if kind=='n' else 'pfet_06v0';width=4 if kind=='n' else 8
  initial,final,body=(0,5,0) if kind=='n' else (5,0,5)
  deck=out/(name+'_test.cir');deck.write_text(f'''* Physical parallel bank switching, 5 V ideal driver, nominal corner
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.include "{out/(name+'_cap.spice')}"
.param sw_stat_global=0 sw_stat_mismatch=0
.temp 27
.options klu method=gear maxord=2 reltol=1e-6 abstol=1e-13
Vref ref 0 2.5
Vbody body 0 {body}
Vgate gate 0 PULSE({initial} {final} 1u 10n 10n 2u 100u)
Xoriginal ref gate out0 body {model} w={width}u l=.7u m={size}
Xextracted ref gate out1 body {name}
Rload0 out0 0 100k
Rload1 out1 0 100k
Cload0 out0 0 20p
Cload1 out1 0 20p
.tran 1n 26u 0 1n
.control
run
linearize v(out0) v(out1)
set wr_singlescale
set wr_vecnames
set numdgt=12
wrdata {name}_transient.txt v(out0) v(out1)
quit
.endc
.end
''')
  proc=subprocess.run(['ngspice','-b',str(deck)],cwd=out,capture_output=True,text=True);log=proc.stdout+proc.stderr;(out/(name+'_test.log')).write_text(log)
  if proc.returncode or 'aborted' in log or 'Error' in log:raise SystemExit(log)
  rows=[list(map(float,line.split())) for line in (out/(name+'_transient.txt')).read_text().splitlines()[1:]]
  assert rows[-1][0]>25.999e-6 and all(math.isfinite(v) for r in rows for v in r)
  highrows=[r for r in rows if 2.8e-6<r[0]<2.9e-6];high=sum(r[2] for r in highrows)/len(highrows)
  lowrows=[r for r in rows if 25.5e-6<r[0]<25.9e-6];low=sum(r[2] for r in lowrows)/len(lowrows)
  band=2.5/8192
  def settle(edge,end,target):
   bad=[r[0]-edge+1e-9 for r in rows if edge<=r[0]<end and abs(r[2]-target)>band]
   return max(bad,default=0)
  on=settle(1e-6,2.9e-6,high);off=settle(3.01e-6,25.9e-6,0)
  high_delta=max(abs(r[1]-r[2]) for r in highrows)
  passed=2.3<high<2.51 and abs(low)<band and on<1.5e-6 and off<22e-6 and high_delta<1e-5 and min(r[2] for r in rows)>-.2 and max(r[2] for r in rows)<2.7
  results.append({'bank':name,'multiplicity':size,'kind':kind,'high_steady_v':high,'low_steady_v':low,'effective_loaded_on_resistance_ohm':100000*(2.5/high-1),'on_settling_ns':on*1e9,'passive_off_discharge_ns':off*1e9,'max_transient_extracted_vs_schematic_v':max(abs(r[1]-r[2]) for r in rows),'steady_extracted_vs_schematic_v':high_delta,'passed':passed})
for kind in ('n','p'):
 group=[r for r in results if r['kind']==kind]
 assert all(group[i]['effective_loaded_on_resistance_ohm']>group[i+1]['effective_loaded_on_resistance_ohm'] for i in range(2))
report={'success':all(r['passed'] for r in results),'conditions':{'supply_v':5,'switched_reference_v':2.5,'load_ohm':100000,'load_pf':20,'temperature_c':27,'gate_transition_ns':10,'step_ns':1,'settling_band_v':band},'scope':'Individual NMOS/PMOS bank fixtures at nominal corner. Ideal independent gate drivers. Extracted junction/coupling capacitance, no interconnect resistance or mismatch. Off-state discharge is passive through 100k/20p (nominal 2us RC), not an actively driven selector fall time. Loaded settling only; full selector complement/carry glitches and DAC accuracy not verified.','results':results}
(out/'electrical_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not report['success']:raise SystemExit('Bank transient checks failed')
