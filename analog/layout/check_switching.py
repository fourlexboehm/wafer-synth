#!/usr/bin/env python3
"""Nominal switched-cell settling/feedthrough with geometry/capacitance extraction."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,subprocess,math,re
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path);p.add_argument('--selectors',action='store_true');a=p.parse_args();out=(a.output or BUILD/('selectors' if a.selectors else 'generated')).resolve();models=a.pdk.resolve()/'libs.tech/ngspice'
names=['dac_selector_1','dac_selector_16','dac_selector_128'] if a.selectors else ['dac_select_unit','dac_bit_slice']
refs=(out/'references.spice' if a.selectors else HERE/'cells.spice').read_text()
for name in re.findall(r'^\.subckt (\w+)',refs,re.M):refs=re.sub(r'\b'+name+r'\b',name+'_ref',refs)
results=[]
def settling(rows,index,edge,end,final):
 band=2.5/8192
 segment=[r for r in rows if edge<=r[0]<end]
 outside=[r[0] for r in segment if abs(r[index]-final)>band]
 return (max(outside)-edge+1e-9) if outside else 0
for name in names:
 for skew_ns in (0,20):
  stem=f'{name}_skew{skew_ns}';deck=out/(stem+'.cir')
  inst=(f'bit bit_n out0 ref vdd 0 {name}_ref\nXextracted bit bit_n out1 ref vdd 0 {name}' if name!='dac_bit_slice' else 'bit bit_n ref vdd 0 out0 0 dac_bit_slice_ref\nXextracted bit bit_n ref vdd 0 out1 0 dac_bit_slice')
  deck.write_text(f'''* Routed DAC unit switching, ideal drivers and load fixtures
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
{refs}
.include "{out/(name+'_cap.spice')}"
.param sw_stat_global=0 sw_stat_mismatch=0
.temp 27
.options klu method=gear maxord=2 reltol=1e-6 abstol=1e-13
Vdd vdd 0 5
Vref ref 0 2.5
Vbit bit 0 PULSE(0 5 5u 10n 10n 15u 100u)
Vbitn bit_n 0 PULSE(5 0 {5e-6+skew_ns*1e-9:.12g} 10n 10n 15u 100u)
Xoriginal {inst}
Cload0 out0 0 20p
Cload1 out1 0 20p
Rload0 out0 0 100k
Rload1 out1 0 100k
.tran 1n 35u 0 1n
.control
run
linearize v(out0) v(out1) i(Vref)
set wr_singlescale
set wr_vecnames
set numdgt=12
wrdata {stem}.txt v(out0) v(out1) i(Vref)
quit
.endc
.end
''')
  proc=subprocess.run(['ngspice','-b',str(deck)],cwd=out,capture_output=True,text=True)
  log=proc.stdout+proc.stderr;(out/(stem+'.log')).write_text(log)
  if proc.returncode or 'aborted' in log or 'Error' in log:raise SystemExit(log)
  rows=[list(map(float,line.split())) for line in (out/(stem+'.txt')).read_text().splitlines()[1:]]
  if not rows or rows[-1][0]<34.99e-6 or any(not math.isfinite(v) for r in rows for v in r):raise SystemExit('Invalid transient')
  high=sum(r[2] for r in rows if 18e-6<r[0]<19e-6)/sum(18e-6<r[0]<19e-6 for r in rows)
  low=sum(r[2] for r in rows if 33e-6<r[0]<34e-6)/sum(33e-6<r[0]<34e-6 for r in rows)
  rising=settling(rows,2,5e-6,19e-6,high);falling=settling(rows,2,20.01e-6+skew_ns*1e-9,34e-6,low)
  excursion=max(max(r[2]-high,low-r[2],0) for r in rows if 5e-6<=r[0]<=22e-6)
  delta=max(abs(r[1]-r[2]) for r in rows)
  passed=rising<10e-6 and falling<10e-6 and -.2<min(r[2] for r in rows) and max(r[2] for r in rows)<2.7
  results.append({'cell':name,'complement_skew_ns':skew_ns,'high_steady_v':high,'low_steady_v':low,'settling_band_v':2.5/8192,'rise_settling_ns':rising*1e9,'fall_settling_ns':falling*1e9,'overshoot_outside_steady_range_v':excursion,'max_extracted_vs_schematic_difference_v':delta,'peak_reference_current_both_circuits_a':max(abs(r[3]) for r in rows),'passed_10us_settling_and_rail_check':passed})
report={'success':all(r['passed_10us_settling_and_rail_check'] for r in results),'conditions':{'supply_v':5,'reference_v':2.5,'temperature_c':27,'load_pf':20,'load_ohm':100000,'driver_edge_ns':10,'transient_step_ns':1},'limitations':'Nominal selected multiplicities only. Settling is relative to each loaded final voltage with a half-LSB-of-2.5V band; not absolute 12-bit DAC accuracy. Capacitance/junction extraction, no interconnect resistance, mismatch, supply noise or real driver design. Complement skew tested explicitly; full multi-bit DAC glitch remains untested.','results':results}
(out/'switching_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not report['success']:raise SystemExit('Switched cell checks failed')
