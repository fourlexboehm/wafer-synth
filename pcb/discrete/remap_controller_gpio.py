#!/usr/bin/env python3
"""Apply the RP2354 GPIO26 tuning / GPIO20 latch assignments from the schematic."""
from route import p,ROOT
from import_session import synchronize_nc
import subprocess,json

def main():
 project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
 u=next(f for f in b.GetFootprints() if f.GetReference()=='U1')
 manifest=json.loads((ROOT/'connections.json').read_text())['U1']
 for a in u.Pads():
  name=manifest.get(a.GetNumber())
  if name:a.SetNet(b.FindNet(name))
  else:a.SetNetCode(0)
 netlist=ROOT/'routing/discrete.net'
 subprocess.run(['/Applications/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist',str(ROOT/'discrete.kicad_sch'),'-o',str(netlist)],check=True,capture_output=True)
 synchronize_nc(b,netlist)
 b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)

if __name__=='__main__':main()
