#!/usr/bin/env python3
"""Gate and export only the separate mechanical faceplate."""
import hashlib,json,subprocess,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;CLI='/Applications/KiCad.app/Contents/MacOS/kicad-cli'
board=HERE/'six-voice-faceplate.kicad_pcb';out=HERE/'fabrication';out.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def run(*args):
 p=subprocess.run([CLI,*map(str,args)],capture_output=True,text=True)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 print(p.stdout.strip())
run('pcb','drc',board,'--format','json','-o',HERE/'drc.json')
d=json.loads((HERE/'drc.json').read_text());assert not d['violations'] and not d['unconnected_items']
run('pcb','export','gerbers',board,'-o',str(out)+'/', '--layers','F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts','--subtract-soldermask')
run('pcb','export','drill',board,'-o',str(out)+'/', '--format','excellon','--excellon-units','mm','--excellon-separate-th')
run('pcb','export','svg',board,'-o',HERE/'fabrication-preview.svg','--layers','F.SilkS,Edge.Cuts','--page-size-mode','2','--mode-single','--black-and-white','--exclude-drawing-sheet')
files=sorted(p for p in out.iterdir() if p.suffix in ('.gtl','.gbl','.gts','.gbs','.gto','.gbo','.gm1','.gbrjob','.drl'))
assert len(files)>=9 and any(p.suffix=='.drl' for p in files)
archive=out/'six-voice-faceplate-gerbers.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,p.name)
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
m=json.loads((HERE/'mechanical.json').read_text())
assert sha(HERE.parent/'discrete.kicad_pcb')==m['main_pcb_sha256']
r={'faceplate_sha256':sha(board),'main_pcb_sha256':m['main_pcb_sha256'],'files':{p.name:sha(p) for p in files},'archive_sha256':sha(archive),
   'drc':0,'opens':0,'panel_mm':m['panel_mm'],'thickness_mm':2,'copper':'No copper features; two-layer FR4 mechanical panel, black mask, white silkscreen, no paste or assembly',
   'physical_fit_qualified':False,'note':'Separate faceplate order. Do not substitute for the four-layer synth-board Gerber package.'}
(out/'export_manifest.json').write_text(json.dumps(r,indent=2)+'\n')
print('Verified faceplate archive:',archive)
