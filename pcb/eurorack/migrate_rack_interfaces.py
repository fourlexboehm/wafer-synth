#!/usr/bin/env python3
"""Apply rack parts to the saved routed prototype, preserving unaffected routes.
Schematic generation must precede this migration. Run once, not on a cleaned
revision without restoring its pre-rack archive.
"""
from pathlib import Path
import json,uuid,subprocess
import wx,pcbnew as p
from rack_interfaces import POWER_POSITIONS
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
LIB=Path('/Applications/KiCad.app/Contents/SharedSupport/footprints')
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def uid(name):return str(uuid.uuid5(uuid.NAMESPACE_URL,'wafer-synth/'+name))
def main():
 project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
 assert not any(f.GetReference()=='U59' for f in b.GetFootprints()),'Migration already applied'
 parts={c['ref']:c for c in json.loads((ROOT/'component_manifest.json').read_text())}
 fps={f.GetReference():f for f in b.GetFootprints()}
 def net(name):
  n=b.FindNet(name)
  if n is None:n=p.NETINFO_ITEM(b,name);b.Add(n)
  return n
 for c in parts.values():
  for n in c['pins'].values():
   if n:net(n)
 for t in list(b.GetTracks()):
  if t.GetNetname() in {'VBUS','CC1','CC2','D+','D-'}:b.Delete(t)
 for ref in ['J10','J11','J3','R14','R15']:
  if ref in fps:b.Delete(fps.pop(ref))
 for ref,(x,y,a) in POWER_POSITIONS.items():
  c=parts[ref];lib,name=c['fp'].split(':');f=p.FootprintLoad(str(ROOT/'WaferSynth.pretty' if lib=='WaferSynth' else LIB/(lib+'.pretty')),name)
  assert f is not None,c['fp']
  b.Add(f)
  f.SetReference(ref);f.SetValue(c['val']);f.SetPosition(mm(x,y));f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT);f.SetOrientationDegrees(a)
  f.Reference().SetVisible(False);f.Value().SetVisible(False)
  f.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]))
  path='/'+uid('discrete/sch')+'/'+uid('discrete/sheet/'+c['group'])+'/'+uid('discrete/'+ref)
  f.SetPath(p.KIID_PATH(path));fps[ref]=f
  clone=p.FootprintLoad(str(ROOT/'WaferSynth.pretty' if lib=='WaferSynth' else LIB/(lib+'.pretty')),name)
  clone.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]));clone.SetReference(ref);clone.SetValue(c['val'])
  p.PCB_IO_KICAD_SEXPR().FootprintSave(str(ROOT/'WaferSynth.pretty'),clone)
 for ref,c in parts.items():
  for a in fps[ref].Pads():
   n=c['pins'].get(a.GetNumber())
   if n:a.SetNet(net(n))
   elif a.GetNumber():a.SetNetCode(0)
 netlist=ROOT/'routing/discrete.net'
 subprocess.run(['/Applications/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist',str(ROOT/'discrete.kicad_sch'),'-o',str(netlist)],check=True,capture_output=True)
 from import_session import synchronize_nc
 synchronize_nc(b,netlist)
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
 print('Migrated rack power and front interface footprints; retained',len(list(b.GetTracks())),'routing items')
 for ref in POWER_POSITIONS:
  f=fps[ref];box=f.GetBoundingBox(False,False)
  print(ref,[round(p.ToMM(x),3) for x in (box.GetLeft(),box.GetTop(),box.GetRight(),box.GetBottom())])
if __name__=='__main__':main()
