#!/usr/bin/env python3
"""Deterministic pitch quantization/sensitivity study; not a PDK mismatch model."""
import json
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / 'reports' / 'characterization' / 'dac'
RESULTS.mkdir(parents=True, exist_ok=True)

OUT = Path(__file__).parent
LOW_NOTE, HIGH_NOTE = 24, 120
CAP_F, SWING_V = 20e-12, 1.5

def frequency(note):
    return 440 * 2 ** ((note - 69) / 12)

def current(note):
    return 2 * CAP_F * SWING_V * frequency(note)

def cents(actual, wanted):
    return 1200 * math.log2(actual / wanted)

low, high = current(LOW_NOTE), current(HIGH_NOTE)
notes = [LOW_NOTE + i / 256 for i in range((HIGH_NOTE-LOW_NOTE)*256+1)]
rows = []
for bits in (12, 14, 16):
    levels = 2**bits-1
    step = (high-low)/levels
    errors = [abs(cents(low+round((current(n)-low)/step)*step,current(n))) for n in notes]
    rows.append(dict(architecture='full_range_linear_current', bits=bits,
                     max_quantization_error_cents=max(errors),
                     bottom_adjacent_step_cents=cents(low+step,low)))
    pitch_step = (HIGH_NOTE-LOW_NOTE)/levels
    rows.append(dict(architecture='log_pitch_word',bits=bits,
                     adjacent_step_cents=pitch_step*100,
                     max_quantization_error_cents=pitch_step*50))
# Fine DAC spans Ibase..2*Ibase; octave scaling multiplies both endpoints.
for bits in (9, 11, 12):
    levels = 2**bits-1
    errors = []
    for n in notes:
        octaves = (n-LOW_NOTE)/12
        coarse = min(7, math.floor(octaves))
        base = low * 2**coarse
        fine = (current(n)/base-1)*levels
        actual = base*(1+round(fine)/levels)
        errors.append(abs(cents(actual,current(n))))
    rows.append(dict(architecture='octave_plus_linear_fine_current',
                     coarse_bits=3,fine_bits=bits,total_control_bits=3+bits,
                     max_quantization_error_cents=max(errors),
                     bottom_adjacent_step_cents=cents(1+1/levels,1)))
# One cent total error is a ceiling, not a per-source allocation.
relative = 2**(1/1200)-1
budget = [dict(note=n,frequency_hz=frequency(n),ideal_current_a=current(n),
               one_cent_current_error_a=current(n)*relative) for n in (24,36,69,96,120)]
result = dict(note='Ideal equations and deterministic quantization only. No silicon accuracy, noise, mismatch or area claims.',
              range_midi=[LOW_NOTE,HIGH_NOTE], timing_capacitance_f=CAP_F,
              triangle_swing_v=SWING_V,current_range_a=[low,high],
              current_q7_5_step_cents=3.125,current_q7_5_max_rounding_error_cents=1.5625,
              architectures=rows,one_cent_sensitivity=budget,
              assumed_additive_current_errors=[dict(offset_a=offset,
                  bottom_pitch_error_cents=cents(low+offset,low),
                  top_pitch_error_cents=cents(high+offset,high))
                  for offset in (1e-12,10e-12,100e-12)],
              one_cent_relative_current_error=relative)
# Check endpoints and quantizer behavior, not a claim of manufacturing yield.
assert math.isclose(high/low,256)
assert next(x for x in rows if x.get('fine_bits')==12)['max_quantization_error_cents'] < .22
(RESULTS/'quality_results.json').write_text(json.dumps(result,indent=2)+'\n')
for row in rows:
    print(row)
print('Current range:',low,'..',high,'A; one-cent bottom budget:',budget[0]['one_cent_current_error_a'],'A')
