#!/usr/bin/env python3
"""Actual desktop values into limited ngspice fixtures, not SSI macromodels."""
import hashlib,json,math,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT.parents[1]/'build/ssi_desktop_checks';BUILD.mkdir(parents=True,exist_ok=True)
manifest=json.loads((ROOT/'component_manifest.json').read_text())
def number(s):
 m=re.fullmatch(r'([\d.]+)([pnumkMR]?)',s.split()[0]);assert m,s
 return float(m[1])*{'':1,'R':1,'p':1e-12,'n':1e-9,'u':1e-6,'m':1e-3,'k':1e3,'M':1e6}[m[2]]
def part(a,b,kind):
 matches=[c for c in manifest if c['ref'].startswith(kind) and set(c['pins'].values())=={a,b}];assert len(matches)==1,(a,b)
 return number(matches[0]['val'])
def R(a,b):return part(a,b,'R')
def C(a,b):return part(a,b,'C')
def sim(name,body,commands):
 f=BUILD/(name+'.cir');f.write_text('* Desktop limited-model check\n'+body+'\n.control\nset noaskquit\nset numdgt=15\n'+commands+'\nquit\n.endc\n.end\n')
 result=subprocess.run(['ngspice','-b',str(f)],capture_output=True,text=True,timeout=60);log=result.stdout+'\n'+result.stderr;(BUILD/(name+'.log')).write_text(log)
 assert result.returncode==0 and not re.search(r'Error:|failed!',log,re.I),log[-3000:]
 return {m[1]:float(m[2]) for m in re.finditer(r'^([a-z][a-z0-9_]*)\s*=\s*([-+0-9.eE]+)',log,re.M)}
checks=[]
up,down=R('+5V_A','MASTER_MUTE_CV'),R('MASTER_MUTE_CV','GND')
dc=sim('loaded_mute',f'Vrail rail 0 5\nRup rail mute {up}\nRdown mute 0 {down}\nRvc1 mute 0 10k\nRvc2 mute 0 10k','tran 1u 10u\nmeas tran muted_v FIND v(mute) AT=9u')
checks.append({'check':'loaded mute nominal voltage','pass':dc['muted_v']>4.3,**dc})
lines=[]
for v in range(1,7):
 n=lambda a:a+'_'+str(v)
 # Filter is a stress current source. VCA is unity current transfer, not silicon.
 lines += [f'I{v} 0 fo{v} SIN(0 520u 1000)',f'Rfo{v} fo{v} 0 {R(n("FILTER_OUT_I"),"GND")}',f'Cac{v} fo{v} fa{v} {C(n("FILTER_OUT_I"),n("FILTER_AC"))}',f'Rvi{v} fa{v} vi{v} {R(n("FILTER_AC"),n("VCA_IN_I"))}',f'Vsense{v} vi{v} 0 0',f'Fvca{v} 0 vs{v} Vsense{v} 1',f'Evoice{v} va{v} 0 0 vs{v} 1e6',f'Rfb{v} va{v} vs{v} {R(n("VOICE_AUDIO"),n("VCA_OUT_I"))}',f'Cfb{v} va{v} vs{v} {C(n("VOICE_AUDIO"),n("VCA_OUT_I"))}']
 for side in ['L','R']:lines.append(f'Rpan{v}{side} va{v} ms{side} {R(n("VOICE_AUDIO"),"MIX_"+side+"_SUM")}')
for s in ['L','R']:
 lines += [f'Esum{s} mix{s} 0 0 ms{s} 1e6',f'Rsum{s} mix{s} ms{s} {R("MIX_"+s,"MIX_"+s+"_SUM")}',f'Csum{s} mix{s} ms{s} {C("MIX_"+s,"MIX_"+s+"_SUM")}',f'Rmaster{s} mix{s} mi{s} {R("MIX_"+s,"MASTER_"+s+"_IN_I")}',f'Vmaster{s} mi{s} 0 0',f'Fmaster{s} 0 mo{s} Vmaster{s} 1',f'Eline{s} line{s} 0 0 mo{s} 1e6',f'Rline{s} line{s} mo{s} {R("LINE_"+s+"_DC","MASTER_"+s+"_OUT_I")}',f'Cline{s} line{s} mo{s} {C("LINE_"+s+"_DC","MASTER_"+s+"_OUT_I")}',f'Rseries{s} line{s} ls{s} {R("LINE_"+s+"_DC","LINE_"+s+"_SERIES")}',f'Cout{s} ls{s} out{s} {C("LINE_"+s+"_SERIES","LINE_"+s)}',f'Rbleed{s} out{s} 0 {R("LINE_"+s,"GND")}',f'Rload{s} out{s} 0 10k']
commands='tran 1u 60m\n'+'\n'.join(f'meas tran {label} MAX v({node}) FROM=30m TO=60m' for label,node in [('voice_peak','va1'),('left_peak','lineL'),('right_peak','lineR'),('load_peak','outL')])
audio=sim('six_coherent_voices','\n'.join(lines),commands)
checks.append({'check':'six coherent stress currents within 6V peak budget','pass':all(abs(x)<6 for x in audio.values()),**audio})
# Normalize the coupling and mixer path to midband. Exclude intentional VCF rolloff.
for v in range(1,7):
 n=lambda a:a+'_'+str(v)
 lines += [f'Vosc{v} osc{v} 0 AC 1',f'Cin{v} osc{v} ac{v} {C(n("WAVE_OUT"),n("WAVE_AC"))}',f'Rbias{v} ac{v} 0 {R(n("WAVE_AC"),"GND")}',f'Rin{v} ac{v} fi{v} {R(n("WAVE_AC"),n("FILTER_IN"))}',f'Rsh{v} fi{v} 0 {R(n("FILTER_IN"),"GND")}',f'Csh{v} fi{v} 0 {C(n("FILTER_IN"),"GND")}',f'Gfilter{v} 0 fo{v} fi{v} 0 0.01']
ac=sim('audio_band','\n'.join(lines),'ac dec 100 10 100000\nlet gain = db(v(outL))\n'+'\n'.join(f'meas ac g{f} FIND gain AT={f}' for f in (20,40,1000,20000)))
relative={f'db_{f}hz':ac[f'g{f}']-ac['g1000'] for f in (20,40,20000)}
checks.append({'check':'nominal coupling and mixer response relative to 1 kHz, ideal flat filter, 10k load','pass':abs(relative['db_20hz'])<3 and abs(relative['db_40hz'])<1 and abs(relative['db_20000hz'])<1,**relative})
# Guard against inadvertently reverting to the old voice feedback gain.
checks.append({'check':'fixture rejects old 40.2k feedback at the same stress current','pass':audio['voice_peak']*4.02>12})
report={'manifest_sha256':hashlib.sha256((ROOT/'component_manifest.json').read_bytes()).hexdigest(),'checks':checks,'passed':sum(x['pass'] for x in checks),'failed':sum(not x['pass'] for x in checks),'limits':'Ideal opamps and unity current-transfer VCAs; filter modeled only as a 520uA sine current source. No SSI macromodel, noise, THD, resonance dynamics, actual opamp output swing/stability, MLCC voltage dependence, startup, leakage or thermal validation. These fixtures check loaded-divider voltage and revised resistor/capacitor headroom, not that the finished synth works.'}
(ROOT/'routing/desktop_analog_checks.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));assert not report['failed']
