"""Stage exact zero-voltage-coefficient PDK poly models for faster simulation.

The supplied ppolyf_u defaults have r_vc1=r_vc2=0. Their resistor expression
still references terminal voltage, causing unnecessary nonlinear evaluation.
Keep the original terminal resistors, capacitances, temperature and noise terms;
remove the identically-zero voltage terms and substitute the fixed run
temperature. No transient temperature variation is used by the renderer.
Not a reduced audio model.
"""
from pathlib import Path
import re

def linear_poly_model(model_file,temperature=None):
    source=model_file.read_text()
    match=re.search(r'^\.subckt ppolyf_u .*?^\.ends ppolyf_u$',source,re.M|re.S)
    if not match or 'r_vc1=0 r_vc2=0' not in match[0]:
        raise ValueError('PDK poly model changed; zero-coefficient equivalence not established')
    model=match[0]
    expression='r_rsh0+r_vc1*abs(v(11,21))/r_n+r_vc2*abs(v(11,21))*abs(v(11,21))/r_n/r_n'
    if model.count(expression)!=1:raise ValueError('unexpected voltage-dependence expression')
    model=model.replace(expression,'r_rsh0')
    if temperature is not None:model=re.sub(r'\btemper\b',str(float(temperature)),model)
    for original,replacement in [('ppolyf_u','ppolyf_u_linear'),('ppolyf_u_body','audio_ppoly_body'),('ppolyf_u_t','audio_ppoly_terminal'),('fox_sub','audio_fox_sub')]:
        model=re.sub(r'\b'+original+r'\b',replacement,model)
    return '* Exact zero-voltage-coefficient model derived from installed PDK.\n'+model+'\n'


def stage_linear_poly(paths,work,model_file,temperature=27):
    """Rewrite only project resistor calls; leave all MOS/PDK model files intact."""
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    (work/'linear_poly.spice').write_text(linear_poly_model(model_file,temperature))
    cache={}
    def stage(path):
        path=Path(path).resolve()
        if path in cache:return cache[path]
        target=work/path.name;cache[path]=target
        lines=[]
        for line in path.read_text().splitlines():
            if line.startswith('.include '):
                child=path.parent/line.split(maxsplit=1)[1].strip('"')
                lines.append(f'.include "{stage(child)}"')
            elif re.search(r'\bppolyf_u\b',line) and not line.startswith('*'):
                if re.search(r'\br_vc[12]\s*=',line):raise ValueError('explicit voltage coefficient requires original model')
                lines.append(re.sub(r'\bppolyf_u\b','ppolyf_u_linear',line))
            else:lines.append(line)
        target.write_text('\n'.join(lines)+'\n');return target
    return [work/'linear_poly.spice',*[stage(path) for path in paths]]
