#!/usr/bin/env python3
"""Build separate RP2354A/COB carrier from the current discrete mechanical baseline.
Run with KiCad Python. Does not modify the source boards. Refuses routed output.
"""
import ast, csv, hashlib, json, math, re, shutil, sys, textwrap, uuid
from pathlib import Path
import pcbnew as p
import wx
APP=wx.App(False); wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/'eurorack'; CARRIER=ROOT.parent/'kicad'
LIB=Path('/Applications/KiCad.app/Contents/SharedSupport')
OUT=ROOT/'wafersynth.kicad_pcb'
if OUT.exists() and list(p.LoadBoard(str(OUT)).GetTracks()):
    raise RuntimeError('Refusing to replace routed output; archive it before rebuilding')
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'wafer-synth/chip-rack/'+s))
def q(s):return json.dumps(str(s))
# Reuse the established schematic serializer, without executing the source generator.
tree=ast.parse((SOURCE/'generate.py').read_text())
for node in tree.body:
    if isinstance(node,ast.ClassDef) and node.name=='DiscreteDesign':
        method=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name=='sch')
        serializer=textwrap.dedent(ast.get_source_segment((SOURCE/'generate.py').read_text(),method))
        serializer=serializer.replace('discrete','wafersynth').replace('DiscreteSynth','WaferSynth').replace('Discrete six-voice synth','Wafersynth six-voice carrier')
        serializer=serializer.replace('Six voices: SSI2131 -> waveform mux -> SSI2144 LPF -> SSI2164 VCA','Six voices in Wafersynth COB; stereo AC-coupled line outputs')
        serializer=serializer.replace('RP2354A + one DAC80501 + 3 muxes + 24 C0G hold capacitors + hybrid dual buffers','RP2354A + AHCT244 level translation + LM4040 2.5V reference')
        serializer=serializer.replace("step=105 if group=='controller' else 52","step=105 if group=='controller' else 110")
        serializer=serializer.replace('DRAFT C','CHIP A')
        exec(serializer,globals())
source=p.LoadBoard(str(SOURCE/'discrete.kicad_pcb'))
b=p.LoadBoard(str(SOURCE/'discrete.kicad_pcb'))
manifest=json.loads((SOURCE/'component_manifest.json').read_text())
groups=json.loads((SOURCE/'groups.json').read_text())
keep=set(sum([groups[g] for g in ['controller','panel_controls','rack_power','front_interfaces']],[]))
keep |= {'J11','C207','C209','C211','TP12','TP13','TP14','TP15'}
# Keep both rack rails protected for connector compatibility; no negative-rail load.
parts=[c for c in manifest if c['ref'] in keep]
fps={f.GetReference():f for f in b.GetFootprints()}
for f in list(b.GetFootprints()):
    if f.GetReference() not in keep and not f.GetReference().startswith('MH'):b.Delete(f)
# Start with a clean route except the already-qualified USB geometry.
for t in list(b.GetTracks()):
    if t.GetNetname() not in {'D+','D-','USB_DP','USB_DM'}:b.Delete(t)
for z in list(b.Zones()):b.Delete(z)
for d in list(b.GetDrawings()):
    if isinstance(d,p.PCB_TEXT):b.Delete(d)
# Keep only still-used GPIO functions and assign a hardware SPI0/clock interface.
mcu=next(c for c in parts if c['ref']=='U1')
old_gpio={'TUNE_1','TUNE_2','TUNE_3','TUNE_4','TUNE_5','TUNE_6','MUX_A0','MUX_A1','MUX_A2','HOLD_EN_0','HOLD_EN_1','HOLD_EN_2','WAVE_OE_N','DAC_SYNC_N','SPI_SCLK','SPI_MOSI','WAVE_LATCH','AUDIO_RUN'}
for pin,net in mcu['pins'].items():
    if net in old_gpio:mcu['pins'][pin]=None
# GPIO16 is occupied by the pot scanner; GPIO20 is the alternate SPI0 RX.
for pin,net in {'2':'SYNTH_CLK_3V3','3':'SYNTH_RST_3V3','28':'SYNTH_CS_3V3','29':'SYNTH_SCLK_3V3','31':'SYNTH_MOSI_3V3','32':'SYNTH_MISO_3V3'}.items():mcu['pins'][pin]=net
# Actual footprint poses are authoritative, not the older manifest positions.
for c in parts:
    fp=fps[c['ref']];c['pos']=[p.ToMM(fp.GetPosition().x),p.ToMM(fp.GetPosition().y)];c['angle']=fp.GetOrientationDegrees();c['side']='B' if fp.GetLayer()==p.B_Cu else 'F'

def net(name):
    n=b.FindNet(name)
    if n is None:n=p.NETINFO_ITEM(b,name);b.Add(n)
    return n

def add(ref,val,fpname,pins,pos,group='chip_interface',angle=0,names=None):
    lib,name=fpname.split(':')
    folder=CARRIER/'rp2040/WaferSynth.pretty' if lib=='WaferSynth' else LIB/'footprints'/(lib+'.pretty')
    fp=p.FootprintLoad(str(folder),name)
    assert fp,fpname
    fp.SetReference(ref);fp.SetValue(val);fp.SetPosition(mm(*pos));fp.SetOrientationDegrees(angle)
    b.Add(fp)
    fp.Flip(fp.GetPosition(),False)
    fp.Value().SetVisible(False);fp.Reference().SetLayer(p.B_Fab)
    fp.Reference().SetTextSize(mm(.7,.7));fp.Reference().SetTextThickness(p.FromMM(.1))
    fps[ref]=fp
    pins={str(k):v for k,v in pins.items()}
    for pad in fp.Pads():
        if pad.GetNumber():pins.setdefault(pad.GetNumber(),None)
    c=dict(ref=ref,val=val,fp=fpname,pins=pins,pos=list(pos),angle=fp.GetOrientationDegrees(),side='B',group=group,names={str(k):v for k,v in (names or {}).items()})
    parts.append(c)
    return c
R='Resistor_SMD:R_0603_1608Metric'; C='Capacitor_SMD:C_0603_1608Metric'
def resistor(ref,value,a,z,at,group='chip_interface',angle=0):return add(ref,value,R,{1:a,2:z},at,group,angle)
def capacitor(ref,value,a,z,at,group='chip_interface',bulk=False,angle=0):return add(ref,value,'Capacitor_SMD:C_1206_3216Metric' if bulk else C,{1:a,2:z},at,group,angle)
# Pin mapping comes from physical pads, never generic package signal names.
rows=list(csv.DictReader((CARRIER/'cob-pin-map.csv').open()))
rename={'CLK':'SYNTH_CLK_5V','RST_N':'SYNTH_RST_5V','CS_N':'SYNTH_CS_5V','SCLK':'SYNTH_SCLK_5V','MOSI':'SYNTH_MOSI_5V','MISO_5V':'SYNTH_MISO_5V','VREF':'SYNTH_VREF','IREF':'SYNTH_IREF'}
pins={r['Connector pin']:None if r['Carrier net']=='NC' else rename.get(r['Carrier net'],r['Carrier net']) for r in rows}
add('J20','Wafersynth COB / Run2 candidate / CHECK BOND MAP','WaferSynth:J1_COB_Mate_70',pins,(71,40),names={r['Connector pin']:r['Synth physical pad'] for r in rows})
# AHCT accepts 3.3V TTL-high and delivers full 5V to chip pads.
add('U70','SN74AHCT244PWR','Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm',
 {1:'GND',19:'GND',10:'GND',20:'+5V_D',2:'SYNTH_CLK_3V3',18:'CLK_DRV',4:'SYNTH_RST_3V3',16:'SYNTH_RST_5V',6:'SYNTH_CS_3V3',14:'SYNTH_CS_5V',8:'SYNTH_SCLK_3V3',12:'SCLK_DRV',11:'SYNTH_MOSI_3V3',9:'SYNTH_MOSI_5V',13:'GND',15:'GND',17:'GND',3:None,5:None,7:None},(57,40),names={1:'1OE_N',19:'2OE_N',10:'GND',20:'VCC',2:'1A1 CLK',18:'1Y1',4:'1A2 RESET',16:'1Y2',6:'1A3 CS',14:'1Y3',8:'1A4 SCLK',12:'1Y4',11:'2A1 MOSI',9:'2Y1',13:'2A2',15:'2A3',17:'2A4',3:'2Y4 NC',5:'2Y3 NC',7:'2Y2 NC'})
capacitor('C300','100n 16V X7R','+5V_D','GND',(55,34))
resistor('R300','33','CLK_DRV','SYNTH_CLK_5V',(61,35))
resistor('R301','33','SCLK_DRV','SYNTH_SCLK_5V',(61,38))
resistor('R302','10k','SYNTH_CLK_3V3','GND',(49,34))
resistor('R303','10k','SYNTH_RST_3V3','GND',(49,37))
resistor('R304','10k','SYNTH_CS_3V3','+3V3',(49,40))
resistor('R305','10k','SYNTH_SCLK_3V3','GND',(49,43))
resistor('R306','10k','SYNTH_MOSI_3V3','GND',(49,46))
# 1k/1.8k gives <=3.33V at 5.133V rail with 1% tolerances.
resistor('R307','1k 1%','SYNTH_MISO_5V','SYNTH_MISO_3V3',(60,44))
resistor('R308','1.8k 1%','SYNTH_MISO_3V3','GND',(60,47))
resistor('R309','390k 1%','SYNTH_IREF','GND',(79,43),'chip_reference')
resistor('R310','330 1%','+5V_A','SYNTH_VREF',(79,36),'chip_reference')
add('U71','LM4040A25IDBZR 2.5V','Package_TO_SOT_SMD:SOT-23',{1:'SYNTH_VREF',2:'GND',3:None},(84,36),'chip_reference',names={1:'CATHODE',2:'ANODE',3:'NC'})
capacitor('C301','10u 10V X7R','SYNTH_VREF','GND',(84,40),'chip_reference',True)
capacitor('C302','100n 16V X7R','SYNTH_VREF','GND',(84,43),'chip_reference')
for i,at in enumerate([(65,31),(72,31),(78,31),(64,48)]):capacitor('C'+str(303+i),'100n 16V X7R','+5V_A','GND',at)
capacitor('C307','10u 16V X7R','+5V_A','GND',(72,48),bulk=True)
# Line output matches the chip's published consumer-line target; no SSI gain stage.
for i,side in enumerate(['L','R']):
    y=67+i*6
    capacitor('C'+str(308+i),'10u 16V X7R','AUDIO_'+side+'_DC','LINE_'+side,(77,y),'chip_audio',True)
    resistor('R'+str(311+i),'100k','LINE_'+side,'GND',(82,y),'chip_audio')
for i,(name,at) in enumerate([('SYNTH_VREF',(89,36)),('SYNTH_IREF',(89,43)),('SYNTH_CLK_5V',(64,52)),('SYNTH_MISO_3V3',(57,52)),('AUDIO_L_DC',(72,67)),('AUDIO_R_DC',(72,73))]):
    add('TP'+str(30+i),name,'TestPoint:TestPoint_Pad_D1.5mm',{1:name},at,'chip_test')
# Reassign every pad, including intentional NCs, so no removed nets survive.
for c in parts:
    for pad in fps[c['ref']].Pads():
        name=c['pins'].get(pad.GetNumber())
        pad.SetNet(net(name) if name else net(''))
# Mark removed-net definitions harmless; they have no pads or copper.
for ref in keep:
    fps[ref].SetLocked(True)
for f in b.GetFootprints():
    if f.GetReference().startswith('MH'):f.SetLocked(True)
text=p.PCB_TEXT(b);text.SetText('WAFERSYNTH / RP2354A\nENGINEERING PROTOTYPE - VERIFY COB');text.SetPosition(mm(67,89));text.SetTextSize(mm(1,1));text.SetTextThickness(p.FromMM(.15));text.SetLayer(p.B_SilkS);text.SetMirrored(True);b.Add(text)
ROOT.mkdir(exist_ok=True);pretty=ROOT/'WaferSynth.pretty';pretty.mkdir(exist_ok=True)
for c in parts:
    fp=fps[c['ref']];name=c['ref']+'_'+c['fp'].split(':')[1];c['localfp']='WaferSynth:'+name
    clone=fp.Duplicate()
    if clone.GetLayer()==p.B_Cu:clone.Flip(clone.GetPosition(),False)
    clone.SetPosition(mm(0,0));clone.SetOrientationDegrees(0);clone.SetFPID(p.LIB_ID('WaferSynth',name))
    p.PCB_IO_KICAD_SEXPR().FootprintSave(str(pretty),clone)
for f in b.GetFootprints():
    if f.GetReference().startswith('MH'):
        name=f.GetFPID().GetLibItemName();shutil.copy2(SOURCE/'WaferSynth.pretty'/(str(name)+'.kicad_mod'),pretty/(str(name)+'.kicad_mod'))
p.SaveBoard(str(OUT),b)
# Generate coherent hierarchical schematic and update footprint instance paths.
class Layout:pass
design=Layout();design.parts=parts;design.groups={}
for c in parts:design.groups.setdefault(c['group'],[]).append(c)
sch(design,ROOT)
settings=json.loads((SOURCE/'discrete.kicad_pro').read_text());settings['meta']['filename']='wafersynth.kicad_pro'
settings['net_settings']['netclass_patterns']=[v for v in settings['net_settings'].get('netclass_patterns',[]) if v['netclass']!='DigitalDistribution']
settings['net_settings']['classes']=[v for v in settings['net_settings']['classes'] if v['name']!='DigitalDistribution']
settings['net_settings']['classes'][0].update(clearance=.1,track_width=.2,via_diameter=.5,via_drill=.25)
settings['board']['design_settings']['rules'].update(min_clearance=.1,min_track_width=.1,min_via_diameter=.45,min_through_hole_diameter=.2)
(ROOT/'wafersynth.kicad_pro').write_text(json.dumps(settings,indent=2)+'\n')
(ROOT/'fp-lib-table').write_text('(fp_lib_table (lib (name "WaferSynth") (type "KiCad") (uri "${KIPRJMOD}/WaferSynth.pretty") (options "") (descr "Bundled carrier footprints")))\n')
(ROOT/'connections.json').write_text(json.dumps({c['ref']:c['pins'] for c in parts},indent=2)+'\n')
(ROOT/'component_manifest.json').write_text(json.dumps(parts,indent=2)+'\n')
(ROOT/'groups.json').write_text(json.dumps({g:[c['ref'] for c in cs] for g,cs in design.groups.items()},indent=2)+'\n')
with (ROOT/'bom.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['Reference','Value','Footprint','Status']);w.writerows((c['ref'],c['val'],c['localfp'],'ENGINEERING PROTOTYPE') for c in parts)
shutil.copy2(CARRIER/'cob-pin-map.csv',ROOT/'cob-pin-map.csv')
for name in ['mechanical-draft.json','mounting-holes.json']:
    shutil.copy2(SOURCE/name,ROOT/name)
# Reuse connectivity checker on this independent design.
check=(SOURCE/'check.py').read_text().replace("ROOT/'discrete.kicad_pcb'","ROOT/'wafersynth.kicad_pcb'")
(ROOT/'check.py').write_text(check)
# Exact mechanical and retained-part pose evidence.
sourcefp={f.GetReference():f for f in source.GetFootprints()};actual=p.LoadBoard(str(OUT));newfp={f.GetReference():f for f in actual.GetFootprints()}
pose_errors=[]
for ref in sorted(keep|{r for r in sourcefp if r.startswith('MH')}):
    a,z=sourcefp[ref],newfp[ref]
    if a.GetPosition()!=z.GetPosition() or a.GetOrientationDegrees()!=z.GetOrientationDegrees() or a.GetLayer()!=z.GetLayer():pose_errors.append(ref)
assert not pose_errors,pose_errors
report={'source_board_sha256':hashlib.sha256((SOURCE/'discrete.kicad_pcb').read_bytes()).hexdigest(),'retained_pose_count':len(keep)+4,'pose_differences':pose_errors,'potentiometers':16,'outline_mm':[127,112],'mounting_holes':4,'components':len(parts),'status':'Placement built; routing/DRC pending; COB mapping provisional'}
(ROOT/'mechanical-compatibility.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
