#!/usr/bin/env python3
"""Netlist-driven routed VCA layout prototype, using GF180 PCells and explicit routing."""
from pathlib import Path
BUILD = Path(__file__).resolve().parents[2] / "build" / "layout"
import argparse,json,os,re,subprocess
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--pdk',type=Path,default=HERE.parents[1]/'pdk/gf180mcu/gf180mcuD');p.add_argument('--netlist',type=Path,default=HERE.parent/'voice/voice_vca.spice');p.add_argument('--output',type=Path,default=BUILD/'vca');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);pdk=a.pdk.resolve();source=a.netlist.read_text()
header=re.search(r'^\.subckt (\w+) (.+)$',source,re.M);assert header;top,porttext=header.groups();ports=porttext.split();devices=[]
for line in source.splitlines():
 if not line.startswith('X'):continue
 fields=line.split();model=next((v for v in fields if v in ['nfet_06v0','pfet_06v0','ppolyf_u']),None)
 if not model:raise ValueError('Only fixed MOS/poly leaf devices supported: '+line)
 index=fields.index(model);nodes=fields[1:index];params=dict(v.split('=',1) for v in fields[index+1:])
 if model=='ppolyf_u':w=float(params['r_width'].rstrip('u'));l=float(params['r_length'].rstrip('u'));m=1
 else:w=float(params['w'].rstrip('u'));l=float(params['l'].rstrip('u'));m=int(params.get('m','1'))
 assert 0<w<=96 and l>0 and m>0
 devices.append({'instance':fields[0],'model':model,'nodes':nodes,'w':w,'l':l,'m':m,'cell':f'leaf_{model}_{w:g}_{l:g}_{m}'.replace('.','p')})
leaves={d['cell']:d for d in devices}
for cell in list(leaves)+[n+'_raw' for n in leaves]+[n+'_work' for n in leaves]+['vca_work',top]:
 for ext in ['.mag','.ext']:(out/(cell+ext)).unlink(missing_ok=True)
def run(lines,file):
 (out/file).write_text('\n'.join(lines+['quit -noprompt'])+'\n')
 proc=subprocess.run(['magic','-dnull','-noconsole','-rcfile',str(pdk/'libs.tech/magic/gf180mcuD.magicrc'),file],cwd=out,env=dict(os.environ,PDK_ROOT=str(pdk.parent)),capture_output=True,text=True);log=proc.stdout+proc.stderr;(out/(file+'.log')).write_text(log)
 if proc.returncode or 'not in the edit cell' in log:raise SystemExit(log)
 return log
lines=[]
for name,d in leaves.items():
 nf=min(d['m'],16);rows=d['m']//nf;assert rows*nf==d['m']
 if d['model']=='ppolyf_u':params=f"w {d['w']} l {d['l']} guard 1"
 else:params=f"w {d['w']} l {d['l']} nf {nf} m 1 guard 1"
 raw=name if d['model']=='ppolyf_u' else name+'_raw'
 lines += [f'load {raw} -silent','box remove','box values 0 0 0 0',f"gf180mcu::{d['model']}_draw [dict merge [gf180mcu::{d['model']}_defaults] {{{params}}}]",f'save {raw}']
 if d['model']!='ppolyf_u':
  lines += [f'load {name}_work -silent','box remove','box values 0 0 0 0']
  for row in range(rows):lines += [f"box position 0um {row*(d['w']+10)}um",f'getcell {raw} child 0 0']
  lines += [f'flatten {name}',f'load {name}',f'save {name}']
run(lines,'primitives.tcl')
def rects(name,layer):
 section=None;rows=[]
 for line in (out/(name+'.mag')).read_text().splitlines():
  if line.startswith('<<'):section=line[3:-3]
  if section==layer and line.startswith('rect '):rows.append([int(v)*.005 for v in line.split()[1:]])
 return rows
lines=[];leafmeta={}
def metal(x0,y0,x1,y1,layer):lines.extend([f'box values {x0:.5f}um {y0:.5f}um {x1:.5f}um {y1:.5f}um',f'paint {layer}'])
def wire(x0,y0,x1,y1,layer):
 assert abs(x0-x1)<1e-8 or abs(y0-y1)<1e-8
 metal(min(x0,x1)-.35,min(y0,y1)-.35,max(x0,x1)+.35,max(y0,y1)+.35,layer)
def via(x,y,level):
 for layer,size in [(f'metal{level}',.5 if level==1 else .7),(f'metal{level+1}',.8 if level==4 else .7),(f'via{level}',.26 if level==1 else .28)]:metal(x-size/2,y-size/2,x+size/2,y+size/2,layer)
def finish(name):
 lines.extend(['drc check','drc catchup',f'puts "AUTO_DRC {name} [drc list count total]"','select top cell','drc why','puts [drc listall why]',f'puts "AUTO_BOX {name} [box values]"',f'save {name}',f'gds write {name}.gds','extract all','ext2spice lvs','ext2spice merge none','ext2spice subcircuit on',f'ext2spice -o {name}.spice','ext2spice cthresh 0',f'ext2spice -o {name}_cap.spice'])
for name,d in leaves.items():
 lines += [f'load {name} -silent','box remove','box values 0 0 0 0'];contacts={}
 if d['model']=='ppolyf_u':
  poly=rects(name,'polycontact');bottom=min(poly,key=lambda r:r[1]);upper=max(poly,key=lambda r:r[1]);body=max(rects(name,'psubdiffcont'),key=lambda r:r[0])
  raw={'A':((bottom[0]+bottom[2])/2,(bottom[1]+bottom[3])/2),'B':((upper[0]+upper[2])/2,(upper[1]+upper[3])/2),'SUB':((body[0]+body[2])/2,0)}
  # Route the substrate outward to avoid signal pads and shared layers.
  for net,(x,y) in raw.items():
   via(x,y,1);via(x,y,2);lane={'A':-3,'B':3,'SUB':6}[net];wire(x,y,lane,y,'metal3');via(lane,y,3);contacts[net]=(lane,y)
 else:
  kind='n' if d['model'].startswith('n') else 'p';sdrect=rects(name,'mvndiffc' if kind=='n' else 'mvpdiffc');gate_rect=rects(name,'polycontact');bodyrect=rects(name,'mvpsubdiffcont' if kind=='n' else 'mvnsubdiffcont')
  # Detect physical rows from diffusion contact centers, not assumed PCell pitch.
  ys=sorted(set(round((r[1]+r[3])/2,5) for r in sdrect));nf=min(d['m'],16);assert len(ys)*nf==d['m']
  xmin=min(r[0] for r in sdrect);xmax=max(r[2] for r in sdrect)
  bx=(max(bodyrect,key=lambda r:r[0])[0]+max(bodyrect,key=lambda r:r[0])[2])/2
  lanes={'D':xmin-3,'S':xmin-5,'G':xmax+4,'B':xmax+6};points={n:[] for n in lanes}
  for cy in ys:
   sd=sorted((r[0]+r[2])/2 for r in sdrect if abs((r[1]+r[3])/2-cy)<1e-4);assert len(sd)==nf+1
   gates=[r for r in gate_rect if cy+d['w']/2< (r[1]+r[3])/2 <cy+d['w']/2+1]
   assert len(gates)==nf,(name,cy,gates)
   buses={'D':cy-d['w']/2-2,'S':cy-d['w']/2-3.5,'G':cy+d['w']/2+2,'B':cy+d['w']/2+3.5}
   for i,x in enumerate(sd):
    net='S' if i%2==0 else 'D';via(x,cy-d['w']/4,1);wire(x,cy-d['w']/4,x,buses[net],'metal2');via(x,buses[net],2);points[net].append((x,buses[net]))
   for r in gates:
    x=(r[0]+r[2])/2;y=(r[1]+r[3])/2;via(x,y,1);wire(x,y,x,buses['G'],'metal2');via(x,buses['G'],2);points['G'].append((x,buses['G']))
   via(bx,cy,1);wire(bx,cy,bx+1.5,cy,'metal2');wire(bx+1.5,cy,bx+1.5,buses['B'],'metal2');via(bx+1.5,buses['B'],2);points['B'].append((bx+1.5,buses['B']))
   for net in points:
    rowpoints=[p for p in points[net] if abs(p[1]-buses[net])<1e-4];wire(min([x for x,y in rowpoints]+[lanes[net]]),buses[net],max([x for x,y in rowpoints]+[lanes[net]]),buses[net],'metal3');via(lanes[net],buses[net],3)
  for net,lane in lanes.items():
   y=min(y for x,y in points[net]);wire(lane,y,lane,max(y for x,y in points[net]),'metal4');contacts[net]=(lane,y)
 for i,(net,(x,y)) in enumerate(contacts.items()):lines += [f'box values {x-.1}um {y-.1}um {x+.1}um {y+.1}um',f'label {net} center metal4',f'port make {i+1}']
 finish(name);leafmeta[name]={'pins':contacts}
log=run(lines,'leaves.tcl')
counts={n:int(v) for n,v in re.findall(r'AUTO_DRC (\w+) (\d+)',log)}
if len(counts)!=len(leaves) or any(counts.values()):raise SystemExit('Leaf DRC failed: '+str(out/'leaves.tcl.log'))
for name in leaves:
 leafmeta[name]['bounds']=[int(v)*.005 for v in re.search(r'AUTO_BOX '+name+r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log).groups()]
lines=['load vca_work -silent','box remove','box values 0 0 0 0'];x=0;height=0;placements=[];netpins={}
for d in devices:
 leaf=leafmeta[d['cell']];x0,y0,x1,y1=leaf['bounds'];dx=x-x0;dy=-y0
 lines += [f'box position {dx:.5f}um {dy:.5f}um',f"getcell {d['cell']} child 0 0",f"identify {d['instance']}"]
 terminal_order=['A','B','SUB'] if d['model']=='ppolyf_u' else ['D','G','S','B']
 for terminal,net in zip(terminal_order,d['nodes']):
  px,py=leaf['pins'][terminal];netpins.setdefault(net,[]).append((px+dx,py+dy))
 placements.append(dict(d,x_um=dx,y_um=dy));x+=x1-x0+8;height=max(height,y1-y0)
lines += [f'flatten {top}',f'load {top}']
for i,(net,points) in enumerate(netpins.items()):
 y=height+4+2*i
 for px,py in points:wire(px,py,px,y,'metal4');via(px,y,4)
 wire(min(px for px,py in points)-.1,y,max(px for px,py in points)+.1,y,'metal5')
 px=points[0][0];lines += [f'box values {px-.1}um {y-.1}um {px+.1}um {y+.1}um',f'label {net} center metal5']
 if net in ports:lines.append(f'port make {ports.index(net)+1}')
finish(top);log=run(lines,'vca.tcl')
count=re.search(r'AUTO_DRC '+top+r' (\d+)',log)
if not count or int(count[1]):raise SystemExit('VCA DRC failed: '+str(out/'vca.tcl.log'))
report=out/'lvs.log';report.unlink(missing_ok=True)
proc=subprocess.run(['netgen','-batch','lvs',str(out/(top+'.spice'))+' '+top,str(a.netlist.resolve())+' '+top,str(pdk/'libs.tech/netgen/gf180mcuD_setup.tcl'),str(report)],capture_output=True,text=True);(out/'netgen.log').write_text(proc.stdout+proc.stderr)
if proc.returncode or not report.exists() or 'Circuits match uniquely.' not in report.read_text() or 'Property errors' in report.read_text():raise SystemExit('VCA LVS failed')
bounds=[int(v)*.005 for v in re.search(r'AUTO_BOX '+top+r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)',log).groups()]
result={'success':True,'top':top,'local_magic_drc':0,'lvs':'unique match','bounds_um':bounds,'area_mm2':(bounds[2]-bounds[0])*(bounds[3]-bounds[1])/1e6,'ports':ports,'placements':placements,'scope':'Netlist-driven VCA placement/routing prototype, not optimized matched layout or whole voice. Guarded leaf devices with shared-diffusion fingers, explicit substrate/supply connections. Cap extraction only, no interconnect resistance/corner/mismatch/signoff checks.'}
(out/'checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['placements']}))
