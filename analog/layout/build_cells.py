#!/usr/bin/env python3
"""Generate routed GF180 mirror, resistor, selector and R-2R slice prototypes."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse, os, subprocess, json, re
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=ROOT/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'generated')
a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);pdk=a.pdk.resolve()
# Regeneration must not reload geometry from a previous experiment.
for name in ['mirror_n_unit','resistor_half','mirror_work','current_mirror_1to1','resistor_work','dac_res_unit','switch_n','switch_p','selector_work','dac_select_unit','bit_work','dac_bit_slice']:
 for suffix in ['.mag','.ext']:
  (out/(name+suffix)).unlink(missing_ok=True)
lines=[]
def box(x0,y0,x1,y1):return f'box values {x0}um {y0}um {x1}um {y1}um'
def metal(x0,y0,x1,y1,layer='metal2'):
 lines.extend([box(x0,y0,x1,y1),f'paint {layer}'])
def via(x,y,m1size=.6):
 for layer,size in [('metal1',m1size),('metal2',.6),('via1',.26)]:metal(x-size/2,y-size/2,x+size/2,y+size/2,layer)
def route(x0,y0,x1,y1):
 assert x0==x1 or y0==y1
 metal(min(x0,x1)-.3,min(y0,y1)-.3,max(x0,x1)+.3,max(y0,y1)+.3)
def label(x,y,name,index):lines.extend([box(x-.1,y-.1,x+.1,y+.1),f'label {name} center metal2',f'port make {index}'])
def finish(name):
 lines.extend(['drc check','drc catchup',f'puts "CELL_DRC {name} [drc list count total]"','select top cell','drc why','puts [drc listall why]',f'puts "CELL_BOX {name} [box values]"',f'save {name}',f'gds write {name}.gds','extract all','ext2spice lvs','ext2spice subcircuit on',f'ext2spice -o {name}.spice','ext2spice cthresh 0',f'ext2spice -o {name}_cap.spice'])
for name,device,params in [('mirror_n_unit','nfet_06v0','w 16.0 l 8.0 nf 1 m 1 guard 1'),('resistor_half','ppolyf_u','w 2.0 l 30.0 guard 1'),('switch_n','nfet_06v0','w 4.0 l 0.7 nf 1 m 1 guard 1'),('switch_p','pfet_06v0','w 8.0 l 0.7 nf 1 m 1 guard 1')]:
 lines.extend([f'load {name} -silent','box values 0 0 0 0',f'gf180mcu::{device}_draw [dict merge [gf180mcu::{device}_defaults] {{{params}}}]',f'save {name}'])
lines.extend(['load mirror_work -silent','box values 0 0 0 0','getcell mirror_n_unit child 0 0','box position 40um 0um','getcell mirror_n_unit child 0 0','flatten current_mirror_1to1','load current_mirror_1to1'])
for x in (0,40):
 for px,py in [(x-4.26,0),(x-4.98,-5),(x,8.28)]:via(px,py)
 route(x-4.98,-5,x-4.26,-5);route(x-4.26,0,x-4.26,-11);route(x,8.28,x,11)
route(-4.26,-11,35.74,-11);route(0,11,40,11)
via(4.26,0);route(4.26,0,4.26,11);via(44.26,0)
label(20,11,'IREF',1);label(44.26,0,'IOUT',2);label(20,-11,'VSS',3)
finish('current_mirror_1to1')
lines.extend(['load resistor_work -silent','box values 0 0 0 0','getcell resistor_half child 0 0','box position 8um 0um','getcell resistor_half child 0 0','flatten dac_res_unit','load dac_res_unit'])
for x in (0,8):
 for y in (-15.33,15.33):via(x,y)
 via(x-1.78,0)
route(0,15.33,0,18);route(0,18,4,18);route(4,18,4,-18);route(4,-18,8,-18);route(8,-18,8,-15.33)
route(-1.78,0,-1.78,21);route(6.22,0,6.22,21);route(-1.78,21,6.22,21)
label(0,-15.33,'A',1);label(8,15.33,'B',2);label(2,21,'SUB',3)
finish('dac_res_unit')
def via23(x,y):
 for layer,size in [('metal2',.6),('metal3',.6),('via2',.28)]:metal(x-size/2,y-size/2,x+size/2,y+size/2,layer)
def wire(x0,y0,x1,y1,layer):
 assert x0==x1 or y0==y1
 metal(min(x0,x1)-.3,min(y0,y1)-.3,max(x0,x1)+.3,max(y0,y1)+.3,layer)
nets=['BIT','BIT_N','Y','REF','VDD','VSS']
buses={name:12+2*i for i,name in enumerate(nets)}
lines.extend(['load selector_work -silent','box remove','box values 0 0 0 0'])
for x,unit in [(0,'switch_n'),(10,'switch_n'),(20,'switch_p'),(30,'switch_p')]:
 lines.extend([f'box position {x}um 0um',f'getcell {unit} child 0 0'])
lines.extend(['flatten dac_select_unit','load dac_select_unit'])
# (left diffusion, right diffusion, gate, body) for each physical device.
connections=[('REF','Y','BIT','VSS'),('VSS','Y','BIT_N','VSS'),('REF','Y','BIT_N','VDD'),('VSS','Y','BIT','VDD')]
for x,(left,right,gate,body) in zip((0,10,20,30),connections):
 for dx,net in [(-.61,left),(.61,right)]:
  via(x+dx,-1);lane=x+(-3 if dx<0 else 3)
  route(x+dx,-1,lane,-1);route(lane,-1,lane,buses[net]);via23(lane,buses[net])
 gy=2.28 if x<20 else 4.28
 via(x,gy,m1size=.5);route(x,gy,x,buses[gate]);via23(x,buses[gate])
 # The well tie exits on M3 to cross diffusion routes without shorting them.
 via(x+1.33,1);via23(x+1.33,1);wire(x+1.33,1,x+5,1,'metal3')
 via23(x+5,1);route(x+5,1,x+5,buses[body]);via23(x+5,buses[body])
for i,net in enumerate(nets):
 y=buses[net];wire(-3,y,35,y,'metal3');px=3+5*i
 lines.extend([box(px-.1,y-.1,px+.1,y+.1),f'label {net} center metal3',f'port make {i+1}'])
finish('dac_select_unit')
# R-2R slice: selector through 2R to N, plus R between N and NEXT.
lines.extend(['load bit_work -silent','box remove','box values 0 0 0 0','box position 0um 0um','getcell dac_select_unit child 0 0'])
for x in (48,64,80):
 lines.extend([f'box position {x}um 0um','getcell dac_res_unit child 0 0'])
lines.extend(['flatten dac_bit_slice','load dac_bit_slice','select top cell','port remove all','label erase'])
def via34(x,y):
 for layer,size in [('metal3',.7),('metal4',.7),('via3',.28)]:metal(x-size/2,y-size/2,x+size/2,y+size/2,layer)
# M4 vertical drops and M3 buses outside existing cell wiring.
bitnets=['BIT','BIT_N','REF','VDD','VSS','N','NEXT','LEG_MID','SELECTED']
bitbus={name:30+2*i for i,name in enumerate(bitnets)}
pins={name:[] for name in bitnets}
for i,net in enumerate(nets):pins['SELECTED' if net=='Y' else net].append((3+5*i,buses[net],'metal3'))
pins['SELECTED'].append((48,-15.33,'metal2'));pins['LEG_MID'] += [(56,15.33,'metal2'),(64,-15.33,'metal2')]
pins['N'] += [(72,15.33,'metal2'),(80,-15.33,'metal2')];pins['NEXT'].append((88,15.33,'metal2'))
for x in (48,64,80):pins['VSS'].append((x+2,21,'metal2'))
for net,points in pins.items():
 for x,y,layer in points:
  if layer=='metal2':via23(x,y)
  via34(x,y);wire(x,y,x,bitbus[net],'metal4');via34(x,bitbus[net])
 wire(min(p[0] for p in points),bitbus[net],max(p[0] for p in points),bitbus[net],'metal3')
for i,net in enumerate(['BIT','BIT_N','REF','VDD','VSS','N','NEXT']):
 x=pins[net][0][0];y=bitbus[net]
 lines.extend([box(x-.1,y-.1,x+.1,y+.1),f'label {net} center metal3',f'port make {i+1}'])
finish('dac_bit_slice');lines.append('quit -noprompt')
(out/'build.tcl').write_text('\n'.join(lines)+'\n')
proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),'build.tcl'],cwd=out,env=dict(os.environ,PDK_ROOT=str(pdk.parent)),capture_output=True,text=True)
log=proc.stdout+proc.stderr;(out/'magic.log').write_text(log)
counts=dict((name,int(n)) for name,n in re.findall(r'CELL_DRC (\w+) (\d+)',log))
print('Generated routed cells; see '+str(out/'magic.log'))
if proc.returncode or len(counts)!=4 or any(counts.values()):raise SystemExit('Layout generation/DRC failed')

checks={'local_magic_drc':counts,'lvs':{},'cells':{}}
for name in counts:
 report=out/(name+'_lvs.log');report.unlink(missing_ok=True)
 result=subprocess.run(['netgen','-batch','lvs',str(out/(name+'.spice'))+' '+name,str(Path(__file__).with_name('cells.spice'))+' '+name,str(pdk/'libs.tech/netgen/gf180mcuD_setup.tcl'),str(report)],capture_output=True,text=True)
 (out/(name+'_netgen.log')).write_text(result.stdout+result.stderr)
 lvs=report.read_text()
 if result.returncode or 'Circuits match uniquely.' not in lvs or 'Property errors' in lvs:raise SystemExit('LVS failed: '+name)
 checks['lvs'][name]='unique match'
 match=re.search(r'CELL_BOX '+name+r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log)
 bounds=[int(v)*.005 for v in match.groups()]
 checks['cells'][name]={'bounds_um':bounds,'area_um2':(bounds[2]-bounds[0])*(bounds[3]-bounds[1])}
checks['status']='Local Magic DRC and Netgen LVS pass; capacitance extraction available; not foundry signoff'
(out/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks,indent=2))
