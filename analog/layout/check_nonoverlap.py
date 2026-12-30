#!/usr/bin/env python3
"""RTL-controlled extracted selector against legacy overlap with finite reference R/C."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,subprocess,math
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=ROOT/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'selectors_bbm');p.add_argument('--reuse-transients',action='store_true');a=p.parse_args();out=a.output.resolve();models=a.pdk.resolve()/'libs.tech/ngspice'
subprocess.run(['iverilog','-g2012','-s','dac_nonoverlap_tb','-o',str(out/'nonoverlap.vvp'),str(ROOT/'src/dac_nonoverlap.sv'),str(ROOT/'tb/dac_nonoverlap_tb.sv')],check=True)
run=subprocess.run(['vvp',str(out/'nonoverlap.vvp'),'+trace='+str(out/'rtl_controls.txt')],check=True,capture_output=True,text=True);(out/'rtl.log').write_text(run.stdout+run.stderr)
assert 'PASS' in run.stdout
trace=[(int(t)*1e-12,int(h),int(l)) for t,h,l in (line.split() for line in (out/'rtl_controls.txt').read_text().splitlines())]
assert all(not(h and l) for _,h,l in trace)
def pwl(index,invert=False):
 points=[(0,5 if invert else 0)];previous=points[0][1]
 for record in trace:
  if record[0]>35e-6:break
  value=5*((1-record[index]) if invert else record[index])
  if value!=previous:points += [(record[0],previous),(record[0]+10e-9,value)];previous=value
 return ' '.join(f'{t:.12g} {v}' for t,v in points)
results=[]
for size in [1,16,128]:
 stem=f'bbm_{size}';name=f'dac_selector_bbm_{size}';legacy=f'dac_selector_{size}'
 deck=out/(stem+'.cir');previous_deck=deck.read_text() if deck.exists() else None;deck.write_text(f'''* Actual RTL replay; extracted MOS selectors, finite hypothetical reference impedance
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.include "{out/(name+'_cap.spice')}"
.include "{BUILD/'selectors'/(legacy+'_cap.spice')}"
.param sw_stat_global=0 sw_stat_mismatch=0
.options klu method=gear maxord=2 reltol=1e-6 abstol=1e-13
.temp 27
Vdd vdd 0 5
Vsource0 source0 0 2.5
Vsource1 source1 0 2.5
Rref0 source0 ref0 10
Rref1 source1 ref1 10
Cref0 ref0 0 100p
Cref1 ref1 0 100p
Vhi hi 0 PWL({pwl(1)})
Vhin hin 0 PWL({pwl(1,True)})
Vlo lo 0 PWL({pwl(2)})
Vlon lon 0 PWL({pwl(2,True)})
Vbit bit 0 PULSE(0 5 5.05u 10n 10n 15u 100u)
Vbitn bitn 0 PULSE(5 0 5.07u 10n 10n 15u 100u)
Xbbm hi hin lo lon output0 ref0 vdd 0 {name}
Xold bit bitn output1 ref1 vdd 0 {legacy}
Cload0 output0 0 20p
Cload1 output1 0 20p
Rload0 output0 0 100k
Rload1 output1 0 100k
.tran 1n 35u 0 1n
.control
run
linearize v(output0) v(output1) v(ref0) v(ref1) i(Vsource0) i(Vsource1)
set wr_singlescale
set wr_vecnames
set numdgt=12
wrdata {stem}.txt v(output0) v(output1) v(ref0) v(ref1) i(Vsource0) i(Vsource1)
quit
.endc
.end
''')
 if a.reuse_transients:
  assert previous_deck==deck.read_text(),'Cannot reuse changed deck'
  log=(out/(stem+'.log')).read_text()
 else:
  proc=subprocess.run(['ngspice','-b',str(deck)],cwd=out,capture_output=True,text=True);log=proc.stdout+proc.stderr;(out/(stem+'.log')).write_text(log)
  if proc.returncode:raise SystemExit(log)
 if 'aborted' in log or 'Error' in log:raise SystemExit(log)
 rows=[list(map(float,line.split())) for line in (out/(stem+'.txt')).read_text().splitlines()[1:]]
 assert rows[-1][0]>34.99e-6 and all(math.isfinite(v) for r in rows for v in r)
 high=sum(r[1] for r in rows if 18e-6<r[0]<19e-6)/sum(18e-6<r[0]<19e-6 for r in rows)
 low=sum(r[1] for r in rows if 33e-6<r[0]<34e-6)/sum(33e-6<r[0]<34e-6 for r in rows)
 def settle(edge,end,target):return max([r[0]-edge+1e-9 for r in rows if edge<=r[0]<end and abs(r[1]-target)>2.5/8192],default=0)
 rising=settle(5.05e-6,19e-6,high);falling=settle(20.05e-6,34e-6,low)
 edges=[r for r in rows if 5e-6<=r[0]<6e-6 or 20e-6<=r[0]<21e-6]
 peak0=max(abs(r[5]) for r in edges);peak1=max(abs(r[6]) for r in edges)
 drop0=2.5-min(r[3] for r in edges);drop1=2.5-min(r[4] for r in edges)
 passed=rising<10e-6 and falling<10e-6 and 2.3<high<2.51 and abs(low)<.001
 results.append({'multiplicity':size,'high_steady_v':high,'low_steady_v':low,'rise_settle_from_request_ns':rising*1e9,'fall_settle_from_request_ns':falling*1e9,'bbm_peak_reference_source_a':peak0,'legacy_peak_reference_source_a':peak1,'bbm_reference_droop_v':drop0,'legacy_reference_droop_v':drop1,'reference_peak_improved':peak0<peak1,'reference_droop_improved':drop0<drop1,'passed_functional_check':passed})
largest=results[-1];pulse_reduction=1-largest['bbm_peak_reference_source_a']/largest['legacy_peak_reference_source_a']
report={'success':all(r['passed_functional_check'] for r in results) and pulse_reduction>.75,'largest_selector_reference_pulse_reduction_fraction':pulse_reduction,'reference_drive_qualified':False,'conditions':{'dead_time_ns':200,'gate_edge_ns':10,'legacy_complement_skew_ns':20,'reference_series_ohm':10,'reference_shunt_pf':100,'output_load_pf':20,'output_load_ohm':100000,'temperature_c':27},'scope':'Actual configurable RTL control replay into extracted independent-enable selectors. Finite reference R/C is a hypothetical fixture, not a designed reference or driver. No interconnect resistance, mismatch/corners or full multi-bit DAC simulation. Not integrated into chip_top or existing audio renderer yet.','results':results}
(out/'nonoverlap_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not report['success']:raise SystemExit('Non-overlap checks failed')
