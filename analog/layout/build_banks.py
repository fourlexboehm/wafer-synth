#!/usr/bin/env python3
"""Routed shared-diffusion GF180 6 V switch banks, DRC/LVS/cap extraction."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,os,re,subprocess
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--output',type=Path,default=BUILD/'banks');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);pdk=a.pdk.resolve()
scales=(1,2,4,8,16,32,64,128)
# Only owned generation artifacts are removed before recreating them.
for kind in ('n','p'):
 for count in scales:
  for name in [f'bank_{kind}_{count}',f'work_{kind}_{count}',f'raw_{kind}_{count}']:
   for suffix in ('.mag','.ext'):(out/(name+suffix)).unlink(missing_ok=True)
def run(lines,file):
 (out/file).write_text('\n'.join(lines+['quit -noprompt'])+'\n')
 proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),file],cwd=out,env=dict(os.environ,PDK_ROOT=str(pdk.parent)),capture_output=True,text=True)
 log=proc.stdout+proc.stderr;(out/(file+'.log')).write_text(log)
 if proc.returncode or 'not in the edit cell' in log or "box isn't" in log:raise SystemExit(log)
 return log
lines=[]
for kind,width in [('n',4),('p',8)]:
 for nf in (1,2,4,8,16):
  device='nfet_06v0' if kind=='n' else 'pfet_06v0';name=f'raw_{kind}_{nf}'
  lines += [f'load {name} -silent','box remove','box values 0 0 0 0',f'gf180mcu::{device}_draw [dict merge [gf180mcu::{device}_defaults] {{w {width}.0 l .7 nf {nf} m 1 guard 1}}]',f'save {name}']
run(lines,'primitives.tcl')
def rects(name,layer):
 section=None;rows=[]
 for line in (out/(name+'.mag')).read_text().splitlines():
  if line.startswith('<<'):section=line[3:-3]
  if section==layer and line.startswith('rect '):rows.append([int(x)*.005 for x in line.split()[1:]])
 return rows
lines=[]
def paint(x0,y0,x1,y1,layer):lines.extend([f'box values {x0:.5f}um {y0:.5f}um {x1:.5f}um {y1:.5f}um',f'paint {layer}'])
def wire(x0,y0,x1,y1,layer):
 assert x0==x1 or y0==y1
 paint(min(x0,x1)-.35,min(y0,y1)-.35,max(x0,x1)+.35,max(y0,y1)+.35,layer)
def via(x,y,level):
 # M1 gate contacts need narrow landing to preserve adjacent diffusion spacing.
 for layer,size in [(f'metal{level}',.5 if level==1 else .7),(f'metal{level+1}',.7),(f'via{level}',.26 if level==1 else .28)]:paint(x-size/2,y-size/2,x+size/2,y+size/2,layer)
references=[];geometry={}
for kind,width in [('n',4),('p',8)]:
 for scale in scales:
  nf=min(scale,16);rows=scale//nf;name=f'bank_{kind}_{scale}';raw=f'raw_{kind}_{nf}'
  sd=sorted((r[0]+r[2])/2 for r in rects(raw,'mvndiffc' if kind=='n' else 'mvpdiffc'))
  gates=sorted((r[0]+r[2])/2 for r in rects(raw,'polycontact') if r[1]>0)
  body_rect=max(rects(raw,'mvpsubdiffcont' if kind=='n' else 'mvnsubdiffcont'),key=lambda r:r[0]);bx=(body_rect[0]+body_rect[2])/2
  assert len(sd)==nf+1 and len(gates)==nf,(name,sd,gates)
  pitch=width+10;bus={'D':-width/2-2,'S':-width/2-3.5,'G':width/2+2,'B':width/2+3.5}
  lanes={'D':sd[0]-3,'S':sd[0]-5,'G':sd[-1]+4,'B':sd[-1]+6}
  lines += [f'load work_{kind}_{scale} -silent','box remove','box values 0 0 0 0']
  for row in range(rows):lines += [f'box position 0um {row*pitch}um',f'getcell {raw} child 0 0']
  lines += [f'flatten {name}',f'load {name}']
  for row in range(rows):
   cy=row*pitch
   for i,x in enumerate(sd):
    net='S' if i%2==0 else 'D';via(x,cy-width/4,1);wire(x,cy-width/4,x,cy+bus[net],'metal2');via(x,cy+bus[net],2)
   for x in gates:
    via(x,cy+width/2+.28,1);wire(x,cy+width/2+.28,x,cy+bus['G'],'metal2');via(x,cy+bus['G'],2)
   via(bx,cy,1);wire(bx,cy,bx+1.5,cy,'metal2');wire(bx+1.5,cy,bx+1.5,cy+bus['B'],'metal2');via(bx+1.5,cy+bus['B'],2)
   for net in bus:
    xs=([x for i,x in enumerate(sd) if (i%2==0)==(net=='S')] if net in ('D','S') else gates if net=='G' else [bx+1.5])
    wire(min(xs+[lanes[net]]),cy+bus[net],max(xs+[lanes[net]]),cy+bus[net],'metal3');via(lanes[net],cy+bus[net],3)
  for i,net in enumerate(('D','G','S','B')):
   x=lanes[net];y=bus[net];wire(x,y,x,y+(rows-1)*pitch,'metal4')
   lines += [f'box values {x-.1}um {y-.1}um {x+.1}um {y+.1}um',f'label {net} center metal4',f'port make {i+1}']
  lines += ['drc check','drc catchup',f'puts "BANK_DRC {name} [drc list count total]"','select top cell','drc why',f'puts "BANK_BOX {name} [box values]"',f'save {name}',f'gds write {name}.gds','extract all','ext2spice lvs','ext2spice merge none','ext2spice subcircuit on',f'ext2spice -o {name}.spice','ext2spice cthresh 0',f'ext2spice -o {name}_cap.spice']
  device='nfet_06v0' if kind=='n' else 'pfet_06v0'
  references.append(f'.subckt {name} D G S B\nXdevice D G S B {device} w={width}u l=.7u m={scale}\n.ends {name}')
  geometry[name]={'kind':kind,'multiplicity':scale,'fingers_per_row':nf,'rows':rows}
(out/'references.spice').write_text('\n'.join(references)+'\n')
log=run(lines,'banks.tcl');counts={n:int(v) for n,v in re.findall(r'BANK_DRC (\w+) (\d+)',log)}
if len(counts)!=16 or any(counts.values()):raise SystemExit('Bank DRC failed; inspect '+str(out/'banks.tcl.log'))
for name,info in geometry.items():
 report=out/(name+'_lvs.log');report.unlink(missing_ok=True)
 proc=subprocess.run(['netgen','-batch','lvs',str(out/(name+'.spice'))+' '+name,str(out/'references.spice')+' '+name,str(pdk/'libs.tech/netgen/gf180mcuD_setup.tcl'),str(report)],capture_output=True,text=True)
 (out/(name+'_netgen.log')).write_text(proc.stdout+proc.stderr)
 if proc.returncode or not report.exists() or 'Circuits match uniquely.' not in report.read_text() or 'Property errors' in report.read_text():raise SystemExit('Bank LVS failed: '+name)
 bounds=[int(x)*.005 for x in re.search(r'BANK_BOX '+name+r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log).groups()]
 info.update(local_magic_drc=counts[name],lvs='unique match',bounds_um=bounds,area_um2=(bounds[2]-bounds[0])*(bounds[3]-bounds[1]))
 # Count independently of Netgen's parallel merging.
 extracted=(out/(name+'.spice')).read_text();devices=re.findall(r'^X\S+ .* (?:n|p)fet_06v0 .*w=([\d.]+)u l=([\d.]+)u',extracted,re.M)
 assert len(devices)==info['multiplicity'],(name,len(devices))
 assert all(float(w)==(4 if info['kind']=='n' else 8) and float(l)==.7 for w,l in devices),name
 info['extracted_device_count']=len(devices)
levels=[max(1,128//2**(11-i)) for i in range(12)]
area=sum(2*(geometry[f'bank_n_{m}']['area_um2']+geometry[f'bank_p_{m}']['area_um2']) for m in levels)/1e6
report={'success':True,'scope':'Routed four-terminal MOS banks, not a complete selector/DAC. Local Magic DRC/Netgen LVS; no resistance extraction or foundry signoff. Shared diffusion changes junction capacitance relative to independent schematic units.','banks':geometry,'tapered_multiplicities_lsb_to_msb':levels,'sum_switch_bank_bounding_boxes_per_dac_mm2':area}
(out/'checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'success':True,'banks_verified':len(geometry),'switch_bank_area_per_dac_mm2':area}))
