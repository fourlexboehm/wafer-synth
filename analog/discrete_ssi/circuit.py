#!/usr/bin/env python3
"""Current-manifest ngspice checks: signal path, current stress, held controls.
SSI internals are explicitly functional surrogates. Never hardware signoff.
"""
import hashlib,json,math,re,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PCB=ROOT/'pcb/eurorack'
BUILD=ROOT/'build/discrete_ssi'
BUILD.mkdir(parents=True,exist_ok=True)
manifest=json.loads((PCB/'component_manifest.json').read_text())

def number(s):
 s=s.split()[0];m=re.fullmatch(r'([\d.]+)([pnumkMR]?)',s)
 if not m:raise ValueError(s)
 return float(m[1])*{'':1,'R':1,'p':1e-12,'n':1e-9,'u':1e-6,'m':1e-3,'k':1e3,'M':1e6}[m[2]]
def part(a,b,prefix):
 x=[x for x in manifest if x['ref'].startswith(prefix) and set(x['pins'].values())=={a,b}]
 assert len(x)==1,(a,b,prefix,x)
 return number(x[0]['val'])
def R(a,b):return part(a,b,'R')
def C(a,b):return part(a,b,'C')

def simulate(name,body,commands):
 path=BUILD/(name+'.spice')
 path.write_text('* '+name+'\n'+body+'\n.options measdgt=12\n.control\nset noaskquit\nset numdgt=15\n'+commands+'\nquit\n.endc\n.end\n')
 p=subprocess.run(['ngspice','-b',str(path)],capture_output=True,text=True,timeout=90)
 log=p.stdout+'\n'+p.stderr;(BUILD/(name+'.log')).write_text(log)
 if p.returncode or re.search(r'Error:|failed!',log,re.I):raise RuntimeError(log[-4000:])
 values={}
 for m in re.finditer(r'^([a-z][a-z0-9_]*)\s*=\s*([-+0-9.eE]+)',log,re.M):
  try:values[m[1]]=float(m[2])
  except ValueError:pass
 return values

def metrics(nodes,start='30m',end='60m'):
 return '\n'.join(f'meas tran {label}_{suffix} {op} v({node}) from={start} to={end}' for label,node in nodes.items() for suffix,op in [('max','MAX'),('min','MIN')])

def peak(d,label):return max(abs(d[label+'_max']),abs(d[label+'_min']))

def output_circuit(currents,amp_cv=0,master_cv=0,filter_body=None):
 lines=[]
 av=10**(-amp_cv/.033/20);master=10**(-master_cv/.033/20)
 for v,cur in enumerate(currents,1):
  if filter_body:lines.extend(filter_body(v,cur))
  else:lines.append(f'Iin{v} 0 fo{v} SIN(0 {cur} 1000)')
  lines += [f'Rfo{v} fo{v} 0 {R(f"FILTER_OUT_I_{v}","GND")}',f'Cac{v} fo{v} fa{v} {C(f"FILTER_OUT_I_{v}",f"FILTER_AC_{v}")}',f'Rvi{v} fa{v} vi{v} {R(f"FILTER_AC_{v}",f"VCA_IN_I_{v}")}',f'Vsen{v} vi{v} 0 0',f'Rrc{v} vi{v} rc{v} {R(f"VCA_IN_I_{v}",f"VCA_RC_{v}")}',f'Crc{v} rc{v} 0 {C(f"VCA_RC_{v}","GND")}',f'Fvca{v} 0 vs{v} Vsen{v} {av}',f'Eamp{v} va{v} 0 0 vs{v} 1e6',f'Rfb{v} va{v} vs{v} {R(f"VOICE_AUDIO_{v}",f"VCA_OUT_I_{v}")}',f'Cfb{v} va{v} vs{v} {C(f"VOICE_AUDIO_{v}",f"VCA_OUT_I_{v}")}']
  for side in ('L','R'):lines.append(f'Rpan{v}{side} va{v} ms{side} {R(f"VOICE_AUDIO_{v}",f"MIX_{side}_SUM")}')
 for s in ('L','R'):
  lines += [f'Ems{s} mix{s} 0 0 ms{s} 1e6',f'Rmf{s} mix{s} ms{s} {R(f"MIX_{s}",f"MIX_{s}_SUM")}',f'Cmf{s} mix{s} ms{s} {C(f"MIX_{s}",f"MIX_{s}_SUM")}',f'Rmi{s} mix{s} mi{s} {R(f"MIX_{s}",f"MASTER_{s}_IN_I")}',f'Vmi{s} mi{s} 0 0',f'Rmr{s} mi{s} mr{s} {R(f"MASTER_{s}_IN_I",f"MASTER_{s}_RC")}',f'Cmr{s} mr{s} 0 {C(f"MASTER_{s}_RC","GND")}',f'Fmaster{s} 0 mo{s} Vmi{s} {master}',f'Eline{s} line{s} 0 0 mo{s} 1e6',f'Rlf{s} line{s} mo{s} {R(f"LINE_{s}_DC",f"MASTER_{s}_OUT_I")}',f'Clf{s} line{s} mo{s} {C(f"LINE_{s}_DC",f"MASTER_{s}_OUT_I")}',f'Rls{s} line{s} ls{s} {R(f"LINE_{s}_DC",f"LINE_{s}_SERIES")}',f'Clc{s} ls{s} out{s} {C(f"LINE_{s}_SERIES",f"LINE_{s}")}',f'Rlb{s} out{s} 0 {R(f"LINE_{s}","GND")}',f'Rload{s} out{s} 0 10k']
 return '\n'.join(lines)
