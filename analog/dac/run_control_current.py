#!/usr/bin/env python3
"""Loaded physical R-2R DAC plus regulated current converter, no ideal conversion."""
import argparse,json,math,subprocess,tempfile
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--quad',action='store_true');p.add_argument('--output-scale',type=float,default=1);p.add_argument('--full-corners',action='store_true');p.add_argument('--output',type=Path,default=RESULTS/'control_current_results.json');a=p.parse_args()
if not math.isfinite(a.output_scale) or not .125<=a.output_scale<=1:p.error('output scale must be .125..1')
models=a.pdk.resolve()/'libs.tech/ngspice'
results=[]
conditions=[('typical',27)]
if a.full_corners:conditions += [('ff',27),('ss',27),('typical',0),('typical',70)]
for corner,temp,load,enabled in [(c,t,l,e) for c,t in conditions for l,e in [(1.0,True),(1.5,True),(2.5,True),(1.0,False)]]:
 with tempfile.TemporaryDirectory(prefix='wafer-current-dac-') as tmp:
  work=Path(tmp)
  bits='\n'.join(f'Bb{i} b{i} 0 V=5*(floor(V(code)/{2**i})-2*floor(V(code)/{2**(i+1)}))\nBbn{i} bn{i} 0 V=5-V(b{i})' for i in range(12))
  quad_include=f'.include "{HERE/"control_current_quad.spice"}"' if a.quad else ''
  quad_source='Vload2 out2 0 1.5\nVload3 out3 0 1.5\nVload4 out4 0 1.5' if a.quad else ''
  quad_port=' out2 out3 out4' if a.quad else ''
  converter='control_current_quad' if a.quad else 'control_current'
  extra_measure=' i(vload2) i(vload3) i(vload4)' if a.quad else ''
  deck=f'''* Loaded control-current DAC
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" {corner}
.lib "{models/'sm141064.ngspice'}" res_typical
.lib "{models/'sm141064.ngspice'}" mimcap_typical
.include "{HERE/'fine_dac12.spice'}"
.include "{HERE/'control_current.spice'}"
{quad_include}
.param sw_stat_global=0 sw_stat_mismatch=0 dac_switch_scale=128 dac_taper=1
.temp {temp}
.options reltol=1e-6 abstol=1e-14 vntol=1e-9
Vdd vdd 0 5
Vref ref 0 2.5
Vload out 0 {load}
Ven enable 0 {5 if enabled else 0}
Venn enable_n 0 {0 if enabled else 5}
{quad_source}
Vcode code 0 0
Iampbias ibias 0 10u
{bits}
Xd vdac ref vdd 0 {' '.join(f'b{i} bn{i}' for i in range(12))} fine_dac12
Xconv vdac out{quad_port} ibias enable enable_n vdd 0 {converter} output_scale={a.output_scale}
.control
set wr_singlescale
set numdgt=15
dc Vcode 0 4095 63
wrdata transfer.txt v(vdac) v(xconv.sense) i(vload){extra_measure}
quit
.endc
.end
'''
  (work/'test.spice').write_text(deck);r=subprocess.run(['ngspice','-b','test.spice'],cwd=work,capture_output=True,text=True)
  if r.returncode or not (work/'transfer.txt').exists():raise RuntimeError(r.stdout+r.stderr)
  data=[list(map(float,l.split())) for l in (work/'transfer.txt').read_text().splitlines()]
  assert len(data)==66
  cases=[dict(code=int(x[0]),dac_v=x[1],sense_v=x[2],output_a=x[3],**({f'output{j}_a':x[2+j] for j in (2,3,4)} if a.quad else {})) for x in data]
  assert all(math.isfinite(v) for row in cases for v in row.values())
  row=dict(output_scale=a.output_scale,quad=a.quad,corner=corner,temperature_c=temp,enabled=enabled,load_v=load,sampled_codes=cases,monotonic=all(y['output_a']>x['output_a'] for x,y in zip(cases,cases[1:])),zero_a=cases[0]['output_a'],full_a=cases[-1]['output_a'],max_tracking_error_v=max(abs(x['sense_v']-x['dac_v']) for x in cases))
  if a.quad and enabled:
   assert all(c[f'output{j}_a']>0 for c in cases for j in (2,3,4))
   row['max_branch_difference_above_code252_fraction']=max(abs(c['output_a']/c[f'output{j}_a']-1) for c in cases if c['code']>=252 for j in (2,3,4))
  results.append(row);print(json.dumps({k:v for k,v in row.items() if k!='sampled_codes'}),flush=True)
report=dict(note='Physical ladder/switches/amplifier/resistors/mirror; cases record model sections/temperatures, res_typical in all cases (not resistor-corner or exhaustive 6V FET qualification). Ideal supply/reference, amplifier bias and digital rails. Sampled static codes only; no mismatch/noise/extraction or pitch calibration.',cases=results,functional_checks_passed=all((x['monotonic'] and x['full_a']>50e-6*a.output_scale and x['max_tracking_error_v']<.001) if x['enabled'] else max(abs(c['output_a']) for c in x['sampled_codes'])<1e-10 for x in results))
a.output.write_text(json.dumps(report,indent=2)+'\n')
if not report['functional_checks_passed']:raise SystemExit('FAIL: current converter needs redesign')
print('PASS: sampled control-current DAC transfer')
