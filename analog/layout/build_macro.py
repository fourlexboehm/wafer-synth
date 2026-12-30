#!/usr/bin/env python3
"""Generate a routed, DRC/LVS-checked analog hard macro from a SPICE subcircuit."""
from pathlib import Path
import argparse
import fnmatch
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import macro  # noqa: E402

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--top', required=True)
p.add_argument('--netlist', type=Path, required=True)
p.add_argument('--output', type=Path)
p.add_argument('--pdk', type=Path, default=ROOT / 'pdk/gf180mcu/gf180mcuD')
p.add_argument('--west', default='', help='comma-separated ports on the west edge')
p.add_argument('--other-side', choices='EN', default='E', help='edge for the non-west ports')
p.add_argument('--aspect', type=float, default=1.0, help='width/height target')
p.add_argument('--max-width', type=float, help='die width limit in um; packs to it at the lowest height (overrides --aspect)')
p.add_argument('--gap', type=float, default=2.0)
p.add_argument('--group-gap', type=float, default=4.0)
p.add_argument('--edge-margin', type=float, default=10.0, help='device-to-outline margin in um (minimum 9.5 for supply bands)')
p.add_argument('--inputs', default='', help='comma-separated glob patterns of input ports')
p.add_argument('--outputs', default='', help='comma-separated glob patterns of output ports')
p.add_argument('--threads', type=int, default=12)
p.add_argument('--placement-only', action='store_true', help='emit placed DEF and footprint report; do not route/sign off')
a = p.parse_args()
if a.edge_margin < 9.5:
    p.error('--edge-margin must be at least 9.5 um to clear the supply bands')
pdk = a.pdk.resolve()
tlef = pdk / 'libs.ref/gf180mcu_fd_sc_mcu7t5v0/techlef/gf180mcu_fd_sc_mcu7t5v0__nom.tlef'
out = a.output or ROOT / 'build/layout/macros' / a.top
ports = macro.netlist.Library().read(a.netlist).subckts[a.top].ports
match = lambda spec: {q for q in ports if any(fnmatch.fnmatchcase(q, g) for g in spec.split(',') if g)}
report = macro.build(a.top, a.netlist, out, pdk, tlef, west_ports=[w for w in a.west.split(',') if w],
                     gap=a.gap, group_gap=a.group_gap, aspect=a.aspect, threads=a.threads,
                     inputs=match(a.inputs), outputs=match(a.outputs), other_side=a.other_side, max_width=a.max_width,
                     placement_only=a.placement_only, edge=a.edge_margin)
print(json.dumps(report, indent=2))
if not a.placement_only and (report.get('klayout_drc') != 0 or report.get('lvs') != 'unique match' or report.get('drt_violations')):
    raise SystemExit('macro checks failed: ' + str(out / 'report.json'))
