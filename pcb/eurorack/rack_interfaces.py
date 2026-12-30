"""Eurorack circuit additions, shared by generator and routed-board migration.
All coordinates below are native PCB millimetres; SMD is on the rear.
"""
POWER_POSITIONS={
 'J11':(10,7,90), 'F1':(24,3,0),'D1':(24,8,0),
 'F2':(4,3,0),'D2':(4,8,0),
 'U59':(41,101,0),'L1':(48,105,0),
 'C227':(37,100,90),'C228':(37,104,90),'C229':(42.1375,104.95,270),
 'C230':(55,103,90),'C231':(59,103,90),
 'R217':(41,97,0),'R218':(45,97,0),'C232':(41,94.5,0),
 'L2':(64,103,0),'C233':(68,103,90),
 'J12':(106,103,0),'J13':(115,103,0),
 'J14':(77,103,0),'U60':(88,102,0),'R219':(79,98,0),
 'D3':(79,106,90),'R220':(96,100,90),'C234':(96,104,90),
 'J15':(100,107,90),
 'R221':(61,11,0),'R222':(65,11,0),'C235':(65,14,90),
 'J3':(61,5,90),'Q2':(62,15,0),'R223':(67,15,90),'U61':(61,8,0),'C236':(56,9,90),
}

def apply(d,RFP,CFP):
    byref={c['ref']:c for c in d.parts}
    def drop(ref):
        c=byref.pop(ref);d.parts.remove(c);d.groups[c['group']].remove(c)
    drop('J10')
    drop('R14');drop('R15')
    byref['J3'].update(val='Front USB-C harness: VBUS / D- / D+ / GND',fp='Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical',pins={'1':'VBUS','2':'D-','3':'D+','4':'GND'},names={'1':'VBUS sense only','2':'D-','3':'D+','4':'GND'})
    j=byref['J11'];j.update(val='Eurorack 10-pin: RED -12V / GND / +12V',
        fp='Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical',
        pins={'1':'RACK_NEG','2':'RACK_NEG',**{str(i):'GND' for i in range(3,9)},'9':'RACK_POS','10':'RACK_POS'},
        names={'1':'-12V RED','2':'-12V RED',**{str(i):'GND' for i in range(3,9)},'9':'+12V','10':'+12V'})
    byref['U4']['pins']['1']=byref['U4']['pins']['3']='+5V_D'
    byref['C12']['pins']['1']='+5V_D'
    byref['U1']['pins']['35']=None
    byref['U1']['pins']['37']='MIDI_RX'  # GPIO25 / UART1 RX
    byref['U1']['pins']['36']='USB_VBUS_SENSE'  # GPIO24, inverted MOSFET-isolated VBUS sense
    byref['U1']['pins']['16']='PANEL_SHIFT_N'   # GPIO12
    d.section('rack_power',(0,0))
    def add(ref,val,fp,pins,names=None):
        x,y,a=POWER_POSITIONS[ref];d.add(ref,val,fp,pins,(x,y),names,angle=a)
    for ref,a,b in [('F1','RACK_POS','RACK_POS_FUSED'),('F2','RACK_NEG','RACK_NEG_FUSED')]:
        add(ref,'SMD1812P050TF/30 0.5A 30V PPTC','Fuse:Fuse_1812_4532Metric',{1:a,2:b})
    add('D1','SS34 3A 40V reverse protection','Diode_SMD:D_SMA',{1:'+12V_A',2:'RACK_POS_FUSED'},{1:'K',2:'A'})
    add('D2','SS34 3A 40V reverse protection','Diode_SMD:D_SMA',{1:'RACK_NEG_FUSED',2:'-12V_A'},{1:'K',2:'A'})
    add('U59','TPS54302DDCR 5V buck','Package_TO_SOT_SMD:SOT-23-6',
        {1:'GND',2:'BUCK_SW',3:'+12V_A',4:'BUCK_FB',5:None,6:'BUCK_BOOT'},
        {1:'GND',2:'SW',3:'VIN',4:'FB',5:'EN float-enable',6:'BOOT'})
    # TI 10uH power stage, saturation rating above the 6A maximum current limit.
    add('L1','SRP7050TA-100M 10uH 4A Isat7.5A','WaferSynth:L1_SRP7050TA',{1:'BUCK_SW',2:'+5V_D'})
    add('C227','10u 50V X7R 10%','Capacitor_SMD:C_1210_3225Metric',{1:'+12V_A',2:'GND'})
    add('C228','100n 50V X7R 10%',CFP,{1:'+12V_A',2:'GND'})
    add('C229','100n 25V X7R 10%',CFP,{1:'BUCK_BOOT',2:'BUCK_SW'})
    for ref in ['C230','C231']:add(ref,'22u 16V X7R 10%','Capacitor_SMD:C_1210_3225Metric',{1:'+5V_D',2:'GND'})
    add('R217','73.2k 1%',RFP,{1:'+5V_D',2:'BUCK_FB'})
    add('R218','10k 0.1%',RFP,{1:'BUCK_FB',2:'GND'})
    add('C232','100p C0G 5% 50V',CFP,{1:'+5V_D',2:'BUCK_FB'})
    add('L2','GZ2012D601TF 600R at100MHz 0.5A','Inductor_SMD:L_0805_2012Metric',{1:'+5V_D',2:'+5V_A'})
    add('C233','10u 50V X5R 10%','Capacitor_SMD:C_1206_3216Metric',{1:'+5V_A',2:'GND'})
    d.section('front_interfaces',(0,0))
    h2='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical'
    add('J12','Front audio L: tip / sleeve',h2,{1:'LINE_L',2:'GND'},{1:'L TIP',2:'SLEEVE'})
    add('J13','Front audio R: tip / sleeve',h2,{1:'LINE_R',2:'GND'},{1:'R TIP',2:'SLEEVE'})
    add('J14','Front TRS MIDI A: ring / tip (ISOLATED)',h2,{1:'MIDI_RING',2:'MIDI_TIP'},{1:'RING DIN4',2:'TIP DIN5'})
    add('U60','H11L1SR2M MIDI Schmitt optocoupler','Package_DIP:SMDIP-6_W7.62mm',
        {1:'MIDI_ANODE',2:'MIDI_TIP',3:None,4:'GND',5:'MIDI_RX',6:'+3V3'},
        {1:'ANODE',2:'CATHODE',3:'NC',4:'GND',5:'VO',6:'VCC'})
    add('R219','220R 1%',RFP,{1:'MIDI_RING',2:'MIDI_ANODE'})
    add('D3','1N4148W reverse LED protection','Diode_SMD:D_SOD-123',{1:'MIDI_ANODE',2:'MIDI_TIP'},{1:'K',2:'A'})
    add('R220','2.2k 1%',RFP,{1:'+3V3',2:'MIDI_RX'})
    add('C234','100n 10V X7R 10%',CFP,{1:'+3V3',2:'GND'})
    add('J15','Front SHIFT momentary: GPIO / GND',h2,{1:'PANEL_SHIFT_N',2:'GND'})
    add('R221','100k 1%',RFP,{1:'VBUS',2:'USB_VBUS_GATE'})
    add('R222','1M 1%',RFP,{1:'USB_VBUS_GATE',2:'GND'})
    add('C235','1n 50V X7R 10%',CFP,{1:'USB_VBUS_SENSE',2:'GND'})
    add('Q2','2N7002 USB VBUS detector (active LOW)','Package_TO_SOT_SMD:SOT-23',{1:'USB_VBUS_GATE',2:'GND',3:'USB_VBUS_SENSE'},{1:'G',2:'S',3:'D'})
    add('R223','10k 1%',RFP,{1:'+3V3',2:'USB_VBUS_SENSE'})
    add('U61','USBLC6-2SC6 USB ESD','Package_TO_SOT_SMD:SOT-23-6',{1:'D+',2:'GND',3:'D-',4:'D-',5:'VBUS',6:'D+'})
    add('C236','100n 10V X7R 10%',CFP,{1:'VBUS',2:'GND'})
