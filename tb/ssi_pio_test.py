#!/usr/bin/env python3
"""Instruction-level check of the actual period.pio counting quantum.
Does not model electrical input timing/metastability or PIO silicon.
"""
from pathlib import Path
import re
source=Path(__file__).resolve().parents[1]/'mcu/ssi_rp2354/period.pio'
code=[];labels={}
for line in source.read_text().splitlines():
 line=line.split(';')[0].strip()
 if not line or line.startswith('.'):continue
 if line.endswith(':'):labels[line[:-1]]=len(code)
 else:code.append(line)
for period in (125000,12500,2500):
 for duty in (.1,.5,.9):
  pc=0;t=37;x=0;isr=0;measure=[]
  while len(measure)<8:
   ins=code[pc];delay=re.search(r'\[(\d+)\]',ins);clocks=1+(int(delay[1]) if delay else 0)
   ins=re.sub(r'\s*\[.*\]','',ins);pin=(t%period)<period*duty;npc=(pc+1)%len(code)
   if ins.startswith('wait '):
    expected=int(ins.split()[1])
    if pin!=expected:npc=pc
   elif ins=='mov x, ~null':x=0xffffffff
   elif ins=='mov isr, x':isr=x
   elif ins=='push noblock':measure.append(3*(0xffffffff-isr))
   elif ins.startswith('jmp x-- '):
    previous=x;x=(x-1)&0xffffffff
    if previous:npc=labels[ins.split()[-1]]
   elif ins.startswith('jmp pin '):
    if pin:npc=labels[ins.split()[-1]]
   elif ins.startswith('jmp '):npc=labels[ins.split()[-1]]
   else:raise AssertionError(ins)
   pc=npc;t+=clocks
   assert t<period*30
  assert all(abs(m-period)<=3 for m in measure),(period,duty,measure)
print('PASS: actual PIO program, 1/10/50 kHz at 125 MHz, 10/50/90% duty; counting error within three clocks')
