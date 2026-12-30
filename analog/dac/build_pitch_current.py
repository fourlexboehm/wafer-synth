#!/usr/bin/env python3
"""Physical coarse/fine current experiment; no ideal programmed pitch currents."""
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('--clamped',action='store_true');options=p.parse_args()
HERE=Path(__file__).resolve().parent
base=(HERE/'control_current.spice').read_text().replace('control_current','pitch_current_regulator')
base=base.replace('Xr0 sense rmid vss dac_res_unit\nXr1 rmid vss vss dac_res_unit','\n'.join(f'Xrs{i} {a} {b} vss ppolyf_u r_width=2u r_length=27u' for i,(a,b) in enumerate(zip(['sense','r0','r1','r2'],['r0','r1','r2','vss']))))
lines=['* Coarse/fine pitch current candidate. Fixed 27um sensing resistor segments.',base,
'.subckt pitch_nreduce ref out vss params: ratio=128',
'Xcr ref ref rb vss nfet_06v0 w=2u l=4u m={ratio}',
'Xbr rb rb vss vss nfet_06v0 w=2u l=4u m={ratio}',
'Xco out ref mid vss nfet_06v0 w=2u l=4u',
'Xbo mid rb vss vss nfet_06v0 w=2u l=4u',
'.ends pitch_nreduce',
'.subckt pitch_gate bias gate en en_n vdd vss',
'Xn gate en bias vss nfet_06v0 w=2u l=.7u',
'Xp gate en_n bias vdd pfet_06v0 w=4u l=.7u',
'Xoff gate en vdd vdd pfet_06v0 w=2u l=.7u',
'.ends pitch_gate',
'.subckt pitch_current vdac charge discharge ibias ref vdd vss '+' '.join(f'o{i} on{i}' for i in range(8)),
'* High-resistance equal branches average DAC and reference; finite ladder loading modeled.']
for name,node in [('fine','vdac'),('base','ref')]:
 for i in range(100):
  a=node if i==0 else f'{name}{i}';b='sum' if i==99 else f'{name}{i+1}'
  lines.append(f'X{name}{i} {a} {b} vss dac_res_unit')
lines+=['Xreg sum raw ibias vdd vss vdd vss pitch_current_regulator',
'Xreduce raw p_ref vss pitch_nreduce ratio=128',
'Xp_ref_base p_rb p_rb vdd vdd pfet_06v0 w=2u l=4u m=256',
'Xp_ref_cas p_ref p_ref p_rb vdd pfet_06v0 w=2u l=4u m=256']
for k in range(8):
 lines += [f'Xgateb{k} p_rb bg{k} o{k} on{k} vdd vss pitch_gate',f'Xgatec{k} p_ref cg{k} o{k} on{k} vdd vss pitch_gate']
 for label,node in [('sinkref','n_ref'),('source','discharge')]:
  lines += [f'Xp{k}_{label}b mid{k}_{label} bg{k} vdd vdd pfet_06v0 w=2u l=4u m={2**k}',f'Xp{k}_{label}c branch{k}_{label} cg{k} mid{k}_{label} vdd pfet_06v0 w=2u l=4u m={2**k}']
  if options.clamped:lines += [f'Xoffclamp{k}_{label} branch{k}_{label} o{k} vdd vdd pfet_06v0 w=.8u l=4u']
  lines += [f'Xisolate{k}_{label} {node} on{k} branch{k}_{label} vdd pfet_06v0 w=2u l=4u']
lines+=['Xsink n_ref charge vss pitch_nreduce ratio=1','.ends pitch_current']
(HERE/('pitch_current_clamped.spice' if options.clamped else 'pitch_current.spice')).write_text('\n'.join(lines)+'\n')
