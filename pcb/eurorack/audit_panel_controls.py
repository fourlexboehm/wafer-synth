#!/usr/bin/env python3
"""Audit physical pot placement and scanner wiring against manufacturer pinouts."""
import json
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent
b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'))
fps={f.GetReference():f for f in b.GetFootprints()}
centers=json.loads((ROOT/'single-board-placement.json').read_text())['pot_centers_board_mm']
def nets(ref):return {a.GetNumber():a.GetNetname() for a in fps[ref].Pads()}
for i,(x,y) in enumerate(centers):
    f=fps['RV'+str(i+1)];assert f.GetOrientationDegrees()==0
    assert abs(p.ToMM(f.GetPosition().x)+7-x)<1e-6
    assert abs(p.ToMM(f.GetPosition().y)-2.5-y)<1e-6
    n=nets(f.GetReference());assert n['1']=='GND' and n['3']=='+3V3' and n['2']=='POT_WIPER_'+str(i)
    mounts=[a for a in f.Pads() if a.GetNumber()=='MP'];assert len(mounts)==2
    for a in mounts:
        assert a.GetDrillShape()==p.PAD_DRILL_SHAPE_OBLONG
        size=a.GetDrillSize();assert abs(p.ToMM(size.x)-2.2)<1e-6 and abs(p.ToMM(size.y)-1.8)<1e-6
    assert abs(p.ToMM(mounts[0].GetPosition().y-mounts[1].GetPosition().y))==8.8
n=nets('U58')
assert {i:n[str(i)] for i in [1,10,11,12,13,14,15,24]}=={1:'POT_COMMON',10:'POT_S0',11:'POT_S1',12:'GND',13:'POT_S3',14:'POT_S2',15:'GND',24:'+3V3'}
for i,pin in enumerate([9,8,7,6,5,4,3,2,23,22,21,20,19,18,17,16]):assert n[str(pin)]=='POT_WIPER_'+str(i)
assert nets('R216')=={'1':'POT_COMMON','2':'POT_ADC'}
assert nets('C226')=={'1':'POT_ADC','2':'GND'}
u=nets('U1')
for pin,net in [('18','POT_S0'),('19','POT_S1'),('27','POT_S2'),('33','POT_S3'),('41','POT_ADC')]:assert u[pin]==net
assert all(f.IsOnLayer(p.B_Cu) for f in fps.values() if f.GetAttributes() & p.FP_SMD)
print('16 pots, mounting slots, scanner channels, ADC connection and single-side SMD placement passed')
