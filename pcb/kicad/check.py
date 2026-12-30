#!/usr/bin/env python3
"""Check exported schematic and PCB connectivity against the connection manifest.
Usage: KiCad Python check.py /tmp/teensy36.net /tmp/rp2040.net
Does not claim that routing is complete or that passive-symbol ERC proves safety.
"""
import json,re,sys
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
for name,path in zip(['teensy36','rp2040'],sys.argv[1:]):
 manifest=json.loads((ROOT/name/'connections.json').read_text())
 schematic={}
 for net in children(one(parse(Path(path).read_text()),'nets'),'net'):
  n=one(net,'name')[1]
  for node in children(net,'node'):
   pair=(one(node,'ref')[1],one(node,'pin')[1]);assert pair not in schematic,pair
   schematic[pair]=None if n.startswith('unconnected-') else n.removeprefix('/')
 board=p.LoadBoard(str(ROOT/name/(name+'.kicad_pcb')))
 physical={}
 for fp in board.GetFootprints():
  for pad in fp.Pads():
   if fp.GetReference() in manifest and pad.GetNumber():
    pair=(fp.GetReference(),pad.GetNumber());net=pad.GetNetname() or None
    if pair in physical:assert physical[pair]==net,pair
    physical[pair]=net
 expected={(r,n):v for r,pins in manifest.items() for n,v in pins.items()}
 assert physical==expected,('PCB mismatch',name,{k:(expected.get(k),physical.get(k)) for k in set(expected)|set(physical) if expected.get(k)!=physical.get(k)})
 assert schematic==expected,('schematic mismatch',name,{k:(expected.get(k),schematic.get(k)) for k in set(expected)|set(schematic) if expected.get(k)!=schematic.get(k)})
 print(f'PASS {name}: {len(expected)} pin assignments agree in schematic, PCB and manifest')
assert len(sys.argv)==3,'Supply both exported netlist paths'
