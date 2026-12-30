#!/usr/bin/env python3
"""Seed precision local routes, export partial DSN, or import its completed SES.
Usage: KiCad-Python reroute_desktop.py prepare|finish
Freerouting runs separately. No fabrication export until native gates pass.
"""
import argparse,json,re,subprocess
from pathlib import Path
import finish_bridges as grid
from finish_bridges import p,xy,route,ROOT
from import_session import import_routes,strip_routing
from route import ground_planes
WORK=ROOT/'routing';CLI='/Applications/KiCad.app/Contents/MacOS/kicad-cli'
USB={'D+','D-','USB_DP','USB_DM'}
def save(b,path=None):
 project=(ROOT/'discrete.kicad_pro').read_text();b.BuildConnectivity();p.SaveBoard(str(path or ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
def drc(path):
 subprocess.run([CLI,'pcb','drc',str(ROOT/'discrete.kicad_pcb'),'--format','json','-o',str(path)],capture_output=True,check=True)
 return json.loads(path.read_text())
def remove_obsolete(b):
 ground_planes(b);save(b)
 for _ in range(12):
  report=drc(WORK/'desktop-preroute-drc.json');objects={t.m_Uuid.AsString():t for t in b.GetTracks()};remove=set()
  for v in report['violations']:
   if v['type'] in {'shorting_items','clearance','hole_clearance','solder_mask_bridge','track_dangling','via_dangling'}:
    ts=[objects[i['uuid']] for i in v['items'] if i['uuid'] in objects]
    for t in ts:
     if t.GetNetname() not in USB:remove.add(t.m_Uuid.AsString())
  if not remove:break
  for uid in remove:b.Delete(objects[uid])
  ground_planes(b);save(b)
 print('Pruned obsolete/interfering routing; remaining violations:',len(report['violations']),flush=True)
def prepare():
 b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));remove_obsolete(b);fs={f.GetReference():f for f in b.GetFootprints()}
 results=[]
 def pad(ref,num):return next(a for a in fs[ref].Pads() if a.GetNumber()==str(num))
 def link(a,c,label,strict=False):
  assert a.GetNetname()==c.GetNetname();net=a.GetNetname();before={t.m_Uuid.AsString() for t in b.GetTracks()}
  grid.STEP=.05;grid.WIDTH=.1;grid.CLEAR=.15 if net in USB or net in ['+12V_A','-12V_A','+5V_A'] else .1
  try:r=route(b,net,xy(a.GetPosition()),xy(c.GetPosition()),margin=4,allowed_layers=[p.F_Cu])
  except (AssertionError,RuntimeError):
   if strict:raise
   print('Deferred local connection to router:',label,flush=True);return
  for t in b.GetTracks():
   if t.m_Uuid.AsString() not in before:t.SetLocked(True)
  r['label']=label;results.append(r)
 # Crystal: all three nets must stay on the front without vias.
 for a,c,label in [(pad('U1',21),pad('Y1',1),'XIN'),(pad('Y1',1),pad('C10',1),'XIN load'),(pad('U1',22),pad('R13',1),'XOUT'),(pad('R13',2),pad('Y1',3),'XTAL_OUT'),(pad('Y1',3),pad('C11',1),'XTAL load')]:link(a,c,label,True)
 # Held pitch: direct buffer/cap path and a short route to its mux, before other signals.
 for voice in range(1,7):
  net='HOLD_PITCH_'+str(voice);cap=next(f for f in fs.values() if f.GetReference().startswith('C') and any(a.GetNetname()==net for a in f.Pads()));cp=next(a for a in cap.Pads() if a.GetNetname()==net)
  inputs=[a for f in fs.values() if f.GetReference().startswith('U') for a in f.Pads() if a.GetNetname()==net]
  inputs.sort(key=lambda a:0 if 'hold buffers' in fs[next(f.GetReference() for f in fs.values() if any(q.m_Uuid.AsString()==a.m_Uuid.AsString() for q in f.Pads()))].GetValue() else 1)
  for a in inputs:link(cp,a,net,True)
 # Local decoupler supply links. Ground returns get local plane vias below.
 changes=json.loads((WORK/'desktop_placement_changes.json').read_text())
 for entry in changes['local_capacitors']:
  if not entry['ref'].startswith('C') or entry['target'].startswith(('U24.8','U28.8','U32.8','U36.8','U40.8','U44.8')):continue
  ref,num=entry['target'].split('.');a=pad(ref,num)
  if a.GetNetname() not in ['+3V3','+1V1','+12V_A','-12V_A','+5V_A','VBUS']:continue
  c=next(x for x in fs[entry['ref']].Pads() if x.GetNetname()==a.GetNetname());link(a,c,entry['ref']+' bypass')
 # Add ESD branches to the preserved USB-C route. Both pads per channel need copper.
 for pin,net,point in [('1','D+',(11.75,8)),('6','D+',(11.75,8)),('3','D-',(12.25,7.792893)),('4','D-',(12.25,7.792893))]:
  a=pad('U59',pin);grid.STEP=.05;grid.WIDTH=.16;grid.CLEAR=.15
  before={t.m_Uuid.AsString() for t in b.GetTracks()}
  r=route(b,net,xy(a.GetPosition()),point,margin=6,allowed_layers=[p.F_Cu,p.B_Cu]);r['label']='USB ESD '+pin;results.append(r)
  for t in b.GetTracks():
   if t.m_Uuid.AsString() not in before:t.SetLocked(True)
 ground_planes(b);save(b)
 (WORK/'desktop_local_routes.json').write_text(json.dumps(results,indent=2)+'\n')
 # Ground stitching uses geometric clearance, then native DRC checks its result.
 subprocess.run(['/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3',str(ROOT/'stitch_ground.py')],check=True)
 b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));save(b,WORK/'desktop-seeded.kicad_pcb')
 for z in list(b.Zones()):b.Remove(z)
 path=WORK/'desktop-improved.dsn';assert p.ExportSpecctraDSN(b,str(path))
 s=path.read_text().replace('(circuit\n','(circuit\n        (use_layer F.Cu B.Cu)\n')
 path.write_text(s);print('Exported',path,flush=True)
def finish():
 source=WORK/'desktop-seeded.kicad_pcb';template=WORK/'desktop-import-template.kicad_pcb';template.write_text(strip_routing(source.read_text()));b=p.LoadBoard(str(template));import_routes(b,WORK/'desktop-improved.ses')
 fixed=p.LoadBoard(str(source))
 for t in fixed.GetTracks():
  if t.GetNetname() not in USB:continue
  clone=t.Duplicate();clone.SetParent(b);clone.SetNet(b.FindNet(t.GetNetname()));b.Add(clone)
 ground_planes(b);save(b);print('Imported improved routing and restored fixed USB/ESD copper')
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('action',choices=['prepare','finish']);args=ap.parse_args();globals()[args.action]()
