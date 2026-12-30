#!/usr/bin/env python3
"""Validate current board and export a bare-board prototype Gerber ZIP.
Run with KiCad's bundled Python so the manifest checker can import pcbnew.
"""
import hashlib, json, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CLI='/Applications/KiCad.app/Contents/MacOS/kicad-cli'
OUT=ROOT/'fabrication'
REPORT=ROOT/'routing'

def run(*args):
    result=subprocess.run([CLI,*map(str,args)],capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    print(result.stdout.strip())

def main():
    REPORT.mkdir(exist_ok=True)
    run('pcb','drc',ROOT/'discrete.kicad_pcb','--schematic-parity','--format','json','-o',REPORT/'drc.json')
    drc=json.loads((REPORT/'drc.json').read_text())
    assert not drc['violations'] and not drc['unconnected_items'] and not drc.get('schematic_parity'), 'DRC or connectivity violations: export blocked'
    run('sch','erc',ROOT/'discrete.kicad_sch','--format','json','-o',REPORT/'erc.json')
    erc=json.loads((REPORT/'erc.json').read_text())
    assert not any(s['violations'] for s in erc['sheets']), 'ERC violations: export blocked'
    run('sch','export','netlist',ROOT/'discrete.kicad_sch','-o',REPORT/'discrete.net')
    subprocess.run([sys.executable,str(ROOT/'check.py'),str(REPORT/'discrete.net')],check=True)
    # Assembly files are regenerated after this gated bare-board export.
    subprocess.run([sys.executable,str(ROOT/'audit_controller.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'audit_hold_buffers.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'audit_panel_controls.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'audit_routes.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'audit_rack_interfaces.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'audit_single_board.py')],check=True)
    if OUT.exists():shutil.rmtree(OUT)
    OUT.mkdir()
    run('pcb','export','gerbers',ROOT/'discrete.kicad_pcb','-o',str(OUT)+'/', '--layers','F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts','--subtract-soldermask')
    run('pcb','export','drill',ROOT/'discrete.kicad_pcb','-o',str(OUT)+'/', '--format','excellon','--excellon-units','mm','--excellon-separate-th')
    files=list(OUT.iterdir())
    assert len([f for f in files if f.suffix=='.drl'])==2, 'Expected separate PTH and NPTH drill files'
    assert all(f.stat().st_size for f in files), 'Empty fabrication file'
    archive=OUT/'eurorack-routing-prototype-gerbers.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):z.write(f,f.name)
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    record={'board_sha256':digest(ROOT/'discrete.kicad_pcb'),'schematic_sha256':{p.name:digest(p) for p in ROOT.glob('*.kicad_sch')},'archive_sha256':digest(archive),'files':{p.name:digest(p) for p in files},'scope':'127 x 112 mm Eurorack electrical prototype: protected rack input, local 5V, isolated MIDI, stereo panel-audio headers and one front USB-C breakout harness. DRC/ERC/parity pass does not qualify analog performance, USB signal integrity, panel/harness fit or firmware. An initial RP2354A firmware target builds but is not hardware-validated.'}
    (OUT/'export_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    subprocess.run([sys.executable,str(ROOT/'export_assembly.py')],check=True)
    print('Prototype fabrication package:',archive)
if __name__=='__main__':main()
