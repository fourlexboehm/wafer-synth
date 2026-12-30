#!/usr/bin/env python3
"""Generate editable KiCad placement drafts. Requires KiCad's Python/pcbnew.
Never produces fabrication outputs: run-specific COB acceptance and routing remain.
"""
import csv, json, math, re, uuid
from pathlib import Path
import pcbnew as p
import wx
APP = wx.App(False)
wx.Log.EnableLogging(False)
ROOT = Path(__file__).resolve().parent
LIB = Path('/Applications/KiCad.app/Contents/SharedSupport')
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
def geom_fp(board,name,pads):
    fp=p.FOOTPRINT(board); fp.SetFPID(p.LIB_ID('WaferSynth',name))
    for number,x,y,sx,sy,kind,drill,ang in pads:
        a=p.PAD(fp); a.SetNumber(number); a.SetPosition(mm(x,y)); a.SetSize(mm(sx,sy)); a.SetOrientationDegrees(ang)
        a.SetShape(p.PAD_SHAPE_RECT if kind=='smd' else p.PAD_SHAPE_OVAL)
        a.SetAttribute(p.PAD_ATTRIB_SMD if kind=='smd' else p.PAD_ATTRIB_PTH)
        layers=p.LSET()
        for layer in ([p.F_Cu,p.F_Paste,p.F_Mask] if kind=='smd' else [p.F_Cu,p.B_Cu,p.F_Mask,p.B_Mask]): layers.AddLayer(layer)
        a.SetLayerSet(layers)
        if kind!='smd': a.SetDrillSize(mm(drill,drill))
        fp.Add(a)
    if name=='Teensy36_Socket': bounds=(-1.27,-1.27,16.51,59.69)
    else: bounds=(-8.8,-7.5,8.8,7.5) # connector plus 16x14mm Run 2 COB body
    for layer,extra in [(p.F_Fab,0),(p.F_CrtYd,.25)]:
        shape=p.PCB_SHAPE(fp); shape.SetShape(p.SHAPE_T_RECT); shape.SetStart(mm(bounds[0]-extra,bounds[1]-extra)); shape.SetEnd(mm(bounds[2]+extra,bounds[3]+extra)); shape.SetLayer(layer); shape.SetWidth(p.FromMM(.05)); fp.Add(shape)
    fp.Reference().SetPosition(mm(0,bounds[1]-1))
    return fp
# The upstream Run 2 package and motherboard are pinned in reference/.
cob=parse((ROOT/'reference'/'run2-cob.kicad_pcb').read_text())
mate=parse((ROOT/'reference'/'run1-motherboard.kicad_pcb').read_text())
conn=next(x for x in children(cob,'footprint') if any('CONN-SMD_70P' in str(y) for y in x[:2]))
mateconn=next(x for x in children(mate,'footprint') if 'CONN-SMD_70P' in x[1])
cob_map={a[1]:one(a,'net')[1] for a in children(conn,'pad') if one(a,'net') and a[1].isdigit()}
matepads=[]
for a in children(mateconn,'pad'):
    at=one(a,'at'); sz=one(a,'size'); dr=one(a,'drill')
    matepads.append((a[1],float(at[1]),float(at[2]),float(sz[1]),float(sz[2]),a[2],float(dr[1]) if dr else 0,(float(at[3]) if len(at)>3 else 0)-float(one(mateconn,'at')[3])))
# Coordinates in exported board footprint are relative, not board absolute.
RP=source_pins('MCU_RaspberryPi','RP2040')
# The package's physical pad numbers run south -> east -> north -> west.
# North/west arrays in the silicon floorplan run in the opposite direction.
slot = (ROOT.parents[1]/'librelane/slots/slot_1x0p5.yaml').read_text()
sequences = {}
side = None
for line in slot.splitlines():
    m = re.match(r'PAD_(SOUTH|EAST|NORTH|WEST):', line)
    if m: side=m[1]; sequences[side]=[]; continue
    if side and line.strip()==']': side=None; continue
    if side and line.strip() and not line.lstrip().startswith('#'):
        val=line.strip().rstrip(',').strip('"').replace('\\','')
        sequences[side].append(val)
physical = sequences['SOUTH']+sequences['EAST']+list(reversed(sequences['NORTH']))+list(reversed(sequences['WEST']))
assert len(physical)==72
padring=next(f for f in children(cob,'footprint') if 'padring' in f[1])
reference_die={a[1]:one(a,'net')[1] for a in children(padring,'pad') if one(a,'net') and a[1].isdigit() and int(a[1])<=72}
functions={'clk_pad':'CLK','rst_n_pad':'RST_N','bidir[23].io.pad':'CS_N','bidir[21].io.pad':'SCLK','bidir[19].io.pad':'MOSI','bidir[24].io.pad':'MISO_5V','analog[0].pad':'AUDIO_L_DC','analog[1].pad':'AUDIO_R_DC','analog[2].pad':'IREF','analog[3].pad':'VREF'}
def function(pad):
    if pad.startswith(('dvss_pads','vss_pads')): return 'GND'
    if pad.startswith(('dvdd_pads','vdd_pads')): return '+5V_A'
    return functions.get(pad)
CARRIER_PINS={}
rows=[]
for pin,refnet in cob_map.items():
    diepins=[int(n) for n,v in reference_die.items() if v==refnet]
    funcs={function(physical[n-1]) for n in diepins}
    assert len(funcs)==1, (pin,refnet,diepins,funcs)
    CARRIER_PINS[pin]=funcs.pop()
    rows.append((pin,','.join(map(str,diepins)),refnet,','.join(physical[n-1] for n in diepins),CARRIER_PINS[pin] or 'NC'))
with (ROOT/'cob-pin-map.csv').open('w') as f:
    w=csv.writer(f); w.writerow(['Connector pin','Physical die pad','Generic COB net','Synth physical pad','Carrier net']); w.writerows(sorted(rows,key=lambda r:int(r[0])))
assert CARRIER_PINS['50']=='CLK' and CARRIER_PINS['52']=='RST_N'
assert CARRIER_PINS['49']=='CS_N' and CARRIER_PINS['51']=='SCLK' and CARRIER_PINS['55']=='MOSI' and CARRIER_PINS['48']=='MISO_5V'
RFP='Resistor_SMD:R_0603_1608Metric'; CFP='Capacitor_SMD:C_0603_1608Metric'
class Design:
 def __init__(self,name,w,h): self.name=name; self.w=w; self.h=h; self.parts=[]
 def add(self,ref,val,fp,pins,pos,names=None,angle=0):
    self.parts.append(dict(ref=ref,val=val,fp=fp,pins={str(k):v for k,v in pins.items()},names={str(k):v for k,v in (names or {}).items()},pos=pos,angle=angle))
 def r(self,ref,val,a,b,pos): self.add(ref,val,RFP,{1:a,2:b},pos)
 def c(self,ref,val,a,b,pos,bulk=False): self.add(ref,val,'Capacitor_SMD:C_1206_3216Metric' if bulk else CFP,{1:a,2:b},pos)
 def common(self):
    pins = dict(CARRIER_PINS)
    self.add('J1','COB RUN2 ASSUMPTION','WaferSynth:COB_Mate_70',pins,(self.w-35,30),{k:n.lstrip('/') for k,n in cob_map.items()})
    self.add('FB1','600R@100MHz >=500mA',RFP,{1:'VBUS',2:'+5V_A'},(self.w-47,17))
    self.c('C1','10u 16V X7R','+5V_A','GND',(self.w-41,17),True)
    for i,at in enumerate([(self.w-43,23),(self.w-27,23),(self.w-43,37),(self.w-27,37)]): self.c('C'+str(i+2),'100n 16V','+5V_A','GND',at)
    self.r('R1','1k 1%','MISO_5V','MISO',(self.w-48,33))
    self.r('R2','2k 1%','MISO','GND',(self.w-53,33))
    self.r('R3','10k','RST_N','GND',(self.w-49,26))
    self.r('R4','10k','CS_N','+3V3',(self.w-49,22))
    self.r('R5','390k 1%','IREF','GND',(self.w-25,42))
    self.r('R6','560R 1%','+5V_A','VREF',(self.w-35,42))
    self.add('U2','LM4040DBZ-2.5','Package_TO_SOT_SMD:SOT-23',{1:'VREF',2:'GND',3:None},(self.w-35,47),{1:'K',2:'A',3:'NC'})
    self.c('C6','10u 10V X7R','VREF','GND',(self.w-30,47),True)
    for side,y in [('L',54),('R',60)]:
        i=7 if side=='L' else 8
        self.c('C'+str(i),'10u 10V X7R','AUDIO_'+side+'_DC','LINE_'+side,(self.w-34,y),True)
        self.r('R'+str(i),'100k','LINE_'+side,'GND',(self.w-27,y))
    self.add('J2','L GND R line out','Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',{1:'LINE_L',2:'GND',3:'LINE_R'},(self.w-14,55))
    for i,net in enumerate(['GND','+5V_A','VREF','IREF','CLK','MISO']): self.add('TP'+str(i+1),net,'TestPoint:TestPoint_Pad_D1.5mm',{1:net},(self.w-51+i*7,67))
 def write(self):
    out=ROOT/self.name; out.mkdir(exist_ok=True)
    b=p.BOARD(); b.SetCopperLayerCount(4 if self.name=='rp2040' else 2)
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
            lib,foot=c['fp'].split(':'); fp=p.FootprintLoad(str(LIB/'footprints'/(lib+'.pretty')),foot)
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
        b.Add(fp); footprints[c['ref']]=fp
    for start,end in [((0,0),(self.w,0)),((self.w,0),(self.w,self.h)),((self.w,self.h),(0,self.h)),((0,self.h),(0,0))]:
        s=p.PCB_SHAPE(); s.SetShape(p.SHAPE_T_SEGMENT); s.SetStart(mm(*start)); s.SetEnd(mm(*end)); s.SetLayer(p.Edge_Cuts); s.SetWidth(p.FromMM(.05)); b.Add(s)
    for x,y in [(35 if self.name=='rp2040' else 4,4),(self.w-4,4),(4,self.h-4),(self.w-4,self.h-4)]:
        fp=p.FootprintLoad(str(LIB/'footprints'/'MountingHole.pretty'),'MountingHole_3.2mm_M3'); fp.SetPosition(mm(x,y)); fp.SetReference('H'+str(len(footprints)+1)); fp.Value().SetVisible(False); fp.Reference().SetVisible(False); b.Add(fp); footprints[fp.GetReference()]=fp
    t=p.PCB_TEXT(b); t.SetText('WAFER SYNTH '+self.name.upper()+'\nPLACEMENT DRAFT - DO NOT FAB'); t.SetPosition(mm(24 if self.name=='rp2040' else 24,self.h-3)); t.SetTextSize(mm(.8,.8)); t.SetTextThickness(p.FromMM(.12)); t.SetLayer(p.F_SilkS); b.Add(t)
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
    with (out/'bom.csv').open('w') as f:
        w=csv.writer(f); w.writerow(['Reference','Value','Footprint','Status']); w.writerows((c['ref'],c['val'],c['localfp'],'DRAFT') for c in self.parts)
    (out/'connections.json').write_text(json.dumps({c['ref']:c['pins'] for c in self.parts},indent=2)+'\n')
 def sch(self,out):
    root=uid(self.name+'/sch'); syms=[]; inst=[]; labels=[]; page='A0' if len(self.parts)>40 else 'A1'
    for index,c in enumerate(self.parts):
        ref=c['ref']; key='WaferSynth:'+ref; ns=sorted(c['pins'],key=lambda s:(not s.isdigit(),int(s) if s.isdigit() else s))
        count=math.ceil(len(ns)/2); height=max(5.08,(count+1)*2.54); width=17.78
        pins=[]
        x=50+(index%8)*95; y=55+(index//8)*110
        # MCU is 57 pins -> fits 80mm tall slot. Connector 70 -> 94mm.
        body=f'(rectangle (start {-width/2} {height/2}) (end {width/2} {-height/2}) (stroke (width 0.254) (type default)) (fill (type background)))'
        for j,num in enumerate(ns):
            side=0 if j<count else 1; row=j if side==0 else j-count
            py=height/2-2.54*(row+1); px=(-width/2-5.08) if side==0 else width/2+5.08; ang=0 if side==0 else 180
            name=c['names'].get(num,num)
            pins.append(f'(pin passive line (at {px} {py} {ang}) (length 5.08) (name {q(name)} (effects (font (size 1 1)))) (number {q(num)} (effects (font (size 1 1)))))')
            ax=x+px; ay=y-py; net=c['pins'][num]
            if net:
                ex=ax+(-5.08 if side==0 else 5.08)
                labels.append(f'(wire (pts (xy {ax} {ay}) (xy {ex} {ay})) (stroke (width 0) (type default)) (uuid {q(uid(self.name+ref+num+"wire"))}))')
                labels.append(f'(label {q(net)} (at {ex} {ay} {0}) (effects (font (size 1 1)) (justify {"right" if side==0 else "left"} bottom)) (uuid {q(uid(self.name+ref+num+"label"))}))')
            else: labels.append(f'(no_connect (at {ax} {ay}) (uuid {q(uid(self.name+ref+num+"nc"))}))')
        syms.append(f'(symbol {q(key)} (pin_names (offset 0.508)) (in_bom yes) (on_board yes) (property "Reference" {q(ref[0])} (at 0 0 0) (effects (font (size 1.27 1.27)))) (property "Value" {q(c["val"])} (at 0 0 0) (effects (font (size 1.27 1.27)))) (symbol {q(ref+"_0_1")} {body}) (symbol {q(ref+"_1_1")} {" ".join(pins)}))')
        props=''.join(f'(property {q(k)} {q(v)} (at {x} {y-height/2-3-i*2.54} 0) (effects (font (size 1.27 1.27)){" (hide yes)" if k=="Footprint" else ""}))' for i,(k,v) in enumerate([('Reference',ref),('Value',c['val']),('Footprint',c['localfp'])]))
        inst.append(f'(symbol (lib_id {q(key)}) (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {q(uid(self.name+"/"+ref))}) {props} (instances (project {q(self.name)} (path {q("/"+root)} (reference {q(ref)}) (unit 1)))))')
    title='Placement draft; Run 2 COB assumption; unrouted; not fabrication-ready'
    text=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {q(root)}) (paper {q(page)}) (title_block (title {q("Wafer synth / "+self.name)}) (rev "DRAFT A") (comment 1 {q(title)})) (lib_symbols {" ".join(syms)}) {" ".join(inst+labels)} (embedded_fonts no))\n'
    (out/(self.name+'.kicad_sch')).write_text(text)
    # Ensure Update PCB from Schematic uses local footprints and the same UUIDs.
    board=out/(self.name+'.kicad_pcb'); b=p.LoadBoard(str(board))
    for fp in b.GetFootprints():
        c=next((c for c in self.parts if c['ref']==fp.GetReference()),None)
        if c:
            fp.SetFPID(p.LIB_ID('WaferSynth',c['localfp'].split(':')[1]))
            fp.SetPath(p.KIID_PATH('/'+root+'/'+uid(self.name+'/'+c['ref'])))
    p.SaveBoard(str(board),b)

def compact(design):
    """Separate MCU, complete COB body, bias/reference and output areas."""
    if design.name=='teensy36':
        at={'J1':(25,41),'FB1':(10,31),'C1':(15,31),'C2':(14,35),'C3':(36,35),'C4':(14,47),'C5':(36,47),
            'R1':(42,33),'R2':(47,33),'R3':(42,28),'R4':(47,28),'R5':(43,41),'R6':(48,41),
            'U2':(48,46),'C6':(54,46),'C7':(62,34),'C8':(62,42),'R7':(68,34),'R8':(68,42),'J2':(74,39)}
        at.update({'TP'+str(i+1):(42+i*5,54) for i in range(6)})
    else:
        at={'J1':(51,20),'FB1':(43,7),'C1':(49,7),'C2':(39,14),'C3':(63,14),'C4':(40,28),'C5':(63,26),
            'R1':(43,32),'R2':(38,32),'R3':(39,21),'R4':(39,18),'R5':(62,32),'R6':(52,32),
            'U2':(52,37),'C6':(58,37),'C7':(51,44),'C8':(51,50),'R7':(58,44),'R8':(58,50),'J2':(65,44)}
        at.update({'TP'+str(i+1):(39+i*4,56) for i in range(6)})
    for part in design.parts:
        if part['ref'] in at: part['pos']=at[part['ref']]

teensy=Design('teensy36',80,60)
# Top view, USB toward y=0; left row GND,0..12,3V3,24..32;
# right row VIN,AGND,3V3,23..13,39..33,GND,Program,GND.
left=['GND']+[str(i) for i in range(13)]+['3V3']+[str(i) for i in range(24,33)]
right=['VIN','AGND','3V3']+[str(i) for i in range(23,12,-1)]+['GND','AREF','DAC1','DAC0']+[str(i) for i in range(39,33,-1)]
assert len(left)==len(right)==24
used={'GND':'GND','AGND':'GND','VIN':'VBUS','3V3':'+3V3','3':'CLK','9':'RST_N','10':'CS_N','13':'SCLK','11':'MOSI','12':'MISO'}
teensy.add('U1','Teensy 3.6 complete module','WaferSynth:Teensy36_Socket',{i+1:used.get(n) for i,n in enumerate(left+right)},(7,25),{i+1:n for i,n in enumerate(left+right)},angle=90)
teensy.common(); compact(teensy); teensy.write()
rp=Design('rp2040',70,62)
pinmap={n:None for n in RP}
for n,name in RP.items():
 if name in ['IOVDD','USB_VDD','ADC_AVDD','VREG_VIN']: pinmap[n]='+3V3'
 elif name=='DVDD': pinmap[n]='+1V1'
 elif name=='VREG_VOUT': pinmap[n]='+1V1'
 elif name=='GND': pinmap[n]='GND'
 elif name.startswith('QSPI_') or name in ['~{QSPI_SS}']: pinmap[n]=name.replace('~{','').replace('}','')
 elif name in ['XIN','XOUT','RUN','SWDIO','SWCLK','USB_DM','USB_DP']: pinmap[n]=name
for name,net in {'GPIO16':'MISO','GPIO17':'CS_N','GPIO18':'SCLK','GPIO19':'MOSI','GPIO20':'CLK','GPIO21':'RST_N'}.items(): pinmap[next(n for n,v in RP.items() if v==name)]=net
rp.add('U1','RP2040','Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm',pinmap,(29,34),RP)
rp.add('U3','W25Q16JVSSIQ 2MB','Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',{1:'QSPI_SS',2:'QSPI_SD1',3:'QSPI_SD2',4:'GND',5:'QSPI_SD0',6:'QSPI_SCLK',7:'QSPI_SD3',8:'+3V3'},(29,21))
rp.r('R10','10k','QSPI_SS','+3V3',(35,22))
rp.add('SW1','BOOTSEL','Button_Switch_SMD:SW_SPST_TL3342',{1:'BOOTSEL',2:'GND'},(10,25)); rp.r('R11','1k','QSPI_SS','BOOTSEL',(18,25))
rp.add('SW2','RESET','Button_Switch_SMD:SW_SPST_TL3342',{1:'RUN',2:'GND'},(10,35)); rp.r('R12','10k','RUN','+3V3',(18,29))
rp.add('Y1','ABM8-272-T3 12MHz CL18pF','Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',{1:'XIN',2:'GND',3:'XTAL_OUT',4:'GND'},(29,44)); rp.r('R13','1k','XOUT','XTAL_OUT',(34,42)); rp.c('C10','27p C0G','XIN','GND',(24,44)); rp.c('C11','27p C0G','XTAL_OUT','GND',(34,46))
rp.add('U4','AP2112K-3.3','Package_TO_SOT_SMD:SOT-23-5',{1:'VBUS',2:'GND',3:'VBUS',4:None,5:'+3V3'},(16,46))
rp.c('C12','1u 10V','VBUS','GND',(12,46)); rp.c('C13','1u 10V','+3V3','GND',(20,46)); rp.c('C14','1u 10V','+1V1','GND',(27,41)); rp.c('C15','1u 10V','+3V3','GND',(36,25))
for i,at in enumerate([(22,30),(22,34),(22,38),(25,27),(33,27),(36,30),(36,34),(36,38),(39,39)]): rp.c('C'+str(16+i),'100n 10V','+1V1' if i in [7,8] else '+3V3','GND',at)
usb={'A1':'GND','A4':'VBUS','A5':'CC1','A6':'D+','A7':'D-','A8':None,'A9':'VBUS','A12':'GND','B1':'GND','B4':'VBUS','B5':'CC2','B6':'D+','B7':'D-','B8':None,'B9':'VBUS','B12':'GND','S1':'GND'}
rp.add('J3','USB-C USB2 device','Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',usb,(9,9))
rp.r('R14','5.1k 1%','CC1','GND',(9,17)); rp.r('R15','5.1k 1%','CC2','GND',(14,17)); rp.r('R16','27R','D+','USB_DP',(19,35)); rp.r('R17','27R','D-','USB_DM',(19,38))
rp.add('J4','SWD GND SWCLK SWDIO 3V3','Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',{1:'GND',2:'SWCLK',3:'SWDIO',4:'+3V3'},(18,52),angle=90)
rp.common(); compact(rp); rp.write()
