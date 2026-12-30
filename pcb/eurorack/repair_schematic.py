#!/usr/bin/env python3
"""Put generated connection coordinates on 50 mil grid and bundle symbols."""
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def section(text, key):
    start=text.index('('+key)+len(key)+1
    depth=1;quoted=False;escape=False
    for end in range(start,len(text)):
        c=text[end]
        if escape:escape=False;continue
        if c=='\\' and quoted:escape=True;continue
        if c=='"':quoted=not quoted
        if not quoted:
            if c=='(':depth+=1
            if c==')':depth-=1
        if depth==0:return text[start:end]
    raise ValueError('Unbalanced '+key)

def repair():
    symbols=[]
    for path in sorted(ROOT.glob('*.kicad_sch')):
        text=path.read_text()
        def snap(match):
            values=[round(float(match[i])/1.27)*1.27 for i in (2,3)]
            return f'({match[1]} {values[0]:.6f} {values[1]:.6f}'
        text=re.sub(r'\((at|xy) (-?\d+(?:\.\d+)?(?:e[-+]?\d+)?) (-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)',snap,text)
        path.write_text(text)
        symbols.append(section(text,'lib_symbols').replace('(symbol "DiscreteSynth:','(symbol "'))
    (ROOT/'DiscreteSynth.kicad_sym').write_text('(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") '+ '\n'.join(symbols)+')\n')
    (ROOT/'sym-lib-table').write_text('(sym_lib_table (lib (name "DiscreteSynth") (type "KiCad") (uri "${KIPRJMOD}/DiscreteSynth.kicad_sym") (options "") (descr "Bundled discrete synth pin-labelled engineering symbols")))\n')
    print('Snapped schematic connection coordinates; bundled DiscreteSynth symbols')
if __name__=='__main__':repair()
