#!/usr/bin/env python3
"""Check the hybrid dual-op-amp pinout and channel allocation independently."""
from pathlib import Path
import pcbnew as p
import wx
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
channels={}
counts={'OPA2192':0,'TL072':0}
for f in b.GetFootprints():
    if 'hold buffers' not in f.GetValue():continue
    kind='OPA2192' if f.GetValue().startswith('OPA2192') else 'TL072'
    assert f.GetValue().startswith(kind),f.GetReference()
    assert 'SOIC-8_3.9x4.9mm_P1.27mm' in str(f.GetFPID().GetLibItemName()),f.GetReference()
    pads={a.GetNumber():a.GetNetname() for a in f.Pads()}
    assert pads['4']=='-12V_A' and pads['8']=='+12V_A',f.GetReference()
    for output,feedback,input_pin in [('1','2','3'),('7','6','5')]:
        hold=pads[input_pin];assert hold.startswith('HOLD_') and hold not in channels
        typ,voice=hold[5:].rsplit('_',1)
        assert pads[output]==typ+'_CV_'+voice
        expected=typ+'_FB_'+voice if typ in ('PITCH','AMP') else pads[output]
        assert pads[feedback]==expected
        assert (typ=='PITCH')==(kind=='OPA2192'),f.GetReference()
        channels[hold]=f.GetReference()
    counts[kind]+=1
assert counts=={'OPA2192':3,'TL072':9},counts
assert set(channels)=={'HOLD_'+typ+'_'+str(v) for v in range(1,7) for typ in ['PITCH','CUTOFF','RES','AMP']}
print('Hybrid buffer package/pin allocation passed: six precision pitch and eighteen TL072 control channels')
