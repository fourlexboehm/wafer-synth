#!/usr/bin/env python3
"""Generate a voice-count-independent stereo mixer: resistor arms into inverting
line amplifiers, whose virtual grounds keep the voices from loading each other."""
from pathlib import Path
import argparse
HERE=Path(__file__).resolve().parent
def chain(name,units):
 lines=[f'.subckt {name} a b vss']
 for i in range(units):
  start='a' if i==0 else f'r{i}';end='b' if i==units-1 else f'r{i+1}'
  lines.append(f'Xr{i} {start} {end} vss voice_res_unit')
 return lines+[f'.ends {name}']
def mixer(voices,arm_units=5,gain=3):
 if not 1<=voices<=32:raise ValueError('voices must be 1..32')
 if not 1<=arm_units<=100:raise ValueError('arm_units must be 1..100')
 if not 1<=gain*arm_units<=100 or gain*arm_units!=int(gain*arm_units):raise ValueError('gain*arm_units must be a whole number of units, 1..100')
 lines=[f'* Generated {voices}-voice stereo mixer; complementary 2:1 pan weights, inverting',f'* gain {gain:g} (favored) / {gain/2:g} into the line outputs. Each base arm uses {arm_units}',f'* identical resistor units. Two line amplifiers share external ibuf.',*chain('voice_mix_arm',arm_units),*chain('voice_mix_feedback',int(gain*arm_units)),'.subckt voice_stereo_mixer '+' '.join(f'v{i}' for i in range(voices))+' left right ibuf ref vdd vss']
 for channel in ['l','r']:
  for i in range(voices):
   favored=(i%2==0)==(channel=='l');node=channel+'m'
   if favored:lines.append(f'X{channel}{i} v{i} {node} vss voice_mix_arm')
   else:lines += [f'X{channel}{i}a v{i} {channel}{i}mid vss voice_mix_arm',f'X{channel}{i}b {channel}{i}mid {node} vss voice_mix_arm']
 lines += ['* 470 Ohm outside each loop isolates cable capacitance at the pad.']
 for side,node in [('left','lm'),('right','rm')]:
  lines += [f'X{side[0]}f {side}_amp {node} vss voice_mix_feedback',f'X{side} ref {node} {side}_amp ibuf vdd vss ota_voice_amp cc_side=70',
            f'X{side[0]}iso {side}_amp {side} vss ppolyf_u r_width=10u r_length=13u']
 lines += ['.ends voice_stereo_mixer']
 return '\n'.join(lines)+'\n'
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--voices',type=int,default=6);p.add_argument('--arm-units',type=int,default=5);p.add_argument('--gain',type=float,default=3);p.add_argument('--output',type=Path,default=HERE/'stereo_mixer.spice');a=p.parse_args()
 try:text=mixer(a.voices,a.arm_units,a.gain)
 except ValueError as e:p.error(str(e))
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(text);print(f'Generated {a.voices}-voice mixer: {a.output}')
