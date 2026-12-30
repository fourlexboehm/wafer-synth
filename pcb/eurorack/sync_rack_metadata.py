"""Keep native values and the final rack placement record aligned with the manifest."""
import json,subprocess,wx,pcbnew as p
from pathlib import Path
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text();parts={c['ref']:c for c in json.loads((ROOT/'component_manifest.json').read_text())}
for f in b.GetFootprints():
 if f.GetReference() in parts:f.SetValue(parts[f.GetReference()]['val'])
subprocess.run(['/Applications/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist',str(ROOT/'discrete.kicad_sch'),'-o',str(ROOT/'routing/discrete.net')],check=True,capture_output=True)
from import_session import synchronize_nc
synchronize_nc(b,ROOT/'routing/discrete.net')
b.BuildConnectivity();p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
from rack_interfaces import POWER_POSITIONS
positions={f.GetReference():[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()] for f in b.GetFootprints() if f.GetReference() in POWER_POSITIONS}
(ROOT/'routing/rack_placement.json').write_text(json.dumps(positions,indent=2)+'\n')
for f in b.GetFootprints():
 if f.GetReference() in parts:
  parts[f.GetReference()].update(pos=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],angle=f.GetOrientationDegrees())
(ROOT/'component_manifest.json').write_text(json.dumps(list(parts.values()),indent=2)+'\n')
