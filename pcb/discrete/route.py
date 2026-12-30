#!/usr/bin/env python3
"""Prepare/export or import/fill the discrete board's Specctra routing.
Run using KiCad's bundled Python. Freerouting runs separately, locally.
"""
import argparse, json, re, shutil
from pathlib import Path
import wx
import pcbnew as p
app=wx.App(False)
wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'routing'
BOARD=ROOT/'discrete.kicad_pcb'
RAILS=['+12V_A','-12V_A','+5V_A']

def mm(x,y): return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def prepare():
    WORK.mkdir(exist_ok=True)
    b=p.LoadBoard(str(BOARD))
    assert not list(b.GetTracks()), 'Board already contains routes; use the preserved unrouted snapshot to restart'
    for suffix in ('kicad_pcb','kicad_pro'):
        snapshot=WORK/('unrouted.'+suffix)
        if not snapshot.exists():shutil.copy2(ROOT/('discrete.'+suffix),snapshot)
    settings=json.loads((ROOT/'discrete.kicad_pro').read_text())
    default=settings['net_settings']['classes'][0]
    default.update(clearance=.1,track_width=.2,via_diameter=.45,via_drill=.2)
    classes=[default]
    for name,width in [('AnalogPower',.4),('DigitalPower',.25),('USB',.16)]:
        c=default.copy();c.update(name=name,track_width=width,priority=len(classes),clearance=.15 if name in ('AnalogPower','USB') else .1,diff_pair_width=width if name=='USB' else .2,diff_pair_gap=.24 if name=='USB' else .2);classes.append(c)
    settings['net_settings']['classes']=classes
    settings['net_settings']['netclass_patterns']=[{'netclass':'AnalogPower','pattern':n} for n in RAILS]+[{'netclass':'DigitalPower','pattern':n} for n in ['+3V3','+1V1','VBUS']]+[{'netclass':'USB','pattern':n} for n in ['D+','D-','USB_DP','USB_DM']]
    settings['board']['design_settings']['rules'].update(min_clearance=.1,min_track_width=.1,min_via_diameter=.45,min_through_hole_diameter=.2,min_copper_edge_clearance=.5)
    (ROOT/'discrete.kicad_pro').write_text(json.dumps(settings,indent=2)+'\n')
    from route_usb import apply
    (WORK/'usb_route.json').write_text(json.dumps(apply(b),indent=2)+'\n')
    ground_planes(b)
    p.SaveBoard(str(BOARD),b)
    (ROOT/'discrete.kicad_pro').write_text(json.dumps(settings,indent=2)+'\n')
    shutil.copy2(BOARD,WORK/'prerouted.kicad_pcb')
    # Reload after saving so native DSN export uses the current project classes.
    # Keep plane polygons: a power-layer declaration without a plane is treated
    # as a signal layer by Freerouting.
    b=p.LoadBoard(str(BOARD))
    assert p.ExportSpecctraDSN(b,str(WORK/'discrete.dsn'))
    path=WORK/'discrete.dsn';s=path.read_text()
    assert 'Via[0-3]_450:200_um' in s, 'Small via padstack absent'
    assert '(plane GND' in s, 'Ground planes absent in native export'
    # Explicit per-class layer restrictions keep routing on the outer layers.
    # Plane pours are regenerated in KiCad after import; omitting them here
    # permits automatic antipads around non-ground through vias.
    s=re.sub(r'^\s*\(plane GND .*\)\s*$', '',s,flags=re.M)
    s=s.replace('(type power)','(type signal)')
    s=s.replace('(circuit\n','(circuit\n        (use_layer F.Cu B.Cu)\n')
    path.write_text(s)
    print('Prepared',path)

def ground_planes(b):
    for z in list(b.Zones()):b.Delete(z)
    net=b.FindNet('GND')
    for layer in (p.In1_Cu,p.In2_Cu):
        z=p.ZONE(b);z.SetLayer(layer);z.SetNet(net);z.SetLocalClearance(p.FromMM(.2));z.SetMinThickness(p.FromMM(.2));z.SetPadConnection(p.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(0);z.SetMinIslandArea(10**12)
        outline=z.Outline();outline.NewOutline()
        for x,y in [(.5,.5),(189.5,.5),(189.5,189.5),(.5,189.5)]:outline.Append(int(p.FromMM(x)),int(p.FromMM(y)))
        b.Add(z)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones())

def finish(session,fixed_board=None,preserve_all_fixed=False):
    project_text=(ROOT/'discrete.kicad_pro').read_text()
    from import_session import import_routes, synchronize_nc, strip_routing
    template=WORK/'placement-template.kicad_pcb'
    template.write_text(strip_routing(BOARD.read_text()))
    b=p.LoadBoard(str(template))
    import_routes(b,session)
    if fixed_board:
        fixed=p.LoadBoard(str(fixed_board))
        count=0
        for item in fixed.GetTracks():
            if item.GetNetname() in {'D+','D-','USB_DP','USB_DM'}:continue
            if not preserve_all_fixed and item.GetNetname()!='GND':continue
            clone=item.Duplicate();clone.SetParent(b);clone.SetNet(b.FindNet(item.GetNetname()));b.Add(clone);count+=1
        print('Preserved',count,'fixed ground segments/vias')
    import subprocess
    netlist=WORK/'discrete.net'
    subprocess.run(['/Applications/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist',str(ROOT/'discrete.kicad_sch'),'-o',str(netlist)],check=True,capture_output=True)
    synchronize_nc(b,netlist)
    assert all(t.GetNetname()=='GND' or (t.GetNetname() in {net for net in json.loads((ROOT/'connections.json').read_text())['U1'].values() if net and net not in {'USB_DP','USB_DM'}} and t.GetLayer()==p.In2_Cu) or t.GetLayer() in (p.F_Cu,p.B_Cu) for t in b.GetTracks() if not isinstance(t,p.PCB_VIA)), 'Signal route on reserved ground plane'
    from route_usb import apply
    (WORK/'usb_route.json').write_text(json.dumps(apply(b),indent=2)+'\n')
    ground_planes(b)
    for drawing in list(b.GetDrawings()):
        if isinstance(drawing,p.PCB_TEXT) and drawing.GetLayer()==p.F_SilkS:b.Delete(drawing)
    labels=[('DISCRETE SYNTH / RP2354A PROTOTYPE',95,189),('CONTROLLER',32,41),('CONTROL LOGIC',96,41),('DAC / REFERENCE',158,41)]
    labels += [('HOLD BANK '+str(i),33+i*62,73) for i in range(3)]
    labels += [('VOICE '+str(v),33+((v-1)%3)*62,76+((v-1)//3)*42) for v in range(1,7)]
    labels += [('ANALOG POWER',31,160),('VCA / STEREO OUTPUT',123,160)]
    labels += [(text,16,165+i*2.54) for i,text in enumerate(('+12V','GND','-12V','+5V'))]
    labels += [(text,187,170+i*2.54) for i,text in enumerate(('L','GND','R'))]
    if 'panel_controls' in json.loads((ROOT/'groups.json').read_text()):
        labels=[('DISCRETE SYNTH / RP2354A / 16 POTS',95,189)]
    for text,x,y in labels:
        label=p.PCB_TEXT(b);label.SetText(text);label.SetPosition(mm(x,y));label.SetTextSize(mm(1,1));label.SetTextThickness(p.FromMM(.15));label.SetLayer(p.F_SilkS);b.Add(label)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(BOARD),b)
    (ROOT/'discrete.kicad_pro').write_text(project_text)
    from routing_rules import apply as apply_rules
    apply_rules()
    totals={}
    for t in b.GetTracks():
        n=t.GetNetname();entry=totals.setdefault(n,{'length_mm':0,'vias':0})
        if isinstance(t,p.PCB_VIA):entry['vias']+=1
        else:entry['length_mm']+=p.ToMM(t.GetLength())
    report={'track_segments':sum(not isinstance(t,p.PCB_VIA) for t in b.GetTracks()),'vias':sum(isinstance(t,p.PCB_VIA) for t in b.GetTracks()),'net_route_totals':totals,'copper_layers':['F.Cu signals/power','In1.Cu GND','In2.Cu GND fill plus controller escapes','B.Cu signals/power']}
    (WORK/'route_stats.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['track_segments'],'segments;',report['vias'],'vias; ground planes filled')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','finish']);parser.add_argument('--session',type=Path,default=WORK/'discrete.ses');parser.add_argument('--fixed-board',type=Path);parser.add_argument('--preserve-all-fixed',action='store_true');args=parser.parse_args()
    if args.action=='prepare':prepare()
    else:finish(args.session,args.fixed_board,args.preserve_all_fixed)
