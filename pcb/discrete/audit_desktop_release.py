#!/usr/bin/env python3
"""Desktop Rev D electrical budgets + targeted PCB checks, not hardware qualification."""
import hashlib,itertools,json,math,re
from pathlib import Path
import pcbnew as p
import wx
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent

def number(s):
 m=re.fullmatch(r'([\d.]+)([pnumkMR]?)',s.split()[0]);assert m,s
 return float(m[1])*{'':1,'R':1,'p':1e-12,'n':1e-9,'u':1e-6,'m':1e-3,'k':1e3,'M':1e6}[m[2]]
def main():
 parts=json.loads((ROOT/'component_manifest.json').read_text());m={c['ref']:c for c in parts}
 def r(a,b):
  matches=[c for c in parts if c['ref'].startswith('R') and set(c['pins'].values())=={a,b}];assert len(matches)==1,(a,b)
  return number(matches[0]['val'])
 checks=[]
 def check(label,ok,**metrics):checks.append({'check':label,'pass':bool(ok),**metrics})
 up=r('+5V_A','MASTER_MUTE_CV');down=r('MASTER_MUTE_CV','GND');nominal=5/(1+up/down+2*up/10000)
 corners=[]
 for rail,temp,vc,du,dd in itertools.product([4.85,5.15],[0,25,70],[7500,12500],[-.01,.01],[-.05,.05]):
  # Expanded control-input loading, leakage and hot Ron are sensitivity assumptions.
  ru=up*(1+du);rd=down*(1+dd);g=1/ru+1/rd+2/vc
  cv=(rail/ru-5e-6)/g;needed=3.3*(1+.0033*(temp-25));on=(rail/ru)/(g+1/.1)
  corners.append({'margin_v':cv-needed,'run_loss_db':on/(needed/100),'pullup_w':(rail-on)**2/ru})
 check('loaded master mute control margin, typical gain law',min(c['margin_v'] for c in corners)>0,nominal_v=nominal,minimum_margin_v=min(c['margin_v'] for c in corners))
 check('mute driver run loss and resistor dissipation',max(c['run_loss_db'] for c in corners)<.05 and max(c['pullup_w'] for c in corners)<.06,maximum_run_loss_db=max(c['run_loss_db'] for c in corners),maximum_pullup_w=max(c['pullup_w'] for c in corners))
 check('logic-level mute MOSFET',m['Q1']['val']=='AO3400A hardware mute')
 voice_results=[]
 for v in range(1,7):
  n=lambda a:a+'_'+str(v)
  inp=r(n('WAVE_AC'),n('FILTER_IN'));shunt=r(n('FILTER_IN'),'GND');drive=1.25*shunt/(inp+shunt)
  inj=r(n('CUTOFF_INV'),n('FREQ_IN'));ref=r('VREF_2V5',n('FREQ_IN'));gnd=r(n('FREQ_IN'),'GND');den=1/inj+1/ref+1/gnd
  lo=(-5/inj+2.5/ref)/den;hi=(2.5/ref)/den;octaves=(hi-lo)/.019
  rf=r(n('VOICE_AUDIO'),n('VCA_OUT_I'));load=r(n('FILTER_OUT_I'),'GND');ri=r(n('FILTER_AC'),n('VCA_IN_I'));pk=520e-6*load/(load+ri)*rf
  check(n('filter drive/cutoff/headroom'),.019<drive<.023 and 9.5<octaves<10.2 and pk<6,filter_input_peak_v=drive,nominal_cutoff_octaves=octaves,cutoff_pin_range_v=[lo,hi],voice_peak_at_520ua_v=pk)
  voice_results.append(pk)
 for side in ['L','R']:
  pk=sum(x*r('MIX_'+side,'MIX_'+side+'_SUM')/r('VOICE_AUDIO_'+str(v),'MIX_'+side+'_SUM') for v,x in enumerate(voice_results,1))
  pk*=r('LINE_'+side+'_DC','MASTER_'+side+'_OUT_I')/r('MIX_'+side,'MASTER_'+side+'_IN_I')
  check('six coherent voices '+side+' headroom',pk<6,ideal_peak_v=pk)
 b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));fs={f.GetReference():f for f in b.GetFootprints()}
 geom={}
 for t in b.GetTracks():
  x=geom.setdefault(t.GetNetname(),{'length_mm':0,'vias':0})
  if isinstance(t,p.PCB_VIA):x['vias']+=1
  else:x['length_mm']+=p.ToMM(t.GetLength())
 for n in ['XIN','XOUT','XTAL_OUT']+[f'HOLD_PITCH_{v}' for v in range(1,7)]:
  x=geom.get(n,{'length_mm':0,'vias':0});limit=12 if n in ['XIN','XOUT','XTAL_OUT'] else 23
  check(n+' local/front-only route',0<x['length_mm']<limit and x['vias']==0,**x,limit_mm=limit)
 for pin in ['6','23','39']:
  pad=next(a for a in fs['U1'].Pads() if a.GetNumber()==pin)
  nearest=min(p.ToMM((a.GetPosition()-pad.GetPosition()).EuclideanNorm()) for f in fs.values() if f.GetReference().startswith('C') and any(z.GetNetname()=='GND' for z in f.Pads()) for a in f.Pads() if a.GetNetname()=='+1V1')
  check('MCU core bypass pin '+pin,nearest<3.2,nearest_supply_pad_mm=nearest)
 for ref in ['U15','U18','U21']:
  pad=next(a for a in fs[ref].Pads() if a.GetNumber()=='13')
  nearest=min(p.ToMM((a.GetPosition()-pad.GetPosition()).EuclideanNorm()) for f in fs.values() if f.GetReference().startswith('C') and any(z.GetNetname()=='GND' for z in f.Pads()) for a in f.Pads() if a.GetNetname()=='+5V_A')
  check(ref+' local mux bypass',nearest<3.2,nearest_supply_pad_mm=nearest)
 mounts=json.loads((ROOT/'mounting-holes.json').read_text())['mounts'];ys=[a['center_mm'][1] for a in mounts]
 check('distributed supports',len(mounts)>=6 and min(ys)<30 and max(ys)>180)
 check('keyed analog power connector','JST_XH_B4B' in m['J11']['fp'])
 check('USB ESD pin mapping',m['U59']['pins']=={'1':'D+','2':'GND','3':'D-','4':'D-','5':'VBUS','6':'D+'})
 firmware=(ROOT/'firmware/main.cpp').read_text();desc=(ROOT/'firmware/usb_descriptors.c').read_text()
 check('desktop USB attachment independent of GPIO24','constexpr bool host = true;' in firmware and 'gpio_get(Vbus)' not in firmware and 'uart_init' not in firmware and 'gpio_init(12)' not in firmware)
 check('desktop bus-powered USB descriptor','TUSB_DESC_CONFIG_ATT_SELF_POWERED' not in desc and '0, 250)' in desc)
 report={'board_sha256':hashlib.sha256((ROOT/'discrete.kicad_pcb').read_bytes()).hexdigest(),'manifest_sha256':hashlib.sha256((ROOT/'component_manifest.json').read_bytes()).hexdigest(),'checks':checks,'passed':sum(c['pass'] for c in checks),'failed':sum(not c['pass'] for c in checks),'scope':'Analytic typical-law budgets and selected geometry/firmware configuration checks. Not SSI silicon, opamp, thermal, transient, USB, mechanical or audio qualification. Mute corners assume 7.5..12.5k controls, 5uA leakage and 0.1ohm MOSFET Ron; these are sensitivities, not guaranteed hot parameters. External +5V must be regulated to 4.90..5.10V with ripple/transients bounded below the SSI2131 5.25V absolute maximum. All real operation still requires prototype bench tests.'}
 (ROOT/'routing/desktop_release_checks.json').write_text(json.dumps(report,indent=2)+'\n')
 for c in checks:print(('PASS' if c['pass'] else 'FAIL')+': '+c['check'])
 assert not report['failed'],'Desktop release audit failed'
if __name__=='__main__':main()
