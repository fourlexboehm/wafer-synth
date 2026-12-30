#!/usr/bin/env python3
"""Generate a 12-bit R-2R fine-DAC circuit from identical PDK resistor units."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
lines=['* Unbuffered R-2R fine-voltage DAC candidate, not a complete pitch-current DAC.',
       '* 0..2.5V reference, 5V bit/complement controls; high-impedance output.',
       '* All R and 2R legs use paired identical 2um x 30um unsalicided P-poly units.',
       '.subckt dac_res_unit a b sub',
       'Xr0 a mid sub ppolyf_u r_width=2u r_length=30u',
       'Xr1 mid b sub ppolyf_u r_width=2u r_length=30u',
       '.ends dac_res_unit',
       '.param dac_switch_scale=128 dac_taper=1',
       '.subckt dac_select bit bit_n y ref vdd vss params: weight=1',
       'Xnh y bit ref vss nfet_06v0 w=4u l=0.7u m={max(1,dac_switch_scale/(1+dac_taper*(weight-1)))}',
       'Xph y bit_n ref vdd pfet_06v0 w=8u l=0.7u m={max(1,dac_switch_scale/(1+dac_taper*(weight-1)))}',
       'Xnl y bit_n vss vss nfet_06v0 w=4u l=0.7u m={max(1,dac_switch_scale/(1+dac_taper*(weight-1)))}',
       'Xpl y bit vss vdd pfet_06v0 w=8u l=0.7u m={max(1,dac_switch_scale/(1+dac_taper*(weight-1)))}',
       '.ends dac_select',
       '.subckt fine_dac12 out ref vdd vss '+' '.join(f'b{i} bn{i}' for i in range(12))]
for i in range(12):
    node='out' if i==11 else f'n{i}'
    lines += [f'Xs{i} b{i} bn{i} s{i} ref vdd vss dac_select weight={2**(11-i)}',
              f'Xleg{i}a {node} t{i} vss dac_res_unit',
              f'Xleg{i}b t{i} s{i} vss dac_res_unit']
    if i:
        lines += [f'Xlink{i} {node} n{i-1} vss dac_res_unit']
lines+=['Xterm0 n0 term vss dac_res_unit','Xterm1 term vss vss dac_res_unit',
        '.ends fine_dac12']
(HERE/'fine_dac12.spice').write_text('\n'.join(lines)+'\n')
