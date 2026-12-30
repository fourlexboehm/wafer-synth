"""Project routing profile for JLC3313 four-layer, 1 oz outer copper."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def apply():
    path=ROOT/'discrete.kicad_pro';settings=json.loads(path.read_text())
    net=settings['net_settings'];default=next(c for c in net['classes'] if c['name']=='Default')
    default.update(clearance=.1,track_width=.15,via_diameter=.45,via_drill=.2)
    classes={c['name']:c for c in net['classes']}
    for i,(name,width) in enumerate((('AnalogPower',.4),('DigitalPower',.25),('USB',.16)),1):
        c=classes.get(name,default.copy());c.update(name=name,track_width=width,priority=i,clearance=.15 if name in ('AnalogPower','USB') else .1)
        if name=='USB':c.update(diff_pair_width=.16,diff_pair_gap=.24)
        classes[name]=c
    net['classes']=list(classes.values())
    patterns=[('AnalogPower',n) for n in ('+12V_A','-12V_A','+5V_A','RACK_POS','RACK_NEG','RACK_POS_FUSED','RACK_NEG_FUSED')]+[('DigitalPower',n) for n in ('+3V3','+1V1','VBUS','+5V_D')]+[('USB',n) for n in ('D+','D-','USB_DP','USB_DM')]
    inner_file=ROOT/'routing/inner_signal_nets.json'
    if inner_file.exists():
        inner=json.loads(inner_file.read_text())
        distribution=default.copy();distribution.update(name='DigitalDistribution',track_width=.15,clearance=.1,priority=4)
        classes['DigitalDistribution']=distribution
        net['classes']=list(classes.values())
        patterns += [('DigitalDistribution',n) for n in inner if n not in {'+3V3','+5V_D'}]
    names={n for _,n in patterns};old=net.get('netclass_patterns') or []
    net['netclass_patterns']=[v for v in old if v['pattern'] not in names]+[{'netclass':c,'pattern':n} for c,n in patterns]
    settings['board']['design_settings']['rules'].update(min_clearance=.1,min_track_width=.1,min_via_diameter=.45,min_through_hole_diameter=.2,min_copper_edge_clearance=.3)
    path.write_text(json.dumps(settings,indent=2)+'\n')
