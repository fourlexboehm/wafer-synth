#!/usr/bin/env python3
"""Map the digital controls to GF180 5V cells; report cell area, not P&R area."""
import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / 'reports' / 'characterization' / 'digital'
RESULTS.mkdir(parents=True, exist_ok=True)
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--pdk', type=Path, default=ROOT / 'pdk/gf180mcu/gf180mcuD')
parser.add_argument('--top', choices=('composed_control', 'voice_analog_drive'), default='composed_control')
parser.add_argument('--output', type=Path, default=RESULTS / 'digital_area.json')
args = parser.parse_args()
lib = args.pdk.resolve() / 'libs.ref/gf180mcu_fd_sc_mcu7t5v0/lib/gf180mcu_fd_sc_mcu7t5v0__tt_025C_5v00.lib'
if not lib.exists():
    raise SystemExit(f'Missing library: {lib}')
with tempfile.TemporaryDirectory(prefix='wafer-synth-area-') as tmp:
    script = Path(tmp) / 'area.ys'
    quote = lambda path: json.dumps(str(path))
    sources = ' '.join(quote(ROOT/'src'/name) for name in ('composed_control.sv','spi_control.sv','voice_registers.sv','voice_adsr.sv','voice_tuning.sv','osc_measure.sv','voice_analog_drive.sv'))
    script.write_text(f'''read_verilog -sv {sources}
synth -top {args.top} -flatten
dfflibmap -liberty {quote(lib)}
abc -liberty {quote(lib)}
clean
stat -liberty {quote(lib)}
''')
    proc = subprocess.run(['yosys', '-Q', '-T', str(script)], capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit(proc.stdout + proc.stderr)
    match = re.search(rf"Chip area for module '\\{args.top}': ([\d.]+)", proc.stdout)
    if not match:
        raise SystemExit('No mapped cell area found\n' + proc.stdout)
    area = float(match[1]) / 1e6
    result = dict(top=args.top, library=str(lib), cell_area_mm2=area,
                  placement_density_assumption=0.35, placement_area_estimate_mm2=area/0.35,
                  note='Estimate excludes CTS, routing, pads and analog.')
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f'{args.top}: {area:.5f} mm² mapped cells; {area/0.35:.5f} mm² at 35% placement density.')
