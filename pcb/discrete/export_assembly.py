#!/usr/bin/env python3
"""Export board positions and a draft JLCPCB BOM; sourcing review remains required."""
import csv
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'fabrication'
CLI = '/Applications/KiCad.app/Contents/MacOS/kicad-cli'


def main():
    OUT.mkdir(exist_ok=True)
    native = OUT / 'discrete-kicad-positions.csv'
    subprocess.run([CLI, 'pcb', 'export', 'pos', str(ROOT / 'discrete.kicad_pcb'),
                    '--format', 'csv', '--units', 'mm', '--side', 'both',
                    '--exclude-dnp', '-o', str(native)], check=True)
    with native.open(newline='') as source:
        positions = list(csv.DictReader(source))
    refs = [row['Ref'] for row in positions]
    assert len(refs) == len(set(refs)), 'Duplicate placement references'
    with (ROOT / 'sourcing' / 'bom.csv').open(newline='') as source:
        parts = {row['Reference']: row for row in csv.DictReader(source)}
    assert set(refs) <= parts.keys(), 'Placement reference absent from BOM'
    sourcing = {}
    with (ROOT / 'sourcing' / 'costed_ic_bom.csv').open(newline='') as source:
        for row in csv.DictReader(source):
            for ref in row['References'].replace(',', ' ').split():
                assert ref not in sourcing, 'Duplicate sourcing reference'
                sourcing[ref] = row
    plan = json.loads((ROOT / 'sourcing' / 'assembly_plan.json').read_text())
    sourcing.update(plan['part_overrides'])
    rotation_offsets = plan.get('rotation_offsets_degrees', {})
    assert set(rotation_offsets) <= set(refs), 'Rotation override reference absent from board'
    hand_refs = set(plan['hand_assembly'])
    assert hand_refs <= set(refs), 'Hand assembly reference absent from board'
    manual = [row for row in positions if row['Ref'] in hand_refs]
    positions = [row for row in positions if row['Ref'] not in hand_refs]
    with (OUT / 'discrete-hand-assembly.csv').open('w', newline='') as target:
        writer = csv.writer(target)
        writer.writerow(['Designator', 'Comment', 'Footprint'])
        for row in manual:
            writer.writerow([row['Ref'], parts[row['Ref']]['Value'], row['Package']])
    with (OUT / 'discrete-jlcpcb-cpl.csv').open('w', newline='') as target:
        writer = csv.writer(target)
        writer.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for row in positions:
            x, y, angle = map(float, (row['PosX'], row['PosY'], row['Rot']))
            assert all(math.isfinite(value) for value in (x, y, angle))
            assert row['Side'] in ('top', 'bottom')
            angle += float(rotation_offsets.get(row['Ref'], 0))
            writer.writerow([row['Ref'], f'{x:.6f}mm', f'{y:.6f}mm', row['Side'], f'{angle % 360:.6f}'])
    with (OUT / 'discrete-jlcpcb-bom-DRAFT.csv').open('w', newline='') as target:
        writer = csv.writer(target)
        writer.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Manufacturer Part Number'])
        for row in positions:
            part = parts[row['Ref']]
            source = sourcing.get(row['Ref'], {})
            writer.writerow([part['Value'], row['Ref'], row['Package'],
                             source.get('LCSC ID', ''), source.get('MPN', '')])
    count = sum(bool(sourcing.get(ref, {}).get('LCSC ID')) for ref in [row['Ref'] for row in positions])
    unresolved = [row['Ref'] for row in positions if not sourcing.get(row['Ref'], {}).get('LCSC ID')]
    status = {'smd_placements': len(positions), 'hand_placements': len(manual), 'mapped_candidates': count,
              'unmapped_references': unresolved, 'ready_for_assembly_order': False,
              'remaining_gates': ['Complete exact-MPN procurement and availability review',
                                  'Approve supplier placement/rotation preview',
                                  'Dry-fit exact pots, connector and panel stack',
                                  'Prototype programming and electrical/audio acceptance tests']}
    (OUT / 'assembly_readiness.json').write_text(json.dumps(status, indent=2) + '\n')
    print(f'Validated {len(positions)} JLC placements and {len(manual)} hand placements; {count} have existing LCSC codes (unverified sourcing).')


if __name__ == '__main__':
    main()
