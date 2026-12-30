#!/usr/bin/env python3
"""Rebuild the discrete synth KiCad engineering draft; overwrites generated files.
Run with KiCad's bundled Python. Based on the local carrier generator.
"""
import csv, json, math, re, uuid, sys
from pathlib import Path
import pcbnew as p
import wx
APP = wx.App(False)
wx.Log.EnableLogging(False)
ROOT = Path(__file__).resolve().parent
existing = ROOT/'discrete.kicad_pcb'
if '--schematic-only' not in sys.argv and existing.exists() and list(p.LoadBoard(str(existing)).GetTracks()):
    raise RuntimeError('Refusing to overwrite a routed board. Preserve it and remove the PCB before regenerating.')
LIB = Path('/Applications/KiCad.app/Contents/SharedSupport')
RFP='Resistor_SMD:R_0603_1608Metric'
CFP='Capacitor_SMD:C_0603_1608Metric'
def uid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'wafer-synth/'+name))

def q(s): return json.dumps(str(s))

def parse(s):
    ts=iter(re.findall(r'"(?:\\.|[^"\\])*"|[^\s()]+|[()]', s))
    def rec():
        a=[]
        for t in ts:
            if t==')': return a
            a.append(rec() if t=='(' else json.loads(t) if t.startswith('"') else t)
        return a
    assert next(ts)=='('
    return rec()

def children(a,k): return [x for x in a if isinstance(x,list) and x and x[0]==k]

def one(a,k): return next(iter(children(a,k)),None)

def mm(x,y): return p.VECTOR2I(p.FromMM(x),p.FromMM(y))

def source_pins(lib,name):
    tree=parse((LIB/'symbols'/f'{lib}.kicad_sym').read_text())
    s=next(x for x in children(tree,'symbol') if x[1]==name)
    if one(s,'extends'): return source_pins(lib,one(s,'extends')[1])
    return {one(a,'number')[1]:one(a,'name')[1] for sub in children(s,'symbol') for a in children(sub,'pin')}

class Design:
 def __init__(self,name,w,h): self.name=name; self.w=w; self.h=h; self.parts=[]
 def add(self,ref,val,fp,pins,pos,names=None,angle=0):
    self.parts.append(dict(ref=ref,val=val,fp=fp,pins={str(k):v for k,v in pins.items()},names={str(k):v for k,v in (names or {}).items()},pos=pos,angle=angle))
 def r(self,ref,val,a,b,pos): self.add(ref,val,RFP,{1:a,2:b},pos)
 def c(self,ref,val,a,b,pos,bulk=False): self.add(ref,val,'Capacitor_SMD:C_1206_3216Metric' if bulk else CFP,{1:a,2:b},pos)
 def write(self):
    out=ROOT; out.mkdir(exist_ok=True)
    b=p.BOARD(); b.SetCopperLayerCount(4)
    nets={n for c in self.parts for n in c['pins'].values() if n}
    nd={}
    for n in sorted(nets): a=p.NETINFO_ITEM(b,n); b.Add(a); nd[n]=a
    footprints={}
    for c in self.parts:
        if c['fp']=='WaferSynth:COB_Mate_70': fp=geom_fp(b,'COB_Mate_70',matepads)
        elif c['fp']=='WaferSynth:Teensy36_Socket':
            pads=[(str(i+1),x,y*2.54,1.8,1.8,'thru_hole',1,0) for i,(x,y) in enumerate([(0,j) for j in range(24)]+[(15.24,j) for j in range(24)])]
            fp=geom_fp(b,'Teensy36_Socket',pads)
        else:
            lib,foot=c['fp'].split(':'); fp=p.FootprintLoad(str(ROOT/'WaferSynth.pretty' if lib=='WaferSynth' else LIB/'footprints'/(lib+'.pretty')),foot)
            if not fp: raise RuntimeError(c['fp'])
        fp.SetReference(c['ref']); fp.SetValue(c['val']); fp.SetPosition(mm(*c['pos'])); fp.SetOrientationDegrees(c['angle'])
        actual={a.GetNumber() for a in fp.Pads() if a.GetNumber()}
        assert set(c['pins']).issubset(actual), (c['ref'],set(c['pins'])-actual)
        # Unused footprint pads are explicit NC in the schematic.
        for num in actual: c['pins'].setdefault(num,None)
        for a in fp.Pads():
            if c['pins'].get(a.GetNumber()): a.SetNet(nd[c['pins'][a.GetNumber()]])
        
        if self.name=='rp2040' and c['ref']=='R13': fp.Reference().SetPosition(mm(c['pos'][0]+3.5,c['pos'][1]+1))
        if self.name=='rp2040' and c['ref']=='C22': fp.Reference().SetPosition(mm(37,35.3))
        fp.Reference().SetTextSize(mm(0.8,0.8)); fp.Reference().SetTextThickness(p.FromMM(.12))
        fp.Value().SetVisible(False)
        fp.Reference().SetLayer(p.F_Fab)
        b.Add(fp); footprints[c['ref']]=fp
    for start,end in [((0,0),(self.w,0)),((self.w,0),(self.w,self.h)),((self.w,self.h),(0,self.h)),((0,self.h),(0,0))]:
        s=p.PCB_SHAPE(); s.SetShape(p.SHAPE_T_SEGMENT); s.SetStart(mm(*start)); s.SetEnd(mm(*end)); s.SetLayer(p.Edge_Cuts); s.SetWidth(p.FromMM(.05)); b.Add(s)
    for x,y in [(35,4),(self.w-4,4),(4,self.h-4),(self.w-4,self.h-4)]:
        fp=p.FootprintLoad(str(LIB/'footprints'/'MountingHole.pretty'),'MountingHole_3.2mm_M3'); fp.SetPosition(mm(x,y)); fp.SetReference('H'+str(len(footprints)+1)); fp.SetAttributes(p.FP_BOARD_ONLY | p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES); fp.Value().SetVisible(False); fp.Reference().SetVisible(False); b.Add(fp); footprints[fp.GetReference()]=fp
    t=p.PCB_TEXT(b); t.SetText('DISCRETE SYNTH '+self.name.upper()+'\nPLACEMENT DRAFT - DO NOT FAB'); t.SetPosition(mm(24 if self.name=='rp2040' else 24,self.h-3)); t.SetTextSize(mm(.8,.8)); t.SetTextThickness(p.FromMM(.12)); t.SetLayer(p.F_SilkS); b.Add(t)
    b.BuildConnectivity(); p.SaveBoard(str(out/(self.name+'.kicad_pcb')),b)
    # Bundle every used footprint; the projects do not rely on machine-specific libraries.
    pretty=out/'WaferSynth.pretty'; pretty.mkdir(exist_ok=True)
    for c in self.parts:
        fp=footprints[c['ref']].Duplicate(); fp.SetPosition(mm(0,0)); fp.SetOrientationDegrees(0)
        name=c['ref']+'_'+c['fp'].split(':')[1]; fp.SetFPID(p.LIB_ID('WaferSynth',name)); p.PCB_IO_KICAD_SEXPR().FootprintSave(str(pretty),fp)
        c['localfp']='WaferSynth:'+name
    (out/'fp-lib-table').write_text('(fp_lib_table (lib (name "WaferSynth") (type "KiCad") (uri "${KIPRJMOD}/WaferSynth.pretty") (options "") (descr "Bundled placement draft footprints")))\n')
    (out/(self.name+'.kicad_pro')).write_text(json.dumps({'meta':{'filename':self.name+'.kicad_pro','version':1},'net_settings':{'classes':[{'name':'Default','clearance':.15,'track_width':.25,'via_diameter':.6,'via_drill':.3}]},'board':{'design_settings':{'rules':{'min_clearance':.15,'min_track_width':.15,'min_via_diameter':.6,'min_through_hole_diameter':.3}}}},indent=2)+'\n')
    self.sch(out)
    (out/'sourcing').mkdir(exist_ok=True)
    with (out/'sourcing'/'bom.csv').open('w') as f:
        w=csv.writer(f); w.writerow(['Reference','Value','Footprint','Status']); w.writerows((c['ref'],c['val'],c['localfp'],'DRAFT') for c in self.parts)
    (out/'connections.json').write_text(json.dumps({c['ref']:c['pins'] for c in self.parts},indent=2)+'\n')


SO8='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
SO16='Package_SO:SOIC-16_3.9x9.9mm_P1.27mm'
TSS16='Package_SO:TSSOP-16_4.4x5mm_P0.65mm'
TSS14='Package_SO:TSSOP-14_4.4x5mm_P0.65mm'
OPA2={1:'OUT_A',2:'IN_A-',3:'IN_A+',4:'V-',5:'IN_B+',6:'IN_B-',7:'OUT_B',8:'V+'}
OPA4={1:'OUT_A',2:'IN_A-',3:'IN_A+',4:'V+',5:'IN_B+',6:'IN_B-',7:'OUT_B',8:'OUT_C',9:'IN_C-',10:'IN_C+',11:'V-',12:'IN_D+',13:'IN_D-',14:'OUT_D'}
OSC={1:'SAW_OUT',2:'PULSE_OUT',3:'PWM_CTRL',4:'TRI_OUT',5:'HF_TRACK',6:'EXPO_FREQ',7:'V-',8:'TCAP',9:'GND',10:'HARD_SYNC',11:'SOFT_SYNC',12:'LIN_FREQ',13:'EXPO_SCALE',14:'VREF',15:'BW_COMP',16:'V+'}
MUX=source_pins('Analog_Switch','TMUX1108PW')
FILTER=source_pins('Audio','SSI2144')
VCA=source_pins('Audio','SSI2164')


class DiscreteDesign(Design):
 def __init__(self):
    super().__init__('discrete',300,190)
    self.group='controller'; self.counts={'U':10,'R':30,'C':30,'J':10,'TP':10,'Q':1}
    self.groups={}; self.origins={}
 def section(self,name,origin):
    self.group=name; self.origins[name]=origin; self.groups.setdefault(name,[])
 def add(self,ref,val,fp,pins,pos,names=None,angle=0):
    super().add(ref,val,fp,pins,pos,names,angle)
    self.parts[-1]['group']=self.group
    self.groups.setdefault(self.group,[]).append(self.parts[-1])
 def part(self,prefix,val,fp,pins,names=None,pos=None):
    ref=prefix+str(self.counts[prefix]); self.counts[prefix]+=1
    if pos is None:
        x,y=self.origins[self.group]; i=len(self.groups[self.group])
        cols=8 if self.group=='vca_and_output' else 10
        tray=36 if self.group=='vca_and_output' else 24
        pos=(x+5+(i%cols)*5,y+tray+(i//cols)*4)
    self.add(ref,val,fp,pins,pos,names)
    return ref
 def resistor(self,val,a,b):return self.part('R',val,RFP,{1:a,2:b})
 def capacitor(self,val,a,b,bulk=False):return self.part('C',val,'Capacitor_SMD:C_1206_3216Metric' if bulk else CFP,{1:a,2:b})
 def decouple(self,plus='+12V_A',minus='-12V_A'):
    self.capacitor('100n 25V X7R',plus,'GND')
    if minus!='GND':self.capacitor('100n 25V X7R',minus,'GND')
 def sch(self,out):
    """One independently editable sheet per subsystem; labels join across sheets."""
    root=uid('discrete/sch'); sheets=[]; paths={}
    for idx,(group,parts) in enumerate(self.groups.items()):
        sheetid=uid('discrete/sheet/'+group); subroot=uid('discrete/sch/'+group)
        syms=[]; instances=[]; wiring=[]
        cols=4 if group=='controller' else 6
        step=105 if group=='controller' else 52
        for i,c in enumerate(parts):
            ref=c['ref']; key='DiscreteSynth:'+ref; bomflag='no' if ref.startswith('TP') else 'yes'
            ns=sorted(c['pins'],key=lambda v:(not v.isdigit(),int(v) if v.isdigit() else v))
            half=math.ceil(len(ns)/2); h=max(5.08,(half+1)*2.54); w=22.86
            x=65+(i%cols)*(175 if cols==4 else 125); y=(80 if i//cols==0 else 180+(i//cols-1)*50) if group=='controller' else 80+(i//cols)*step
            pins=[]
            body=f'(rectangle (start {-w/2} {h/2}) (end {w/2} {-h/2}) (stroke (width 0.254) (type default)) (fill (type background)))'
            for j,num in enumerate(ns):
                side=int(j>=half); row=j if not side else j-half
                py=h/2-2.54*(row+1); px=(-w/2-5.08) if not side else w/2+5.08
                pins.append(f'(pin passive line (at {px} {py} {0 if not side else 180}) (length 5.08) (name {q(c["names"].get(num,num))} (effects (font (size 0.9 0.9)))) (number {q(num)} (effects (font (size 0.9 0.9)))))')
                ax=x+px; ay=y-py; net=c['pins'][num]; keyuuid='discrete/'+ref+'/'+num
                if net:
                    ex=ax+(-5.08 if not side else 5.08)
                    wiring.append(f'(wire (pts (xy {ax} {ay}) (xy {ex} {ay})) (stroke (width 0) (type default)) (uuid {q(uid(keyuuid+"wire"))}))')
                    wiring.append(f'(global_label {q(net)} (shape bidirectional) (at {ex} {ay} {0 if not side else 180}) (effects (font (size 0.9 0.9)) (justify {"right" if not side else "left"})) (uuid {q(uid(keyuuid+"label"))}))')
                else:wiring.append(f'(no_connect (at {ax} {ay}) (uuid {q(uid(keyuuid+"nc"))}))')
            syms.append(f'(symbol {q(key)} (pin_names (offset 0.508)) (in_bom {bomflag}) (on_board yes) (property "Reference" {q(ref[0])} (at 0 0 0) (effects (font (size 1.27 1.27)))) (property "Value" {q(c["val"])} (at 0 0 0) (effects (font (size 1.27 1.27)))) (symbol {q(ref+"_0_1")} {body}) (symbol {q(ref+"_1_1")} {" ".join(pins)}))')
            props=''.join(f'(property {q(k)} {q(v)} (at {x} {y-h/2-3-n*2.54} 0) (effects (font (size 1.0 1.0)){" (hide yes)" if k=="Footprint" else ""}))' for n,(k,v) in enumerate([('Reference',ref),('Value',c['val']),('Footprint',c['localfp'])]))
            symbolid=uid('discrete/'+ref); path='/'+root+'/'+sheetid
            paths[ref]=path+'/'+symbolid
            instances.append(f'(symbol (lib_id {q(key)}) (at {x} {y} 0) (unit 1) (in_bom {bomflag}) (on_board yes) (dnp no) (uuid {q(symbolid)}) {props} (instances (project "discrete" (path {q(path)} (reference {q(ref)}) (unit 1)))))')
        note='ENGINEERING PROTOTYPE - pin-labelled passive symbols; bench validation required'
        (out/(group+'.kicad_sch')).write_text(f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {q(subroot)}) (paper "A1") (title_block (title {q("Discrete six-voice synth / "+group)}) (rev "DRAFT C") (comment 1 {q(note)})) (lib_symbols {" ".join(syms)}) {" ".join(instances+wiring)} (embedded_fonts no))\n')
        x=30+(idx%3)*85;y=55+(idx//3)*35
        sheets.append(f'(sheet (at {x} {y}) (size 70 22) (stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid {q(sheetid)}) (property "Sheetname" {q(group)} (at {x} {y-1} 0) (effects (font (size 1.27 1.27)) (justify left bottom))) (property "Sheetfile" {q(group+".kicad_sch")} (at {x} {y+23} 0) (effects (font (size 1.27 1.27)) (justify left top))) (instances (project "discrete" (path {q("/"+root)} (page {q(idx+2)})))))')
    texts=[]
    for i,line in enumerate(['Six voices: SSI2131 -> waveform mux -> SSI2144 LPF -> SSI2164 VCA', 'RP2354A + one DAC80501 + 3 muxes + 24 C0G hold capacitors + hybrid dual buffers', 'Eurorack +/-12V input with protection and local 5V conversion. Rack powers MCU; USB VBUS sense only.', 'Engineering prototype. Bench validation required. See README.md.']):
        texts.append(f'(text {q(line)} (at 25 {20+i*5} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid {q(uid("discrete/title/"+str(i)))}))')
    (out/'discrete.kicad_sch').write_text(f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {q(root)}) (paper "A3") (title_block (title "Discrete six-voice synth") (rev "DRAFT C")) (lib_symbols) {" ".join(sheets+texts)} (sheet_instances (path "/" (page "1"))) (embedded_fonts no))\n')
    board=p.LoadBoard(str(out/'discrete.kicad_pcb'))
    for fp in board.GetFootprints():
        c=next((c for c in self.parts if c['ref']==fp.GetReference()),None)
        if c:
            fp.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]))
            fp.SetPath(p.KIID_PATH(paths[c['ref']]))
    p.SaveBoard(str(out/'discrete.kicad_pcb'),board)


d=DiscreteDesign()
d.section('controller',(0,0))
# Reuse the existing onboard controller, excluding its COB carrier circuitry.
carrier=ROOT.parent/'kicad'/'rp2040'
oldmanifest=json.loads((carrier/'connections.json').read_text())
oldboard=p.LoadBoard(str(carrier/'rp2040.kicad_pcb'))
oldpos={fp.GetReference():(p.ToMM(fp.GetPosition().x),p.ToMM(fp.GetPosition().y)) for fp in oldboard.GetFootprints()}
refs={'U1','U4','SW1','SW2','Y1','J3','J4'}|{'R'+str(i) for i in range(10,18)}|{'C'+str(i) for i in range(10,25)}
for row in csv.DictReader((carrier/'bom.csv').open()):
    ref=row['Reference']
    if ref not in refs:continue
    pins=oldmanifest[ref].copy()
    fp=row['Footprint'].split(':')[1][len(ref)+1:]
    lib=next(path.name[:-7] for path in (LIB/'footprints').glob('*.pretty') if (path/(fp+'.kicad_mod')).exists())
    if ref=='U1':
        names=source_pins('MCU_RaspberryPi','RP2350A')
        pins={n:None for n in names}
        supplies={'IOVDD':'+3V3','QSPI_IOVDD':'+3V3','USB_OTP_VDD':'+3V3',
                  'ADC_AVDD':'+3V3','VREG_AVDD':'+3V3','VREG_VIN':'+3V3',
                  'DVDD':'+1V1','GND':'GND','VREG_PGND':'GND','VREG_FB':'GND',
                  'RUN':'RUN','USB_DM':'USB_DM','USB_DP':'USB_DP',
                  '~{QSPI_SS}':'QSPI_SS','XIN':'XIN','XOUT':'XOUT',
                  'SWCLK':'SWCLK','SWDIO':'SWDIO'}
        for n,name in names.items():pins[n]=supplies.get(name)
        gpio={0:'TUNE_1',1:'TUNE_2',2:'TUNE_3',3:'TUNE_4',26:'TUNE_5',5:'TUNE_6',6:'MUX_A0',7:'MUX_A1',8:'MUX_A2',9:'HOLD_EN_0',10:'HOLD_EN_1',11:'HOLD_EN_2',20:'WAVE_LATCH',13:'WAVE_OE_N',17:'DAC_SYNC_N',18:'SPI_SCLK',19:'SPI_MOSI',22:'AUDIO_RUN',14:'POT_S0',15:'POT_S1',16:'POT_S2',21:'POT_S3',27:'POT_ADC'}
        for g,net in gpio.items():pins[next(n for n,name in names.items() if name.split('/')[0]=='GPIO'+str(g))]=net
        lib='Package_DFN_QFN';fp='QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm'
        row['Value']='RP2354A 2MB in-package flash'
    elif ref=='Y1':
        row['Value']='ABM8-272-T3 12MHz CL10pF';names={}
    elif ref in ('C10','C11'):
        row['Value']='15p C0G 5% 50V';names={}
    else:names={}
    d.add(ref,row['Value'],lib+':'+fp,pins,oldpos[ref],names,angle=90 if ref=='J4' else 0)

# External 1.1V core supply: RP2350 datasheet section 6.3.7, Figure 21.
d.add('U2','TLV74311PDBVR 1.1V core LDO','Package_TO_SOT_SMD:SOT-23-5',{1:'+3V3',2:'GND',3:'+3V3',4:None,5:'+1V1'},(39,22),{1:'IN',2:'GND',3:'EN',4:'NC',5:'OUT'})
d.c('C25','4.7u 16V X5R 10%','+3V3','GND',(32,18))
d.c('C26','4.7u 16V X5R 10%','+1V1','GND',(36,22))
d.c('C27','4.7u 16V X5R 10%','+3V3','GND',(42,22))
d.c('C28','100n 10V X7R 10%','+1V1','GND',(22,18))

d.section('control_logic',(5,42))
outputs=['WAVE_'+str(v)+'_'+str(bit) for v in range(1,7) for bit in [0,1]]
for i in range(2):
    pins={14:'SPI_MOSI' if i==0 else 'SHIFT_CHAIN',11:'SPI_SCLK',10:'RUN',12:'WAVE_LATCH',13:'WAVE_OE_N',16:'+3V3',8:'GND',9:'SHIFT_CHAIN' if i==0 else None}
    for j,pin in enumerate([15,1,2,3,4,5,6,7]):pins[pin]=outputs[i*8+j] if i*8+j<len(outputs) else None
    d.part('U','SN74HC595PW',TSS16,pins,source_pins('74xx','74HC595'),(15+i*15,60))
    d.decouple('+3V3','GND')
d.resistor('10k','WAVE_OE_N','+3V3')
d.resistor('10k','WAVE_LATCH','GND')
d.resistor('10k','DAC_SYNC_N','+3V3')
for i in range(3):d.resistor('10k','HOLD_EN_'+str(i),'GND')
d.resistor('10k','AUDIO_RUN','GND')
d.part('U','SN74LVC14APW',TSS14,{1:'PULSE_1',2:'TUNE_1',3:'PULSE_2',4:'TUNE_2',5:'PULSE_3',6:'TUNE_3',7:'GND',8:'TUNE_4',9:'PULSE_4',10:'TUNE_5',11:'PULSE_5',12:'TUNE_6',13:'PULSE_6',14:'+3V3'},pos=(48,48))
d.decouple('+3V3','GND')

d.section('dac_reference',(65,0))
d.part('U','DAC80501ZDGSR 16-bit','Package_SO:TSSOP-10_3x3mm_P0.5mm',{1:'+5V_A',2:'DAC_RAW',3:None,4:'GND',5:'GND',6:'SPI_SCLK',7:'DAC_SYNC_N',8:'SPI_MOSI',9:None,10:'VREF_RAW'}, {1:'VDD',2:'VOUT',3:'NC',4:'AGND',5:'SPI2C',6:'SCLK',7:'SYNC_N',8:'SDIN',9:'NC',10:'VREFIO'},pos=(78,10))
d.decouple('+5V_A','GND');d.capacitor('1u 50V X5R 10%','VREF_RAW','GND')
d.part('U','OPA2192IDR DAC and reference buffers',SO8,{1:'DAC_DRIVE',2:'DAC_DRIVE',3:'DAC_RAW',4:'-12V_A',5:'VREF_RAW',6:'VREF_2V5',7:'VREF_2V5',8:'+12V_A'},OPA2,(95,10))
d.decouple();d.resistor('100R','DAC_DRIVE','DAC_BUS')
d.resistor('10k','VREF_2V5','PWM_1V25');d.resistor('10k','PWM_1V25','GND');d.capacitor('100n 50V X7R 10%','PWM_1V25','GND')
d.part('TP','DAC_BUS','TestPoint:TestPoint_Pad_D1.5mm',{1:'DAC_BUS'})
d.part('TP','VREF_2V5','TestPoint:TestPoint_Pad_D1.5mm',{1:'VREF_2V5'})

bufferchannels=[(1,2,3),(7,6,5),(8,9,10),(14,13,12)]
for bank in range(3):
    x=110+bank*45
    d.section('hold_bank_'+str(bank),(x,0))
    pins={1:'MUX_A0',16:'MUX_A1',15:'MUX_A2',2:'HOLD_EN_'+str(bank),3:'GND',14:'GND',13:'+5V_A',8:'DAC_BUS'}
    entries=[]
    for v in [bank*2+1,bank*2+2]:
        for typ in ['PITCH','CUTOFF','RES','AMP']:entries.append((v,typ))
    for pin,(v,typ) in zip([4,5,6,7,12,11,10,9],entries):pins[pin]='HOLD_'+typ+'_'+str(v)
    d.part('U','TMUX1108PWR hold demux',TSS16,pins,MUX,(x+8,9));d.decouple('+5V_A','GND')
    for j,v in enumerate([bank*2+1,bank*2+2]):
        pins={4:'+12V_A',11:'-12V_A'}
        for typ,(o,n,pin) in zip(['PITCH','CUTOFF','RES','AMP'],bufferchannels):
            output=typ+'_CV_'+str(v);hold='HOLD_'+typ+'_'+str(v)
            pins[o]=output;pins[pin]=hold
            if typ in ['PITCH','AMP']:
                fb=typ+'_FB_'+str(v);pins[n]=fb
                d.resistor('14k 0.1%' if typ=='PITCH' else '3.20k 0.1%',output,fb)
                d.resistor('10k 0.1%',fb,'GND')
            else:pins[n]=output
            d.capacitor('10n C0G 2% 25V',hold,'GND')
        d.part('U','OPA4192IPWR hold buffers',TSS14,pins,OPA4,(x+8+j*16,19));d.decouple()

vca_inputs={};vca_controls={};vca_outputs={}
for v in range(1,7):
    x=((v-1)%3)*85; y=80+((v-1)//3)*50
    d.section('voice_'+str(v),(x,y))
    def n(name):return name+'_'+str(v)
    d.part('U','SSI2131SS-TU',SO16,{1:n('SAW'),2:n('PULSE'),3:'PWM_1V25',4:n('TRI'),5:n('HF_TRACK'),6:n('EXPO'),7:'-12V_A',8:n('TCAP'),9:'GND',10:'GND',11:None,12:n('LIN_FREQ'),13:n('EXPO_SCALE'),14:'VREF_2V5',15:n('BW_COMP'),16:'+5V_A'},OSC,(x+12,y+9))
    d.decouple('+5V_A','-12V_A')
    d.capacitor('3.9n C0G 2% 25V',n('TCAP'),'GND')
    d.resistor('49.9k 0.1%',n('PITCH_CV'),n('EXPO'))
    d.resistor('26.7k 0.1%','VREF_2V5',n('EXPO_SCALE'))
    d.resistor('499k 0.1%','VREF_2V5',n('LIN_FREQ'))
    d.resistor('267k 1%',n('HF_TRACK'),n('EXPO'))
    d.resistor('4.30k 1%',n('HF_TRACK'),'GND')
    d.resistor('270R',n('BW_COMP'),n('BW_RC'));d.capacitor('10n C0G',n('BW_RC'),'GND')
    pins={1:'WAVE_'+str(v)+'_0',10:'WAVE_'+str(v)+'_1',2:n('TRI'),9:n('SAW'),4:n('PULSE'),7:'GND',3:'GND',5:'+3V3',6:'+5V_A',8:n('WAVE_OUT')}
    d.part('U','TMUX1204DGSR waveform selector','Package_SO:TSSOP-10_3x3mm_P0.5mm',pins,{1:'A0',10:'A1',2:'S1',9:'S2',4:'S3',7:'S4',3:'GND',5:'EN',6:'VDD',8:'D'},(x+28,y+9));d.decouple('+5V_A','GND')
    d.capacitor('1u 16V X7R',n('WAVE_OUT'),n('WAVE_AC'),True)
    d.resistor('100k',n('WAVE_AC'),'GND')
    d.resistor('12k 1%',n('WAVE_AC'),n('FILTER_IN'))
    d.resistor('200R 1%',n('FILTER_IN'),'GND')
    d.part('U','SSI2144SS-TU four-pole LPF','Package_SO:SSOP-16_3.9x4.9mm_P0.635mm',{1:n('FILTER_IN'),2:'GND',3:n('FILTER_OUT_I'),4:n('FC4A'),5:n('FC4B'),6:n('FC3A'),7:n('FC3B'),8:'-12V_A',9:'GND',10:n('FC2B'),11:n('FC2A'),12:n('FC1B'),13:n('FC1A'),14:n('Q_IN'),15:n('FREQ_IN'),16:'+12V_A'},FILTER,(x+44,y+9))
    d.decouple()
    for a,b,value in [('FC4A','FC4B','560p'),('FC3A','FC3B','6.8n'),('FC2A','FC2B','6.8n'),('FC1A','FC1B','6.8n')]:d.capacitor(value+(' C0G 5% 50V' if value=='6.8n' else ' C0G 2% 25V'),n(a),n(b))
    d.capacitor('3.3n C0G',n('FILTER_IN'),'GND')
    # Cutoff gain -2 keeps NE5532 output within 0..-5V on +/-12V rails.
    # Matched 24.9k injection/reference gives +/-92.94mV, about 9.8 octaves.
    # Firmware must calibrate the actual cutoff offset and sensitivity.
    # 6.65k approximates 10k||20k for input-bias cancellation.
    d.part('U','NE5532DR cutoff and voice output',SO8,{1:n('CUTOFF_INV'),2:n('CUTOFF_SUM'),3:n('CUTOFF_BIAS'),4:'-12V_A',5:'GND',6:n('VCA_OUT_I'),7:n('VOICE_AUDIO'),8:'+12V_A'},OPA2,(x+60,y+9));d.decouple()
    d.resistor('10k 0.1%',n('CUTOFF_CV'),n('CUTOFF_SUM'))
    d.resistor('6.65k 0.1%',n('CUTOFF_BIAS'),'GND')
    d.resistor('20k 0.1%',n('CUTOFF_INV'),n('CUTOFF_SUM'))
    d.resistor('24.9k 0.1%',n('CUTOFF_INV'),n('FREQ_IN'))
    d.resistor('24.9k 0.1%','VREF_2V5',n('FREQ_IN'))
    d.resistor('1k 0.1%',n('FREQ_IN'),'GND')
    d.resistor('6.19k 1%',n('RES_CV'),n('Q_IN'))
    d.resistor('499R',n('Q_IN'),n('Q_RC'));d.capacitor('10n C0G',n('Q_RC'),'GND')
    # Datasheet figure 4: direct current-mode filter output to SSI2164.
    d.resistor('4.99k 1%',n('FILTER_OUT_I'),'GND')
    d.capacitor('10u 25V X7R',n('FILTER_OUT_I'),n('FILTER_AC'),True)
    d.resistor('1k 1%',n('FILTER_AC'),n('VCA_IN_I'))
    d.resistor('499R',n('VCA_IN_I'),n('VCA_RC'));d.capacitor('560p C0G',n('VCA_RC'),'GND')
    d.resistor('10k 1%',n('VOICE_AUDIO'),n('VCA_OUT_I'));d.capacitor('100p C0G',n('VOICE_AUDIO'),n('VCA_OUT_I'))
    # Fixed stereo position; lower feedback resistances keep chord headroom.
    pan=[(47.5,100),(56.2,82.5),(68.1,68.1),(68.1,68.1),(82.5,56.2),(100,47.5)][v-1]
    for side,value in zip(['L','R'],pan):d.resistor(str(value)+'k 1%',n('VOICE_AUDIO'),'MIX_'+side+'_SUM')
    vca_inputs[v]=n('VCA_IN_I');vca_controls[v]=n('AMP_CV');vca_outputs[v]=n('VCA_OUT_I')

d.section('vca_and_output',(255,0))
for chip in range(2):
    pins={1:None,16:'+12V_A',9:'-12V_A',8:'GND'}
    for j,(inp,ctrl,out) in enumerate([(2,3,4),(7,6,5),(10,11,12),(15,14,13)]):
        channel=chip*4+j+1
        if channel<=6:pins[inp]=vca_inputs[channel];pins[ctrl]=vca_controls[channel];pins[out]=vca_outputs[channel]
        else:
            side='L' if channel==7 else 'R'
            pins[inp]='MASTER_'+side+'_IN_I';pins[ctrl]='MASTER_MUTE_CV';pins[out]='MASTER_'+side+'_OUT_I'
    d.part('U','SSI2164S-TU / class AB',SO16,pins,VCA,(264+chip*18,10));d.decouple()
d.part('U','NE5532DR stereo summer',SO8,{1:'MIX_L',2:'MIX_L_SUM',3:'GND',4:'-12V_A',5:'GND',6:'MIX_R_SUM',7:'MIX_R',8:'+12V_A'},OPA2,(264,22));d.decouple()
d.part('U','NE5532DR line output',SO8,{1:'LINE_L_DC',2:'MASTER_L_OUT_I',3:'GND',4:'-12V_A',5:'GND',6:'MASTER_R_OUT_I',7:'LINE_R_DC',8:'+12V_A'},OPA2,(282,22));d.decouple()
for side in ['L','R']:
    d.resistor('10k 1%','MIX_'+side,'MIX_'+side+'_SUM');d.capacitor('100p C0G','MIX_'+side,'MIX_'+side+'_SUM')
    d.resistor('20k 1%','MIX_'+side,'MASTER_'+side+'_IN_I')
    d.resistor('220R','MASTER_'+side+'_IN_I','MASTER_'+side+'_RC');d.capacitor('1.2n C0G','MASTER_'+side+'_RC','GND')
    d.resistor('20k 1%','LINE_'+side+'_DC','MASTER_'+side+'_OUT_I');d.capacitor('100p C0G','LINE_'+side+'_DC','MASTER_'+side+'_OUT_I')
    d.resistor('100R','LINE_'+side+'_DC','LINE_'+side+'_SERIES')
    d.capacitor('10u 25V X7R','LINE_'+side+'_SERIES','LINE_'+side,True);d.resistor('100k','LINE_'+side,'GND')
# Two SSI2164 VC inputs load this node (9..11k each at datasheet conditions).
# 560R preserves mute CV margin; AO3400A clamps it at 3.3V GPIO drive.
d.resistor('560R 1%','+5V_A','MASTER_MUTE_CV')
d.resistor('20k','MASTER_MUTE_CV','GND')
d.part('Q','AO3400A hardware mute','Package_TO_SOT_SMD:SOT-23',{1:'AUDIO_RUN',2:'GND',3:'MASTER_MUTE_CV'},{1:'G',2:'S',3:'D'})
d.part('J','Stereo line output L GND R','Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',{1:'LINE_L',2:'GND',3:'LINE_R'},pos=(293,12))

d.section('analog_power',(70,42))
d.part('J','External regulated +12 GND -12 +5 analog','Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',{1:'+12V_A',2:'GND',3:'-12V_A',4:'+5V_A'},pos=(82,50))
for rail in ['+12V_A','-12V_A','+5V_A']:
    d.capacitor('10u 25V X7R',rail,'GND',True);d.capacitor('100n 25V X7R',rail,'GND')
    d.part('TP',rail,'TestPoint:TestPoint_Pad_D1.5mm',{1:rail})
d.part('TP','GND','TestPoint:TestPoint_Pad_D1.5mm',{1:'GND'})

# Hybrid held-control buffers: preserve original references for all other parts.
# Build the original six quads above to preserve numbering, then replace their
# channels with three precision duals and nine low-cost JFET duals.
for bank in range(3):
    group='hold_bank_'+str(bank)
    oldrefs=['U16','U17'] if bank==0 else (['U19','U20'] if bank==1 else ['U22','U23'])
    old=[c for c in d.parts if c['ref'] in oldrefs]
    d.parts=[c for c in d.parts if c['ref'] not in oldrefs]
    d.groups[group]=[c for c in d.groups[group] if c['ref'] not in oldrefs]
    d.group=group
    def dualpins(channels):
        pins={4:'-12V_A',8:'+12V_A'}
        for (voice,typ),(o,inv,noninv) in zip(channels,[(1,2,3),(7,6,5)]):
            output=typ+'_CV_'+str(voice)
            pins[o]=output; pins[noninv]='HOLD_'+typ+'_'+str(voice)
            pins[inv]=typ+'_FB_'+str(voice) if typ in ('PITCH','AMP') else output
        return pins
    voices=[2*bank+1,2*bank+2]
    x=110+bank*45
    d.add(oldrefs[0],'OPA2192IDR pitch hold buffers',SO8,dualpins([(v,'PITCH') for v in voices]),(x,19),OPA2)
    # Original second quad ref plus two new refs per bank.
    refs=[oldrefs[1],'U'+str(52+bank*2),'U'+str(53+bank*2)]
    for j,typ in enumerate(['CUTOFF','RES','AMP']):
        d.add(refs[j],'TL072CDT '+typ.lower()+' hold buffers',SO8,dualpins([(v,typ) for v in voices]),(x+8+j*8,19),OPA2)
        if j: d.decouple()

# Independent front-panel scanner; control mapping is handled in firmware.
d.section('panel_controls',(0,145))
for i in range(16):
    d.add('RV'+str(i+1),'PTV09A-4020F-B103 10k linear',
           'Potentiometer_THT:Potentiometer_Bourns_PTV09A-1_Single_Vertical',
           {1:'GND',2:'POT_WIPER_'+str(i),3:'+3V3','MP':None},(10+i*8,145),
           {1:'CCW',2:'WIPER',3:'CW','MP':'MOUNT'})
scanner={1:'POT_COMMON',10:'POT_S0',11:'POT_S1',12:'GND',13:'POT_S3',
         14:'POT_S2',15:'GND',24:'+3V3'}
for pin,i in zip([9,8,7,6,5,4,3,2,23,22,21,20,19,18,17,16],range(16)):
    scanner[pin]='POT_WIPER_'+str(i)
d.add('U58','CD74HC4067M96 pot scanner','Package_SO:SOIC-24W_7.5x15.4mm_P1.27mm',scanner,(150,145))
d.add('R216','1k 1%',RFP,{1:'POT_COMMON',2:'POT_ADC'},(165,145))
d.add('C225','100n 10V X7R 10%',CFP,{1:'+3V3',2:'GND'},(170,145))
d.add('C226','1n 50V X7R 10%',CFP,{1:'POT_ADC',2:'GND'},(175,145))

from rack_interfaces import apply as add_rack_interfaces
add_rack_interfaces(d,RFP,CFP)

# Compact subsystem blocks into three columns using actual courtyard bounds.
# This is placement only; decoupler proximity and signal routing need final review.
board_width=130
column_pitch=(board_width-6)/3
column_width=column_pitch-3
heights=[10.0,10.0,10.0]
for group,parts in d.groups.items():
    col=min(range(3),key=lambda i:heights[i]); originx=3+col*column_pitch
    x=0.0;y=heights[col];rowheight=0.0
    sized=[]
    for c in parts:
        lib,foot=c['fp'].split(':')
        fp=p.FootprintLoad(str(ROOT/'WaferSynth.pretty' if lib=='WaferSynth' else LIB/'footprints'/(lib+'.pretty')),foot)
        fp.SetOrientationDegrees(c['angle'])
        bounds=fp.GetBoundingBox(False,False)
        width=p.ToMM(bounds.GetWidth())+1.0;height=p.ToMM(bounds.GetHeight())+1.0
        dx=p.ToMM(bounds.GetX());dy=p.ToMM(bounds.GetY())
        sized.append((c,width,height,dx,dy))
    for c,width,height,dx,dy in sorted(sized,key=lambda a:-a[2]):
        if x+width>column_width:x=0;y+=rowheight;rowheight=0
        c['pos']=(originx+x+0.5-dx,y+0.5-dy)
        x+=width;rowheight=max(rowheight,height)
    heights[col]=y+rowheight+3
    d.origins[group]=(originx,heights[col])
d.w=board_width;d.h=math.ceil(max(heights)+10)
if '--schematic-only' in sys.argv:
    out=ROOT
    project_path=out/'discrete.kicad_pro'
    project_text=project_path.read_text()
    physical_board=p.LoadBoard(str(out/'discrete.kicad_pcb'))
    physical={f.GetReference():f for f in physical_board.GetFootprints()}
    for c in d.parts:
        c['localfp']='WaferSynth:'+c['ref']+'_'+c['fp'].split(':')[1]
        if c['ref'] in physical:
            f=physical[c['ref']];c['pos']=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)];c['angle']=f.GetOrientationDegrees()
    (out/'component_manifest.json').write_text(json.dumps(d.parts,indent=2)+'\n')
    d.sch(out)
    with (out/'sourcing/bom.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['Reference','Value','Footprint','Status']);w.writerows((c['ref'],c['val'],c['localfp'],'DRAFT') for c in d.parts)
    project_path.write_text(project_text)
    (out/'connections.json').write_text(json.dumps({c['ref']:c['pins'] for c in d.parts},indent=2)+'\n')
else:
    d.write()
out=ROOT
(out/'groups.json').write_text(json.dumps({group:[part['ref'] for part in parts] for group,parts in d.groups.items()},indent=2)+'\n')
print('Generated',len(d.parts),'components,',len(d.groups),'subsystem sheets, four-layer',d.w,'x',d.h,'mm unrouted draft')

# Apply reproducible circuit-based placement after rebuilding the packing draft.
from place import main as place_board
if '--schematic-only' not in sys.argv:place_board()

from repair_schematic import repair
repair()
