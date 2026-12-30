#!/usr/bin/env python3
"""Audit layer use, route sizes and critical analog net lengths.
Run with KiCad's bundled Python. This is a geometry audit, not a simulation.
"""
import collections, json
from pathlib import Path
import wx
import pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
tracks=[t for t in b.GetTracks() if not isinstance(t,p.PCB_VIA)]
vias=[t for t in b.GetTracks() if isinstance(t,p.PCB_VIA)]
assert tracks and vias, 'No routing to audit'
controller_nets=set(json.loads((ROOT/'routing/inner_signal_nets.json').read_text())) | {net for net in json.loads((ROOT/'connections.json').read_text())['U1'].values() if net and net not in {'USB_DP','USB_DM'}}
assert all(t.GetNetname()=='GND' or t.GetLayer() in (p.F_Cu,p.B_Cu) or (t.GetNetname() in controller_nets and t.GetLayer()==p.In2_Cu) for t in tracks), 'Signal on ground plane layer'
assert all(t.GetWidth() >= p.FromMM(.1) for t in tracks), 'Trace below routing minimum'
assert all(v.GetWidth(p.F_Cu)>=p.FromMM(.45) and v.GetDrillValue()>=p.FromMM(.2) for v in vias), 'Via below configured minimum'
by_net=collections.defaultdict(lambda:dict(length_mm=0,vias=0,min_width_mm=None,layers=set()))
for t in tracks:
 entry=by_net[t.GetNetname()];entry['length_mm']+=p.ToMM(t.GetLength());entry['layers'].add(b.GetLayerName(t.GetLayer()))
 width=p.ToMM(t.GetWidth());entry['min_width_mm']=width if entry['min_width_mm'] is None else min(width,entry['min_width_mm'])
for v in vias:by_net[v.GetNetname()]['vias']+=1
for entry in by_net.values():entry['layers']=sorted(entry['layers'])
critical={n:v for n,v in by_net.items() if n.startswith(('HOLD_','TCAP_','FC1A_','FC1B_','FC2A_','FC2B_','FC3A_','FC3B_','FC4A_','FC4B_')) or n in ('XIN','XOUT','XTAL_OUT','QSPI_SCLK')}
planes=[]
for z in b.Zones():
 assert z.GetNetname()=='GND' and z.GetLayer() in (p.In1_Cu,p.In2_Cu)
 assert z.IsFilled(), 'Unfilled ground plane'
 planes.append({'layer':b.GetLayerName(z.GetLayer()),'net':z.GetNetname(),'filled_area_mm2':z.CalculateFilledArea()/1e12})
assert len(planes)==2, 'Expected two ground plane zones'
report={'segments':len(tracks),'vias':len(vias),'minimum_track_width_mm':min(p.ToMM(t.GetWidth()) for t in tracks),'via_sizes_mm':sorted({(p.ToMM(v.GetWidth(p.F_Cu)),p.ToMM(v.GetDrillValue())) for v in vias}),'planes':planes,'critical_net_geometry':critical,'all_net_geometry':dict(by_net),'scope':'Conductor geometry, lengths and layer use. Does not establish oscillator/filter performance, hold droop, power integrity or production qualification.'}
(ROOT/'routing'/'geometry_audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(len(tracks),'segments;',len(vias),'vias; two filled GND planes; geometry minima pass')
