#!/usr/bin/env python3
"""Independent pin/package checks against RP2350 datasheet and TLV743P DBV pinout."""
import json
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));fps={f.GetReference():f for f in b.GetFootprints()}
assert 'U3' not in fps, 'External flash footprint still present'
assert 'RP2354A' in fps['U1'].GetValue()
assert 'QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm' in fps['U1'].GetFPID().GetLibItemName().c_str()
expected={2:'TUNE_1',3:'TUNE_2',4:'TUNE_3',5:'TUNE_4',40:'TUNE_5',8:'TUNE_6',32:'WAVE_LATCH',17:'WAVE_OE_N',1:'+3V3',6:'+1V1',11:'+3V3',20:'+3V3',21:'XIN',22:'XOUT',23:'+1V1',24:'SWCLK',25:'SWDIO',26:'RUN',30:'+3V3',38:'+3V3',39:'+1V1',44:'+3V3',45:'+3V3',46:'+3V3',47:'GND',49:'+3V3',50:'GND',51:'USB_DM',52:'USB_DP',53:'+3V3',54:'+3V3',60:'QSPI_SS',61:'GND'}
def nets(ref):return {int(a.GetNumber()):a.GetNetname() for a in fps[ref].Pads() if a.GetNumber()}
u=nets('U1')
for pin,net in expected.items():assert u[pin]==net,(pin,u[pin],net)
for pin,net in {18:'POT_S0',19:'POT_S1',27:'POT_S2',33:'POT_S3',41:'POT_ADC'}.items():assert u[pin]==net,(pin,u[pin],net)
for pin,net in {16:'PANEL_SHIFT_N',37:'MIDI_RX',36:'USB_VBUS_SENSE'}.items():assert u[pin]==net,(pin,u[pin],net)
for pin in [7,35,42,48,55,56,57,58,59]:assert u[pin].startswith('unconnected-'),(pin,u[pin])
ldo=nets('U2');assert {i:ldo[i] for i in [1,2,3,5]}=={1:'+3V3',2:'GND',3:'+3V3',5:'+1V1'}
assert ldo[4].startswith('unconnected-')
assert all(not t.GetNetname().startswith('QSPI_') or t.GetNetname()=='QSPI_SS' for t in b.GetTracks())
for ref in ['C10','C11']:assert fps[ref].GetValue()=='15p C0G 5% 50V'
assert 'CL10pF' in fps['Y1'].GetValue()
for ref in ['U24','U28','U32','U36','U40','U44']:
 assert fps[ref].GetValue()=='SSI2131SS-TU'
 assert 'SOIC-16_3.9x9.9mm_P1.27mm' in fps[ref].GetFPID().GetLibItemName().c_str()
report={'mcu':'RP2354A','flash':'2 MB in-package; U3 removed','core_supply':'TLV74311PDBVR external 1.1V; VREG_FB grounded; VREG_LX NC; VREG_AVDD/VIN powered','crystal':'ABM8-272-T3 CL10pF; two 15pF C0G load capacitors','oscillators':'6 x SSI2131SS-TU SOIC-16; included in BOM/CPL','scope':'Pin assignments/package identity. Does not replace hardware bring-up or firmware validation.'}
(ROOT/'routing/controller_audit.json').write_text(json.dumps(report,indent=2)+'\n')
print('Controller pin, package, flash removal and oscillator checks passed')
