#!/usr/bin/env python3
"""Check architecture measurements; no claim of transistor-level signoff."""
from pathlib import Path
import re
import subprocess

result = subprocess.run(['ngspice', '-b', 'voice6_tb.spice'],
                        cwd=Path(__file__).parent, capture_output=True, text=True)
log = result.stdout + result.stderr
if result.returncode:
    raise SystemExit(log)
def measurement(name):
    match = re.search(rf'^{name}\s*=\s*([\deE.+-]+)', log, re.M)
    if not match:
        raise SystemExit(f'Missing {name}\n{log}')
    return float(match[1])
def check(condition, label):
    if not condition:
        raise SystemExit(f'FAIL {label}\n{log}')
check(abs(1 / measurement('period_a4') - 440) < 1, 'A4 pitch')
check(abs(1 / measurement('period_a5') - 880) < 2, 'octave pitch')
check(measurement('audio_pp') > 0.1, 'six-voice audio activity')
check(measurement('silent_pp') < 1e-5, 'gate release mute')
row = re.search(r'^0\s+4\.400000e\+02\s+([\deE.+-]+)\s+([\deE.+-]+)', log, re.M)
check(row is not None, 'independent filter AC measurements')
check(abs(float(row[1]) - 0.221621) < 0.001, '100 Hz cutoff')
check(abs(float(row[2]) - 0.976645) < 0.001, '2 kHz cutoff')
print('PASS: pitch, octave, six-voice mix, mute, independent filter cutoffs')
