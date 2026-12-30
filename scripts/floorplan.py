#!/usr/bin/env python3
"""Half-height (1x0p5) chip floorplan -> LibreLane YAML.

Six synth_voice macros in two rows of three, the shared synth_common macro in
the middle band at the west (analog pad) side, standard cells everywhere else:

    +--------------------------------------------------------------+
    |a| V3 FS  |   d01   | V4 S   |a| V5 FS  |  d2  |   top row     |
    |0|  ana   |         |   ana  |1|  ana   |      |  (flipped)     |
    |-+--------+---------+--------+-+--------+------+               |
    | | common |        digital control (middle band)               |
    |-+--------+---------+--------+-+--------+------+               |
    |a| V0 N   |   d01   | V1 FN  |a| V2 N   |  d2  |   bottom row  |
    +--------------------------------------------------------------+

Voice analog pins (west in N) face the analog channels a0/a12; digital pins
(north in N) face the middle band, where their drivers sit, so each voice
spreads its controls along its full width; d01/d2 are narrow. Top-row
voices are mirrored vertically so every voice's south-margin Metal5 supply
band lies on the core edge; WaferSynth.AnalogSupplyLanes extends those bands
to the core ring, and PDN_OBSTRUCTIONS keeps the core grid's Metal5 out of
the lanes. Analog channels are hard placement keep-outs.
"""
import argparse
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACROS = ROOT / 'build/layout/macros'
SUPPLY_MARGIN = 10.0     # macro south margin holding the Metal5 supply bands
ANALOG_CHANNELS = (40.0, 50.0)   # a0 west of V0, a12 between V1 and V2
HALO = 10.0
SITE = (0.56, 3.92)      # GF018hv5v_mcu_sc7: OpenROAD snaps the core to it
INSET = 4.0              # macros to core edge: clear of the core ring
# The pad and pad-filler LEFs leave their outer ~65 µm (pads start 26 µm in)
# open on every metal; without this band the router escapes there, along the
# die edge under the seal ring, and shorts against the core ring.
EDGE_KEEPOUT = 95.0

WS_IP = {  # required wafer.space marks, placed as in the gf180 project's macros
    'gf180mcu_ws_ip__qrcode_id': ('qrcode_id', lambda d: (26, 26), 'N'),
    'gf180mcu_ws_ip__shuttle_id': ('shuttle_id', lambda d: (26, 175.6), 'E'),
    'gf180mcu_ws_ip__project_id': ('project_id', lambda d: (175.6, 26), 'N'),
    'gf180mcu_ws_ip__marker': ('marker', lambda d: (d[2] - (245 + 36), d[3] - (245 + 36)), 'N'),
    'gf180mcu_ws_ip__logo': ('wafer_space_logo', lambda d: (26, d[3] - 169.25), 'N'),
}


def lef_size(path):
    m = re.search(r'^\s*SIZE ([\d.]+) BY ([\d.]+) ;', Path(path).read_text(), re.M)
    if not m:
        raise SystemExit(f'{path}: no SIZE')
    return float(m[1]), float(m[2])


def area(slot, key):
    m = re.search(rf'^{key}: \[([^\]]+)\]', slot, re.M)
    return [float(v) for v in m[1].split(',')]


def inst_regex(name):
    """PDN_MACRO_CONNECTIONS regex; '..?' absorbs each generate bracket (escaped in odb).

    No braces: LibreLane formats config strings."""
    return '..?'.join(part.replace('.', '[.]') for part in re.split(r'\\?[][]', name))


def r(v):
    return round(v, 3)


def plan(slot_file):
    slot = Path(slot_file).read_text()
    die, core = area(slot, 'DIE_AREA'), area(slot, 'CORE_AREA')
    (sx, sy), (cx0, cy0, cx1, cy1) = SITE, core
    cx0, cy0 = math.ceil(cx0 / sx) * sx, math.ceil(cy0 / sy) * sy
    cx1, cy1 = cx0 + math.floor((cx1 - cx0) / sx) * sx, cy0 + math.floor((cy1 - cy0) / sy) * sy
    core = [r(cx0), r(cy0), r(cx1), r(cy1)]
    cx0, cy0, cx1, cy1 = cx0 + INSET, cy0 + INSET, cx1 - INSET, cy1 - INSET
    vw, vh = lef_size(MACROS / 'synth_voice/synth_voice.lef')
    cw, ch = lef_size(MACROS / 'synth_common/synth_common.lef')
    a0, a12 = ANALOG_CHANNELS
    spare = (cx1 - cx0) - 3 * vw - a0 - a12
    middle = (cy1 - cy0) - 2 * vh
    # Digital pins face the middle band, so d01/d2 only need to clear the halos.
    if spare < 4 * HALO or middle < ch + 2 * HALO:
        raise SystemExit(f'voices {vw}x{vh} do not leave digital channels in core {core}')
    d01 = round(spare * 2 / 3, 1)            # serves two voices' digital edges
    xs = [cx0 + a0, cx0 + a0 + vw + d01, cx0 + a0 + 2 * vw + d01 + a12]
    rows = [(cy0, ['N', 'FN', 'N']), (cy1 - vh, ['FS', 'S', 'FS'])]
    voices, lanes = {}, []
    for row, (y, orients) in enumerate(rows):
        for col, (x, o) in enumerate(zip(xs, orients)):
            voices[f'i_chip_core.i_analog.voice[{row * 3 + col}].macro'] = (r(x), r(y), o)
        lanes.append((y, y + SUPPLY_MARGIN) if row == 0 else (cy1 - SUPPLY_MARGIN, cy1))
    common_y = r(cy0 + vh + (middle - ch) / 2)
    common = {'i_chip_core.i_analog.common': (r(cx0 + a0), common_y, 'N')}
    lanes.append((common_y, common_y + SUPPLY_MARGIN))
    keepouts = [(core[0], core[1], cx0 + a0, core[3])]  # a0, full height
    soft = []
    for y0, y1 in ((core[1], cy0 + vh), (cy1 - vh, core[3])):
        keepouts.append((xs[1] + vw, y0, xs[2], y1))  # a12 beside each row
        # d01/d2 are halo-wide slivers: soft obstructions keep the global placer
        # out (it strands cells there, out of reach of legalization) but keep
        # their rows; the detailed placer needs a row in every band, or its
        # grid skips the band and mis-rounds the macro edges onto well taps.
        soft.append((xs[0] + vw, y0, xs[1], y1))
        soft.append((xs[2] + vw, y0, core[2], y1))
    return dict(die=die, core=core, voices=voices, common=common, lanes=lanes, keepouts=keepouts, soft=soft,
                channels=dict(a0=a0, d01=d01, a12=a12, d2=r(spare - d01)), voice=(vw, vh), common_size=(cw, ch))


def macro_yaml(cell, views, instances):
    out = [f'  {cell}:']
    for kind, path in views:
        out += [f'    {kind}:', f'      - {path}']
    out.append('    instances:')
    for name, (x, y, o) in instances.items():
        out += [f'      "{name}":', f'        location: [{x}, {y}]', f'        orientation: {o}']
    return out


def write(p, output, ip_dir):
    lines = ['# Generated by scripts/floorplan.py; do not edit.', 'MACROS:']
    for cell, (inst, loc, o) in WS_IP.items():
        ip = ip_dir / cell
        lines += macro_yaml(cell, [('gds', ip / f'gds/{cell}.gds'), ('lef', ip / f'lef/{cell}.lef'),
                                   ('vh', ip / f'vh/{cell}.v')], {inst: (*loc(p['die']), o)})
        lines[-4:-4] = ['    lib:', '      "*":', f'        - {ip / f"lib/{cell}.lib"}']
    for cell, insts in (('synth_voice', p['voices']), ('synth_common', p['common'])):
        d = MACROS / cell
        lines += macro_yaml(cell, [('gds', d / f'{cell}.gds'), ('lef', d / f'{cell}.lef'),
                                   ('vh', d / f'{cell}.v')], insts)
    lines += ['', 'PDN_MACRO_CONNECTIONS:']
    lines += [f'- "{inst_regex(n)} VDD VSS vdd vss"' for n in [*p['voices'], *p['common']]]
    lines += ['', 'ANALOG_SUPPLY_MACROS: [synth_voice, synth_common]', 'PDN_OBSTRUCTIONS:']
    lines += [f'- [Metal5, 0, {r(y0)}, {p["die"][2]}, {r(y1)}]' for y0, y1 in p['lanes']]
    lines += ['FP_OBSTRUCTIONS:'] + [f'- [{r(a)}, {r(b)}, {r(c)}, {r(d)}]' for a, b, c, d in p['keepouts']]
    lines += ['PL_SOFT_OBSTRUCTIONS:'] + [f'- [{r(a)}, {r(b)}, {r(c)}, {r(d)}]' for a, b, c, d in p['soft']]
    w, h = p['die'][2], p['die'][3]
    e = EDGE_KEEPOUT
    lines += ['ROUTING_OBSTRUCTIONS:'] + [f'- [Metal{m}, {r(a)}, {r(b)}, {r(c)}, {r(d)}]' for m in range(1, 6)
                                         for a, b, c, d in ((0, 0, w, e), (0, h - e, w, h), (0, 0, e, h), (w - e, 0, w, h))]
    lines += [f'FP_MACRO_HORIZONTAL_HALO: {HALO}', f'FP_MACRO_VERTICAL_HALO: {HALO}', '']
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text('\n'.join(map(str, lines)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--slot', type=Path, default=ROOT / 'librelane/slots/slot_1x0p5.yaml')
    ap.add_argument('--ip', type=Path, default=ROOT / 'third_party/wafer-space/ip', help='wafer.space ID/logo IP directory')
    ap.add_argument('--output', type=Path, default=ROOT / 'build/librelane/floorplan.yaml')
    a = ap.parse_args()
    if 'SLOT_1X0P5' not in a.slot.read_text():
        raise SystemExit('this floorplan is defined for the half-height 1x0p5 slot only')
    p = plan(a.slot)
    write(p, a.output, a.ip.resolve())
    vw, vh = p['voice']
    analog = 6 * vw * vh + p['common_size'][0] * p['common_size'][1]
    core = (p['core'][2] - p['core'][0]) * (p['core'][3] - p['core'][1])
    print(f"core {core / 1e6:.4f} mm2, analog macros {analog / 1e6:.4f} mm2, channels {p['channels']}")
    print(f'wrote {a.output}')
