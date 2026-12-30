"""Routed GF180 leaf cells for automatic analog macro assembly.

Every leaf keeps its internal wiring on Metal1/Metal2 and exposes Metal2 pins,
so Metal3-Metal5 stay free above devices for the OpenROAD router:

* MOS row: one PDK PCell row (nf fingers, guard ring without top/bottom
  metal). Sources rise on M2 to an S bus above the ring, drains fall to a D
  bus below it, the M1 gate strap exits upward to a G pad, the body tie is a
  B pad on the left ring contact. Larger `m` is split into parallel rows by
  the caller so the router, not the leaf, ties rows together.
* Resistor chain: PDK ppolyf_u array (nx strips, no guard ring, see route_res);
  M1 jumpers join adjacent strip ends alternately at top and bottom, so each
  strip remains an individual 30 um schematic resistor.
* MIM: PDK cap_mim_2p0fF PCell, TOP pin = Metal5 plate, BOT pin = Metal4 plate.

Geometry is derived from the generated PCell, never from assumed pitches.
Coordinates are microns; every leaf is shifted so its bounding box starts at 0,0.
"""
from pathlib import Path
import os
import re
import subprocess

GRID = 0.005
MOS_PITCH_MARGIN = 1.22   # finger pitch beyond L, used only to choose row splits
ROW_MAX_UM = 90
MIM_HALO = 2.6   # >= M4 tab reach (1.1) + MIMTM.1 (1.2), with margin


def snap(v):
    return round(round(v / GRID) * GRID, 3)


def mos_key(model, w, l, nf):
    return f'{model}_w{w:g}_l{l:g}_nf{nf}'.replace('.', 'p')


def res_key(w, l, k):
    return f'ppolyf_u_w{w:g}_l{l:g}_k{k}'.replace('.', 'p')


def cap_key(w, l):
    return f'mim_{w:g}x{l:g}'.replace('.', 'p')


def row_fingers(l, m):
    """Largest divisor of m whose row stays within ROW_MAX_UM."""
    limit = max(1, int(ROW_MAX_UM // (l + MOS_PITCH_MARGIN)))
    return max(d for d in range(1, m + 1) if m % d == 0 and d <= limit)


def magic(pdk, workdir, script, name):
    path = Path(workdir) / f'{name}.tcl'
    path.write_text('\n'.join(script + ['quit -noprompt']) + '\n')
    proc = subprocess.run(['magic', '-dnull', '-noconsole', '-rcfile',
                           str(pdk / 'libs.tech/magic/gf180mcuD.magicrc'), path.name],
                          cwd=workdir, env=dict(os.environ, PDK_ROOT=str(pdk.parent)),
                          capture_output=True, text=True, timeout=3600)
    log = proc.stdout + proc.stderr
    (Path(workdir) / f'{name}.log').write_text(log)
    if proc.returncode or re.search(r'^Error|invalid command|not in the edit cell', log, re.M):
        raise RuntimeError(f'magic {name} failed; see {path.with_suffix(".log")}')
    return log


def mag_rects(path):
    rects, layer = {}, None
    for line in Path(path).read_text().splitlines():
        if line.startswith('<<'):
            layer = line.strip('<> ')
        elif line.startswith('rect ') and layer:
            rects.setdefault(layer, []).append([int(v) * GRID for v in line.split()[1:5]])
    return rects


def bbox(rects, skip=('checkpaint',)):
    xs = [r for layer, rs in rects.items() if layer not in skip for r in rs]
    return [min(r[0] for r in xs), min(r[1] for r in xs), max(r[2] for r in xs), max(r[3] for r in xs)]


class Painter:
    """Accumulates Magic paint commands and the rectangles drawn per layer."""

    def __init__(self):
        self.cmds, self.shapes = [], []

    def rect(self, x0, y0, x1, y1, layer):
        x0, y0, x1, y1 = map(snap, (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        self.cmds += [f'box values {x0}um {y0}um {x1}um {y1}um', f'paint {layer}']
        self.shapes.append((layer, [x0, y0, x1, y1]))
        return [x0, y0, x1, y1]

    def wire(self, x0, y0, x1, y1, layer, width):
        h = width / 2
        return self.rect(min(x0, x1) - h, min(y0, y1) - h, max(x0, x1) + h, max(y0, y1) + h, layer)

    def via1(self, x, y):
        # Via1 0.26 um; 0.06 um M1/M2 enclosure on all sides.
        self.rect(x - .19, y - .19, x + .19, y + .19, 'metal1')
        self.rect(x - .19, y - .19, x + .19, y + .19, 'metal2')
        self.rect(x - .13, y - .13, x + .13, y + .13, 'via1')


def _centers(rs):
    return sorted({(snap((r[0] + r[2]) / 2), snap((r[1] + r[3]) / 2)) for r in rs})


def route_mos(key, rects, kind):
    """Return (painter, pins) for one MOS row. kind 'n' or 'p'.

    Devices at least 1.6 um wide carry both S and D buses on M2 across the
    active area itself: vias land only on their own contact columns, and the
    bus crosses the other columns' M1 without touching it. The gate strap
    exits over the metal-free top of the guard ring, where the G pad sits.
    Narrower devices fall back to S/D buses above/below the ring.
    """
    sd = rects['mvndiffc' if kind == 'n' else 'mvpdiffc']
    ring_c = rects['mvpsubdiffcont' if kind == 'n' else 'mvnsubdiffcont']
    ring = rects['mvpsubdiff' if kind == 'n' else 'mvnsubdiff']
    gates = rects['polycontact']
    ring_top = max(r[3] for r in ring)
    ring_bot = min(r[1] for r in ring)
    cols = sorted({snap((r[0] + r[2]) / 2) for r in sd})
    sd_top = max(r[3] for r in sd) + .055
    sd_bot = min(r[1] for r in sd) - .055
    ymid = snap((sd_top + sd_bot) / 2)
    inside = sd_top - sd_bot >= 1.6
    p = Painter()
    pins = {}
    # Gate: M1 strap 0.235 um above the S/D contact metal, across all gate pads.
    gx = sorted((r[0], r[2]) for r in gates)
    strap_y0 = snap(sd_top + .235)
    strap_y1 = max(strap_y0 + .3, max(r[3] for r in gates))
    p.rect(gx[0][0] - .055, strap_y0, gx[-1][1] + .055, strap_y1, 'metal1')
    for x0, x1 in gx:  # merge each pad into the strap without a notch
        p.rect(x0 - .055, min(r[1] for r in gates), x1 + .055, strap_y1, 'metal1')
    ring_inner_top = max(r[1] for r in ring if r[3] == ring_top)
    g_pad = snap((ring_inner_top + ring_top) / 2) if inside else snap(ring_top + 1.8)
    gmid = gx[len(gx) // 2]
    gxc = snap((gmid[0] + gmid[1]) / 2)
    p.rect(gxc - .19, strap_y0, gxc + .19, g_pad + .19, 'metal1')
    p.via1(gxc, g_pad)
    pins['G'] = [('metal2', [gxc - .19, g_pad - .19, gxc + .19, g_pad + .19])]
    scols, dcols = cols[0::2], cols[1::2]
    if inside:
        s_bus, d_bus = snap(sd_top - .4), snap(sd_bot + .4)
        for x in scols:
            p.via1(x, s_bus)
        for x in dcols:
            p.via1(x, d_bus)
    else:
        s_bus, d_bus = snap(ring_top + .8), snap(ring_bot - .8)
        for i, x in enumerate(cols):
            p.via1(x, ymid)
            p.wire(x, ymid, x, s_bus if i % 2 == 0 else d_bus, 'metal2', .38)
    pins['S'] = [('metal2', p.rect(scols[0] - .19, s_bus - .19, scols[-1] + .19, s_bus + .19, 'metal2'))]
    pins['D'] = [('metal2', p.rect(dcols[0] - .19, d_bus - .19, dcols[-1] + .19, d_bus + .19, 'metal2'))]
    # Body: left ring contact strip.
    left = min(ring_c, key=lambda r: r[0])
    bx = snap((left[0] + left[2]) / 2)
    by = snap(left[1] + .5)
    p.via1(bx, by)
    pins['B'] = [('metal2', [bx - .19, by - .19, bx + .19, by + .19])]
    return p, pins


def route_res(key, rects, k):
    """Series-connect k strips; pins A (strip 0 bottom), B (last strip far end).

    Drawn without the PCell guard ring: its P+ tap sits 0.27 um from the
    resistor P+ implant, which the foundry KLayout deck flags (PP.2 >= 0.4 um)
    although Magic accepts it. The body terminal is the p-substrate, tied to
    VSS by the MOS leaves' taps.
    """
    pads = rects['polycontact']
    ring_top = max(r[3] for r in pads) + .3
    ring_bot = min(r[1] for r in pads) - .3
    ymid = (max(r[3] for r in pads) + min(r[1] for r in pads)) / 2
    top = sorted((r for r in pads if (r[1] + r[3]) / 2 > ymid), key=lambda r: r[0])
    bot = sorted((r for r in pads if (r[1] + r[3]) / 2 < ymid), key=lambda r: r[0])
    assert len(top) == len(bot) == k, (key, len(top), len(bot))
    p = Painter()
    for j in range(k - 1):
        row = top if j % 2 == 0 else bot
        a, b = row[j], row[j + 1]
        p.rect(a[2], a[1], b[0], a[3], 'metal1')
    pins = {}

    def exit_pin(pad, upward, name):
        x = snap((pad[0] + pad[2]) / 2)
        y = snap((pad[1] + pad[3]) / 2)
        p.via1(x, y)
        ye = snap(ring_top + .8) if upward else snap(ring_bot - .8)
        p.wire(x, y, x, ye, 'metal2', .38)
        pins[name] = [('metal2', p.rect(x - .25, ye - .25, x + .25, ye + .25, 'metal2'))]

    exit_pin(bot[0], False, 'A')
    last_top = (k - 1) % 2 == 0
    exit_pin(top[k - 1] if last_top else bot[k - 1], last_top, 'B')
    return p, pins


def pcell(spec):
    kind = spec['kind']
    if kind == 'mos':
        return (f"gf180mcu::{spec['model']}_draw [dict merge [gf180mcu::{spec['model']}_defaults] "
                f"{{w {spec['w']} l {spec['l']} nf {spec['nf']} m 1 guard 1 full_metal 0 "
                f"topc 1 botc 0 glc 1 grc 1 gtc 0 gbc 0}}]")
    if kind == 'res':
        return (f"gf180mcu::ppolyf_u_draw [dict merge [gf180mcu::ppolyf_u_defaults] "
                f"{{w {spec['w']} l {spec['l']} nx {spec['k']} snake 0 guard 0}}]")
    return (f"gf180mcu::cap_mim_2p0fF_draw [dict merge [gf180mcu::cap_mim_2p0fF_defaults] "
            f"{{w {spec['w']} l {spec['l']} bconnect 0}}]")


def build(specs, out, pdk):
    """specs: {key: spec}. Writes <key>.mag/.gds and leaves.lef; returns metadata."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for key in specs:
        for suffix in ('.mag', '.ext', '.gds'):
            (out / (key + suffix)).unlink(missing_ok=True)
    script = []
    for key, spec in specs.items():
        script += [f'load {key} -silent', 'box values 0 0 0 0', pcell(spec), f'save {key}']
    magic(pdk, out, script, 'leaves_pcell')
    meta, script = {}, []
    for key, spec in specs.items():
        rects = mag_rects(out / f'{key}.mag')
        if spec['kind'] == 'mos':
            p, pins = route_mos(key, rects, 'n' if spec['model'].startswith('n') else 'p')
        elif spec['kind'] == 'res':
            p, pins = route_res(key, rects, spec['k'])
        else:
            p = Painter()
            # Magic paints the MIM types over the plate interior. The bottom
            # plate is reached from its exposed rim through a short M4 tab and
            # via3 to an M3 pin; the top plate through an M5 tab. All M4 near
            # the plate stays inside a keep-out ring (MIMTM.1: 1.2 um to any
            # other M4) that the LEF obstructs on M4/M5, M4 is also blocked
            # under the M5 tab so no via4 lands near the cap (MIMTM.2/.5).
            # A floating M5 dot (inside the M5 keep-out) extends the cell box
            # over the ring corner without touching devices stacked underneath.
            plate = rects['metal4']
            px0, py0 = min(r[0] for r in plate), min(r[1] for r in plate)
            px1, py1 = max(r[2] for r in plate), max(r[3] for r in plate)
            top = rects['mimcapcontact'][0]
            ymid, xmid = snap((py0 + py1) / 2), snap((top[0] + top[2]) / 2)
            vx = snap(px0 - .7)
            p.rect(px0 - 1.1, ymid - 1, px0 + .3, ymid + 1, 'metal4')
            for vy in (ymid - .5, ymid + .5):
                p.rect(vx - .14, vy - .14, vx + .14, vy + .14, 'via3')
            p.rect(px0 - MIM_HALO - 2, ymid - 1, px0 - .3, ymid + 1, 'metal3')
            p.rect(xmid - 1, top[3] - 1, xmid + 1, py1 + MIM_HALO + 2, 'metal5')
            p.rect(px1 + MIM_HALO - 1, py0 - MIM_HALO, px1 + MIM_HALO, py0 - MIM_HALO + 1, 'metal5')
            pins = {'TOP': [('metal5', [xmid - 1, py1 + MIM_HALO, xmid + 1, py1 + MIM_HALO + 2])],
                    'BOT': [('metal3', [px0 - MIM_HALO - 2, ymid - 1, px0 - MIM_HALO, ymid + 1])]}
            keepout = [px0 - MIM_HALO, py0 - MIM_HALO, px1 + MIM_HALO, py1 + MIM_HALO]
            cap_obs = [('metal4', keepout), ('metal5', keepout),
                       ('metal4', [xmid - 1.5, py1, xmid + 1.5, py1 + MIM_HALO + 2]),
                       ('metal3', [px0 - MIM_HALO, ymid - 1, px0 - .3, ymid + 1])]
        drawn = dict(rects)
        for layer, r in p.shapes:
            drawn.setdefault(layer, []).append(r)
        x0, y0, x1, y1 = bbox(drawn)
        # Keep the outline on the 0.005 um grid after the shift to the origin.
        dx, dy = -snap(x0), -snap(y0)
        size = [snap(x1 - x0), snap(y1 - y0)]
        shift = lambda r: [snap(r[0] + dx), snap(r[1] + dy), snap(r[2] + dx), snap(r[3] + dy)]
        terminals = {'mos': 'D G S B', 'res': 'A B', 'cap': 'TOP BOT'}[spec['kind']].split()
        script += [f'load {key}', *p.cmds]
        for i, name in enumerate(terminals):
            layer, r = pins[name][0]
            script += [f'box values {r[0]}um {r[1]}um {r[2]}um {r[3]}um', f'label {name} center {layer}', f'port make {i + 1}']
        # DEF placement puts the cell bounding box's lower-left at the component
        # location. Finish DRC first so no checkpaint area inflates that box.
        # Magic's DEF reader misscales FIXED_BBOX (set by the PCell) once it
        # rescales the database for DEF units, so drop it and move all
        # geometry so the plain bounding box starts at the origin.
        big = 1e5
        script += ['property FIXED_BBOX {}', f'box values {-big}um {-big}um {big}um {big}um', 'select area', f'move {dx}um {dy}um',
                   'select clear', 'drc check', 'drc catchup', f'save {key}', f'gds write {key}.gds']
        obs = [(m, shift(r)) for m, r in cap_obs] if spec['kind'] == 'cap' else []
        if spec['kind'] in ('mos', 'res'):
            pin_rects = {tuple(r) for v in pins.values() for _, r in v}
            obs = [('metal1', [0, 0, size[0], size[1]])]
            obs += [(layer, shift(r)) for layer, r in p.shapes if layer == 'metal2' and tuple(r) not in pin_rects]
        meta[key] = dict(spec, size=size, terminals=terminals,
                         pins={n: [(layer, shift(r)) for layer, r in v] for n, v in pins.items()},
                         obs=obs)
    magic(pdk, out, script, 'leaves_route')
    check = ['drc style drc(full)']
    for key in specs:
        check += [f'load {key}', 'select top cell', 'drc check', 'drc catchup',
                  f'puts "LEAF_DRC {key} [drc list count total]"']
    log = magic(pdk, out, check, 'leaves_drc')
    counts = dict(re.findall(r'LEAF_DRC (\S+) (\d+)', log))
    for key in specs:
        meta[key]['drc'] = int(counts.get(key, -1))
    write_lef(meta, out / 'leaves.lef')
    return meta


LEF_LAYER = {'metal1': 'Metal1', 'metal2': 'Metal2', 'metal3': 'Metal3', 'metal4': 'Metal4', 'metal5': 'Metal5'}


def write_lef(meta, path):
    lines = ['VERSION 5.7 ;', 'BUSBITCHARS "[]" ;', 'DIVIDERCHAR "/" ;']
    for key, m in meta.items():
        w, h = m['size']
        lines += [f'MACRO {key}', '  CLASS BLOCK ;', '  ORIGIN 0 0 ;', f'  SIZE {w:.3f} BY {h:.3f} ;']
        for name in m['terminals']:
            lines += [f'  PIN {name}', '    DIRECTION INOUT ;', '    USE SIGNAL ;', '    PORT']
            for layer, r in m['pins'][name]:
                lines += [f'      LAYER {LEF_LAYER[layer]} ;', '        RECT ' + ' '.join(f'{v:.3f}' for v in r) + ' ;']
            lines += ['    END', f'  END {name}']
        if m['obs']:
            lines.append('  OBS')
            for layer, r in m['obs']:
                lines += [f'    LAYER {LEF_LAYER[layer]} ;', '      RECT ' + ' '.join(f'{v:.3f}' for v in r) + ' ;']
            lines.append('  END')
        lines.append(f'END {key}')
    lines.append('END LIBRARY')
    Path(path).write_text('\n'.join(lines) + '\n')
