#!/usr/bin/env python3
"""Record the JLC04161H-3313 stackup used for the USB calculation."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
path=ROOT/'discrete.kicad_pcb';text=path.read_text()
assert '(stackup' not in text, 'Stackup already present; review it instead of overwriting'
stack='''
        (stackup
            (layer "F.SilkS" (type "Top Silk Screen"))
            (layer "F.Paste" (type "Top Solder Paste"))
            (layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01) (epsilon_r 3.8))
            (layer "F.Cu" (type "copper") (thickness 0.035))
            (layer "dielectric 1" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.1))
            (layer "In1.Cu" (type "copper") (thickness 0.0152))
            (layer "dielectric 2" (type "core") (thickness 1.265) (material "FR4"))
            (layer "In2.Cu" (type "copper") (thickness 0.0152))
            (layer "dielectric 3" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.1))
            (layer "B.Cu" (type "copper") (thickness 0.035))
            (layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01) (epsilon_r 3.8))
            (layer "B.Paste" (type "Bottom Solder Paste"))
            (layer "B.SilkS" (type "Bottom Silk Screen"))
            (copper_finish "ENIG")
            (dielectric_constraints yes)
        )'''
assert text.count('(setup\n')==1
path.write_text(text.replace('(setup\n','(setup\n'+stack+'\n',1))
print('Recorded JLC3313 stackup; run validation and regenerate fabrication outputs')
