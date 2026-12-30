#!/usr/bin/env python3
"""Independent rack input, optoisolator and self-powered USB connectivity audit."""
import json
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));fps={f.GetReference():f for f in b.GetFootprints()}
def nets(ref):return {a.GetNumber():a.GetNetname() for a in fps[ref].Pads() if a.GetNumber()}
def check(ref,expected):
 actual=nets(ref)
 for pin,net in expected.items():assert actual[str(pin)]==net,(ref,pin,actual.get(str(pin)),net)
check('J11',{1:'RACK_NEG',2:'RACK_NEG',**{i:'GND' for i in range(3,9)},9:'RACK_POS',10:'RACK_POS'})
assert 'IDC-Header_2x05' in str(fps['J11'].GetFPID().GetLibItemName())
check('F1',{1:'RACK_POS',2:'RACK_POS_FUSED'});check('F2',{1:'RACK_NEG',2:'RACK_NEG_FUSED'})
check('D1',{1:'+12V_A',2:'RACK_POS_FUSED'});check('D2',{1:'RACK_NEG_FUSED',2:'-12V_A'})
check('U59',{1:'GND',2:'BUCK_SW',3:'+12V_A',4:'BUCK_FB',6:'BUCK_BOOT'})
assert nets('U59')['5'].startswith('unconnected-')
check('C229',{1:'BUCK_BOOT',2:'BUCK_SW'});check('L1',{1:'BUCK_SW',2:'+5V_D'})
check('R217',{1:'+5V_D',2:'BUCK_FB'});check('R218',{1:'BUCK_FB',2:'GND'})
assert fps['R217'].GetValue()=='73.2k 1%' and fps['R218'].GetValue()=='10k 0.1%'
assert 'SRP7050TA-100M' in fps['L1'].GetValue()
check('L2',{1:'+5V_D',2:'+5V_A'});check('U4',{1:'+5V_D',2:'GND',3:'+5V_D',5:'+3V3'})
check('J3',{1:'VBUS',2:'D-',3:'D+',4:'GND'})
assert 'JST_PH_B4B' in str(fps['J3'].GetFPID().GetLibItemName())
assert 'R14' not in fps and 'R15' not in fps and 'J10' not in fps
check('Q2',{1:'USB_VBUS_GATE',2:'GND',3:'USB_VBUS_SENSE'})
check('R221',{1:'VBUS',2:'USB_VBUS_GATE'});check('R222',{1:'USB_VBUS_GATE',2:'GND'});check('R223',{1:'+3V3',2:'USB_VBUS_SENSE'})
check('U61',{1:'D+',2:'GND',3:'D-',4:'D-',5:'VBUS',6:'D+'})
check('J12',{1:'LINE_L',2:'GND'});check('J13',{1:'LINE_R',2:'GND'})
check('J14',{1:'MIDI_RING',2:'MIDI_TIP'})
check('R219',{1:'MIDI_RING',2:'MIDI_ANODE'});check('D3',{1:'MIDI_ANODE',2:'MIDI_TIP'})
check('U60',{1:'MIDI_ANODE',2:'MIDI_TIP',4:'GND',5:'MIDI_RX',6:'+3V3'})
assert nets('U60')['3'].startswith('unconnected-')
check('R220',{1:'+3V3',2:'MIDI_RX'});check('C234',{1:'+3V3',2:'GND'})
check('U1',{16:'PANEL_SHIFT_N',37:'MIDI_RX',36:'USB_VBUS_SENSE'})
check('J15',{1:'PANEL_SHIFT_N',2:'GND'})
# VBUS must reach only the connector, ESD clamp, bypass and Q2 gate resistor.
actual={(r,n) for r in fps for n,net in nets(r).items() if net=='VBUS'}
assert actual=={('J3','1'),('U61','5'),('C236','1'),('R221','1')},actual
midi={(r,n) for r in fps for n,net in nets(r).items() if net in {'MIDI_RING','MIDI_TIP','MIDI_ANODE'}}
assert midi=={('J14','1'),('J14','2'),('R219','1'),('R219','2'),('D3','1'),('D3','2'),('U60','1'),('U60','2')},midi
assert all(f.IsOnLayer(p.B_Cu) for f in fps.values() if f.GetAttributes()&p.FP_SMD)
vmin=.581*(1+73.2*.99/(10*1.001))
vmax=.611*(1+73.2*1.01/(10*.999))
assert 4.75 < vmin < vmax < 5.25, (vmin,vmax)
record={'local_5V_feedback_extremes':[vmin,vmax], 'rack_power':'10-pin keyed input; six grounds; separately fused and Schottky-protected +/-12V','local_5V_nominal':.596*(1+73.2/10),'rack_5V_needed':False,'usb_power_used':False,'usb_vbus_sense':'GPIO24 active low via Q2; no direct VBUS-to-MCU connection','midi':'TRS Type A isolated input, GPIO25 UART1 RX','audio':'Existing AC-coupled line-level stereo outputs to separate panel TS jacks','scope':'Connectivity/package checks only; firmware, load/thermal/noise, USB signal integrity and panel/harness fit require hardware validation.'}
(ROOT/'routing/rack_interface_audit.json').write_text(json.dumps(record,indent=2)+'\n')
print('Rack power, local 5V, isolated MIDI, audio, single USB harness and VBUS separation checks passed')
