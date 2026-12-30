#!/usr/bin/env python3
"""Compare schematic and capacitance-extracted cells under nominal DC fixtures."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,re,subprocess
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'generated');a=p.parse_args();out=a.output.resolve();models=a.pdk.resolve()/'libs.tech/ngspice'
header=f'''* Nominal extracted unit-cell check, ideal supply/load fixtures
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" typical
.lib "{models/'sm141064.ngspice'}" res_typical
.param sw_stat_global=0 sw_stat_mismatch=0
.temp 27
.options klu reltol=1e-7 abstol=1e-14
'''
references=(HERE/'cells.spice').read_text()
results=[]
for name,fixture in [('current_mirror_1to1','''Iref0 0 ref0 20u
Iref1 0 ref1 20u
Vout output 0 2.5
Vs0 output out0 0
Vs1 output out1 0
Xoriginal ref0 out0 0 current_mirror_1to1_ref
Xextracted ref1 out1 0 current_mirror_1to1
Bdifference difference 0 V=abs(I(Vs0)-I(Vs1))
.dc Vout .5 4.5 .25
'''),('dac_res_unit','''Vin input 0 2.5
Vs0 input in0 0
Vs1 input in1 0
Xoriginal in0 0 0 dac_res_unit_ref
Xextracted in1 0 0 dac_res_unit
Bdifference difference 0 V=abs(I(Vs0)-I(Vs1))
.dc Vin 0 2.5 .25
''')]:
 ref=references.replace('current_mirror_1to1','current_mirror_1to1_ref').replace('dac_res_unit','dac_res_unit_ref')
 deck=out/(name+'_check.cir');deck.write_text(header+ref+f'\n.include "{out/(name+"_cap.spice")}"\n'+fixture+'''.meas dc max_current_difference MAX v(difference)
.control
run
set wr_singlescale
set wr_vecnames
wrdata currents.txt i(Vs0) i(Vs1)
quit
.endc
.end
''')
 proc=subprocess.run(['ngspice','-b',str(deck)],cwd=out,capture_output=True,text=True)
 log=proc.stdout+proc.stderr;(out/(name+'_simulation.log')).write_text(log)
 (out/'currents.txt').replace(out/(name+'_currents.txt'))
 match=re.search(r'max_current_difference\s*=\s*([\deE.+-]+)',log)
 if proc.returncode or not match or 'aborted' in log:raise SystemExit(log)
 delta=float(match[1]);assert delta<1e-9,(name,delta)
 results.append({'cell':name,'max_dc_current_difference_a':delta,'comparison':'schematic vs geometry/capacitance extraction','passed':True})
report={'success':True,'temperature_c':27,'scope':'Nominal DC connectivity/geometry check; does not validate dynamic parasitic effects, matching or complete voice quality','results':results}
(out/'electrical_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
