#!/usr/bin/env python3
"""Compose verified MOS banks into scalable reference/ground selectors."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,os,re,subprocess
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--banks',type=Path,default=BUILD/'banks');p.add_argument('--output',type=Path);p.add_argument('--independent-enables',action='store_true');p.add_argument('--scales',type=int,nargs='+',default=[1,2,4,8,16,32,64,128]);a=p.parse_args();out=(a.output or BUILD/('selectors_bbm' if a.independent_enables else 'selectors')).resolve();out.mkdir(parents=True,exist_ok=True);banks=a.banks.resolve();pdk=a.pdk.resolve();metadata=json.loads((banks/'checks.json').read_text());assert metadata['success']
scales=sorted(set(a.scales))
if not scales or any(v not in [1,2,4,8,16,32,64,128] for v in scales):p.error('scales must select supported power-of-two banks 1..128')
def pins(cell):
 found={}
 for line in (banks/(cell+'.mag')).read_text().splitlines():
  m=re.match(r'rlabel (\S+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) \d+ ([DGSB])$',line)
  if m:
   layer,x0,y0,x1,y1,net=m.groups();assert layer=='metal4';found[net]=((int(x0)+int(x1))*.0025,(int(y0)+int(y1))*.0025)
 assert set(found)==set('DGSB'),(cell,found)
 return found
lines=[f'path search +{banks}'];references=[];placements={}
def metal(x0,y0,x1,y1,layer):lines.extend([f'box values {x0:.5f}um {y0:.5f}um {x1:.5f}um {y1:.5f}um',f'paint {layer}'])
def wire(x0,y0,x1,y1,layer):
 assert x0==x1 or y0==y1
 metal(min(x0,x1)-.4,min(y0,y1)-.4,max(x0,x1)+.4,max(y0,y1)+.4,layer)
def via45(x,y):
 for layer,size in [('metal4',.8),('metal5',.8),('via4',.28)]:metal(x-size/2,y-size/2,x+size/2,y+size/2,layer)
for scale in scales:
 name=f'dac_selector_{"bbm_" if a.independent_enables else ""}{scale}'
 for cell in [name,f'work_{scale}']:
  for suffix in ['.mag','.ext']:(out/(cell+suffix)).unlink(missing_ok=True)
 lines += [f'load work_{scale} -silent','box remove','box values 0 0 0 0']
 controls=['HI','HI_N','LO','LO_N'] if a.independent_enables else ['BIT','BIT_N']
 nets=controls+['Y','REF','VDD','VSS']
 gates=['HI','LO','HI_N','LO_N'] if a.independent_enables else ['BIT','BIT_N','BIT_N','BIT']
 connections=[dict(D='Y',G=gates[0],S='REF',B='VSS'),dict(D='Y',G=gates[1],S='VSS',B='VSS'),dict(D='Y',G=gates[2],S='REF',B='VDD'),dict(D='Y',G=gates[3],S='VSS',B='VDD')]
 layout=[];left=0;height=0;contacts={net:[] for net in nets}
 for kind,wiring in zip(['n','n','p','p'],connections):
  cell=f'bank_{kind}_{scale}';info=metadata['banks'][cell];x0,y0,x1,y1=info['bounds_um'];dx=left-x0;dy=-y0
  lines += [f'box position {dx:.5f}um {dy:.5f}um',f'getcell {cell} child 0 0']
  layout.append({'cell':cell,'x_um':dx,'y_um':dy,'connections':wiring})
  for terminal,(x,y) in pins(cell).items():contacts[wiring[terminal]].append((x+dx,y+dy))
  left+=x1-x0+8;height=max(height,y1-y0)
 lines += [f'flatten {name}',f'load {name}']
 for i,net in enumerate(nets):
  y=height+3+2*i
  for x,py in contacts[net]:wire(x,py,x,y,'metal4');via45(x,y)
  wire(min(x for x,_ in contacts[net]),y,max(x for x,_ in contacts[net]),y,'metal5')
  x=contacts[net][0][0];lines += [f'box values {x-.1}um {y-.1}um {x+.1}um {y+.1}um',f'label {net} center metal5',f'port make {i+1}']
 lines += ['drc check','drc catchup',f'puts "SELECT_DRC {name} [drc list count total]"','select top cell','drc why',f'puts "SELECT_BOX {name} [box values]"',f'save {name}',f'gds write {name}.gds','extract all','ext2spice lvs','ext2spice merge none','ext2spice subcircuit on',f'ext2spice -o {name}.spice','ext2spice cthresh 0',f'ext2spice -o {name}_cap.spice']
 references += [f'.subckt {name} '+ ' '.join(nets),f'Xnh Y {gates[0]} REF VSS nfet_06v0 w=4u l=.7u m={scale}',f'Xnl Y {gates[1]} VSS VSS nfet_06v0 w=4u l=.7u m={scale}',f'Xph Y {gates[2]} REF VDD pfet_06v0 w=8u l=.7u m={scale}',f'Xpl Y {gates[3]} VSS VDD pfet_06v0 w=8u l=.7u m={scale}',f'.ends {name}']
 placements[name]={'multiplicity':scale,'placements':layout}
(out/'references.spice').write_text('\n'.join(references)+'\n');(out/'selectors.tcl').write_text('\n'.join(lines+['quit -noprompt'])+'\n')
proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),'selectors.tcl'],cwd=out,env=dict(os.environ,PDK_ROOT=str(pdk.parent)),capture_output=True,text=True);log=proc.stdout+proc.stderr;(out/'magic.log').write_text(log)
counts={n:int(v) for n,v in re.findall(r'SELECT_DRC (\w+) (\d+)',log)}
if proc.returncode or len(counts)!=len(scales) or any(counts.values()) or 'not in the edit cell' in log:raise SystemExit('Selector layout failed: '+str(out/'magic.log'))
for name,info in placements.items():
 report=out/(name+'_lvs.log');report.unlink(missing_ok=True)
 proc=subprocess.run(['netgen','-batch','lvs',str(out/(name+'.spice'))+' '+name,str(out/'references.spice')+' '+name,str(pdk/'libs.tech/netgen/gf180mcuD_setup.tcl'),str(report)],capture_output=True,text=True);(out/(name+'_netgen.log')).write_text(proc.stdout+proc.stderr)
 if proc.returncode or not report.exists() or 'Circuits match uniquely.' not in report.read_text() or 'Property errors' in report.read_text():raise SystemExit('Selector LVS failed: '+name)
 bounds=[int(v)*.005 for v in re.search(r'SELECT_BOX '+name+r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log).groups()]
 text=(out/(name+'.spice')).read_text();count=len(re.findall(r'^X\S+ .* [np]fet_06v0 ',text,re.M));assert count==4*info['multiplicity'],(name,count)
 info.update(local_magic_drc=counts[name],lvs='unique match',device_count=count,bounds_um=bounds,area_um2=(bounds[2]-bounds[0])*(bounds[3]-bounds[1]))
report={'success':True,'independent_enables':a.independent_enables,'scope':'Scalable selector cells, no full DAC/voice macro. Local DRC/LVS and capacitance extraction; no foundry signoff or resistance extraction.','selectors':placements}
(out/'checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'success':True,'selectors_verified':len(placements)}))
