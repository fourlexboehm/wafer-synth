#!/usr/bin/env python3
"""Compare exported schematic nets and PCB pads against the intended pin manifest."""
import json, re, sys
from pathlib import Path
import pcbnew as p
import wx
app=wx.App(False)
wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent

def parse(s):
    tokens=iter(re.findall(r'"(?:\\.|[^"\\])*"|[^\s()]+|[()]',s))
    def rec():
        a=[]
        for t in tokens:
            if t==')':return a
            a.append(rec() if t=='(' else json.loads(t) if t.startswith('"') else t)
        return a
    assert next(tokens)=='('
    return rec()

def children(a,k):return [x for x in a if isinstance(x,list) and x and x[0]==k]
def one(a,k):return next(iter(children(a,k)),None)

assert len(sys.argv)==2,'Supply a KiCad-exported netlist path'
manifest=json.loads((ROOT/'connections.json').read_text())
expected={(r,n):v for r,pins in manifest.items() for n,v in pins.items()}
schematic={}
for net in children(one(parse(Path(sys.argv[1]).read_text()),'nets'),'net'):
    name=one(net,'name')[1]
    for node in children(net,'node'):
        pair=(one(node,'ref')[1],one(node,'pin')[1]);assert pair not in schematic,pair
        schematic[pair]=None if name.startswith('unconnected-') else name.lstrip('/')
physical={}
board=p.LoadBoard(str(ROOT/'wafersynth.kicad_pcb'))
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if fp.GetReference() not in manifest or not pad.GetNumber():continue
        pair=(fp.GetReference(),pad.GetNumber());net=pad.GetNetname() or None
        if net and net.startswith('unconnected-'):net=None
        if pair in physical:assert physical[pair]==net,pair
        physical[pair]=net
for name,actual in [('PCB',physical),('schematic',schematic)]:
    differences={str(k):(expected.get(k),actual.get(k)) for k in set(expected)|set(actual) if expected.get(k)!=actual.get(k) or k not in actual or k not in expected}
    assert not differences,(name+' mismatch',differences)
assert len(manifest)==len(set(manifest))
groups=json.loads((ROOT/'groups.json').read_text())
members=[ref for group in groups.values() for ref in group]
assert len(members)==len(set(members)) and set(members)==set(manifest)
print(f'PASS: {len(manifest)} components, {len(expected)} pin assignments agree between schematic, PCB and manifest; {len(groups)} subsystem sheets')
