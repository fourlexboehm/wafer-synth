#!/usr/bin/env python3
"""Fine-grid local latch escape; validate natively before connecting the remote end."""
import json
import finish_bridges as grid
from finish_bridges import p,ROOT,xy

def main():
 project=(ROOT/'discrete.kicad_pro').read_text();b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
 u=next(f for f in b.GetFootprints() if f.GetReference()=='U1');pad=next(a for a in u.Pads() if a.GetNumber()=='32')
 assert pad.GetNetname()=='WAVE_LATCH'
 grid.STEP=.025
 for goal in [(31.5,23.9),(31.5,24.0),(30.5,24.3),(28.2,24.4),(31.8,23.9)]:
  try:result=grid.route(b,'WAVE_LATCH',xy(pad.GetPosition()),goal,0,1,3)
  except (RuntimeError,AssertionError) as error:print('Candidate rejected:',goal,str(error),flush=True);continue
  b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
  (ROOT/'routing/latch_escape.json').write_text(json.dumps(result,indent=2)+'\n')
  return
 raise RuntimeError('No local latch escape found')

if __name__=='__main__':main()
