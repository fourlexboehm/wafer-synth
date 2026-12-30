"""Verify exact PDK resistor equation simplification with fast-edge RC fixtures."""
import hashlib,json,re,subprocess,tempfile
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'voice'
RESULTS.mkdir(parents=True, exist_ok=True)
from render_staging import linear_poly_model
HERE=Path(__file__).resolve().parent
models=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD/libs.tech/ngspice'
results=[]
for temperature in [27,70]:
 with tempfile.TemporaryDirectory(prefix='wafer-poly-compare-') as directory:
  work=Path(directory);linear=linear_poly_model(models/'sm141064.ngspice',temperature)
  (work/'linear.spice').write_text(linear)
  deck=f'''* Original vs algebraically simplified PDK poly, identical RC topology
.include "{models/'design.ngspice'}"
.lib "{models/'sm141064.ngspice'}" res_typical
.include linear.spice
.param sw_stat_global=0 sw_stat_mismatch=0
.temp {temperature}
.options klu reltol=1e-8 abstol=1e-15 vntol=1e-10
Va input 0 PWL(0 0 2n 0 3n 5 12n 5 13n 0 20n 0 21n 2.5 35n 2.5)
Xoriginal input original 0 ppolyf_u r_width=2u r_length=30u
Xlinear input linear 0 ppolyf_u_linear r_width=2u r_length=30u
Voriginal original original_load 0
Vlinear linear linear_load 0
Roriginal original_load 0 1k
Rlinear linear_load 0 1k
Bvoltage difference_v 0 V=abs(V(original)-V(linear))
Bcurrent difference_i 0 V=abs(I(Voriginal)-I(Vlinear))
.tran .05n 35n
.meas tran voltage_difference MAX v(difference_v)
.meas tran current_difference MAX v(difference_i)
.control
run
quit
.endc
.end
'''
  (work/'test.spice').write_text(deck)
  proc=subprocess.run(['ngspice','-b','test.spice'],cwd=work,capture_output=True,text=True)
  log=proc.stdout+proc.stderr
  if proc.returncode or 'aborted' in log:raise RuntimeError(log[-3000:])
  row={'temperature_c':temperature}
  for key in ['voltage_difference','current_difference']:
   match=re.search(rf'^{key}\s*=\s*([\deE.+-]+)',log,re.M)
   if not match:raise RuntimeError(log[-3000:])
   row[key]=float(match[1])
  if row['voltage_difference']>1e-6 or row['current_difference']>1e-10:raise RuntimeError(row)
  results.append(row);print(json.dumps(row),flush=True)
(RESULTS/'render_poly_equivalence_results.json').write_text(json.dumps({'success':True,'linear_model_sha256':hashlib.sha256(linear.encode()).hexdigest(),'cases':results,'scope':'Original vs identical RC topology with zero-valued voltage terms eliminated; fast-edge fixture at nominal process, 27/70 C. All MOS model files untouched.'},indent=2)+'\n')
