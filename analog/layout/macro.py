"""Netlist -> placed, OpenROAD-routed, DRC/LVS-checked GF180 analog hard macro.

Flow: flatten the project SPICE hierarchy (netlist.py), split wide MOS
devices into parallel single-row leaves, merge series poly-resistor chains
into array leaves, generate the routed leaf cells (leaves.py), pack the
leaves hierarchically so each subcircuit stays local, write a DEF, route all
nets with OpenROAD (global + detailed, Metal2-Metal5), then let Magic read
the routed DEF over the real leaf layouts for GDS, LEF, DRC, extraction and
LVS against the flat schematic. Supplies are routed to full-width Metal5 bands
in the south margin; parent designs extend those bands to their power ring.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import json
import math
import os
import random
import re
import subprocess
import time

import leaves
import netlist
import standard_cells

DBU = 2000
TRACK_PITCH = {'Metal1': .56, 'Metal2': .56, 'Metal3': .56, 'Metal4': .56, 'Metal5': .9}
RES_CHAIN_MAX = 40
# Supply pins: full-width Metal5 bands in the south edge margin, below the
# devices and MIM caps. The chip top extends them sideways to its power ring.
SUPPLY_BANDS = ((1.0, 4.0), (5.5, 8.5))


@dataclass
class Inst:
    name: str
    key: str
    group: str
    conns: dict                    # leaf terminal -> net
    x: float = 0.0
    y: float = 0.0


@dataclass
class Block:
    """A packed rectangle: either one leaf instance or a group of blocks."""
    w: float
    h: float
    items: list = field(default_factory=list)   # (inst, dx, dy)


def _safe(name):
    return re.sub(r'[^A-Za-z0-9_]', '_', name.replace('/', '__'))


def resistor_chains(devices, ports):
    """Series poly-resistor paths whose interior nodes touch nothing else.

    Returns [(devices_in_order, nodes)] with len(nodes) == len(devices) + 1.
    """
    use = defaultdict(list)
    for d in devices:
        for i, n in enumerate(d.nodes):
            use[n].append((d, i))

    def interior(node):
        hits = use[node]
        return (node not in ports and len(hits) == 2 and
                all(d.model in netlist.RES and i < 2 for d, i in hits) and
                len({(d.w, d.l, d.nodes[2]) for d, _ in hits}) == 1)

    def neighbor(dev, node):
        return next(d for d, _ in use[node] if d is not dev)

    seen, chains = set(), []
    for start in (d for d in devices if d.model in netlist.RES):
        if id(start) in seen:
            continue
        # Walk backwards to the chain end (bounded: a closed loop stops at start).
        dev, entry = start, start.nodes[0]
        while interior(entry):
            prev = neighbor(dev, entry)
            if prev is start:
                break
            entry = prev.nodes[0] if prev.nodes[1] == entry else prev.nodes[1]
            dev = prev
        ordered, nodes = [], [entry]
        while True:
            seen.add(id(dev))
            ordered.append(dev)
            exit_node = dev.nodes[1] if dev.nodes[0] == entry else dev.nodes[0]
            nodes.append(exit_node)
            if not interior(exit_node) or id(neighbor(dev, exit_node)) in seen:
                break
            dev, entry = neighbor(dev, exit_node), exit_node
        chains.append((ordered, nodes))
    return chains


def build_instances(devices, ports):
    specs, insts = {}, []
    for d in devices:
        if d.model in standard_cells.PORTS:
            # Taps in each abutted row segment tie wells to metal supply rails.
            conns = dict(zip(standard_cells.PORTS[d.model], d.nodes))
            conns.pop('VNW', None)
            conns.pop('VPW', None)
            insts.append(Inst(_safe(d.path), d.model, d.group, conns))
        elif d.model in netlist.MOS:
            nf = leaves.row_fingers(d.l, d.m)
            key = leaves.mos_key(d.model, d.w, d.l, nf)
            specs[key] = dict(kind='mos', model=d.model, w=d.w, l=d.l, nf=nf)
            for r in range(d.m // nf):
                insts.append(Inst(_safe(d.path) + (f'_r{r}' if d.m > nf else ''), key, d.group,
                                  dict(zip(['D', 'G', 'S', 'B'], d.nodes))))
        elif d.model in netlist.CAP:
            key = leaves.cap_key(d.w, d.l)
            specs[key] = dict(kind='cap', w=d.w, l=d.l)
            insts.append(Inst(_safe(d.path), key, d.group, dict(TOP=d.nodes[0], BOT=d.nodes[1])))
    for chain, nodes in resistor_chains(devices, ports):
        w, l, sub = chain[0].w, chain[0].l, chain[0].nodes[2]
        group = os.path.commonpath([c.path for c in chain]) if len(chain) > 1 else chain[0].group
        group = group if group != chain[0].path else chain[0].group
        for part in range(math.ceil(len(chain) / RES_CHAIN_MAX)):
            seg = chain[part * RES_CHAIN_MAX:(part + 1) * RES_CHAIN_MAX]
            a, b = nodes[part * RES_CHAIN_MAX], nodes[part * RES_CHAIN_MAX + len(seg)]
            key = leaves.res_key(w, l, len(seg))
            specs[key] = dict(kind='res', w=w, l=l, k=len(seg))
            if sub != 'vss':
                raise ValueError(f'{seg[0].path}: poly resistor body must be the VSS substrate')
            insts.append(Inst(_safe(seg[0].path) + f'_chain{len(seg)}', key, group, dict(A=a, B=b)))
    return specs, insts


def skyline(blocks, width, gap):
    """Bottom-left skyline packing into a strip of the given width."""
    sky = [[0.0, width, 0.0]]          # segments: x, length, height
    placed = []
    for b in blocks:
        best = None
        for i, (x, _, _) in enumerate(sky):
            if x + b.w > width + 1e-9:
                break
            y, j, end = 0.0, i, x + b.w + gap
            while j < len(sky) and sky[j][0] < end - 1e-9:
                y = max(y, sky[j][2])
                j += 1
            if best is None or (y + b.h, x) < (best[0] + b.h, best[1]):
                best = (y, x)
        y, x = best
        placed.append((b, x, y))
        top, end = y + b.h + gap, x + b.w + gap
        new = []
        for sx, sl, sh in sky:
            for lo, hi in ((sx, min(sx + sl, x)), (max(sx, end), sx + sl)):
                if hi - lo > 1e-9:
                    new.append([lo, hi - lo, sh])
        new.append([x, min(end, width) - x, top])
        new.sort()
        merged = []
        for seg in new:
            if merged and abs(merged[-1][2] - seg[2]) < 1e-9 and abs(merged[-1][0] + merged[-1][1] - seg[0]) < 1e-9:
                merged[-1][1] += seg[1]
            else:
                merged.append(seg)
        sky = merged
    return placed


SHAPES = (0.25, 0.4, 0.6, 0.8, 1.0, 1.3, 1.7, 2.5, 4)


def _layout(blocks, gap, width):
    placed = skyline(blocks, width, gap)
    w = max(x + b.w for b, x, _ in placed)
    h = max(y + b.h for b, _, y in placed)
    return w, h, placed


def _block(w, h, placed):
    out = Block(w, h)
    for b, x, y in placed:
        out.items += [(inst, x + dx, y + dy) for inst, dx, dy in b.items]
    return out


def pack(options, gap, aspects, trials=200, seed=1, width=None):
    """Pack children, each offered as several candidate shapes.

    Returns one Block per requested aspect: the smallest area found whose
    width/height ratio stays within a factor 1.6 of that aspect. With
    `width`, returns the lowest packing that fits that width instead.
    """
    rng = random.Random(seed)
    combos = [[min(o, key=lambda b: abs(math.log(b.w / b.h))) for o in options]]
    if any(len(o) > 1 for o in options):
        combos += [[rng.choice(o) for o in options] for _ in range(trials)]
    if width is not None:
        fits = []
        for blocks in combos:
            if max(b.w for b in blocks) > width:
                continue
            ordered = sorted(blocks, key=lambda b: (-b.h, -b.w))
            for f in (0.85, 0.9, 0.95, 1.0):
                if max(b.w for b in blocks) > f * width:
                    continue
                w, h, placed = _layout(ordered, gap, f * width)
                fits.append((h, w, placed))
        if not fits:
            raise ValueError(f'no packing fits {width} um wide')
        h, w, placed = min(fits, key=lambda t: (t[0], t[1]))
        return [_block(w, h, placed)]
    best = {}
    for blocks in combos:
        area = sum((b.w + gap) * (b.h + gap) for b in blocks)
        wmin = max(b.w for b in blocks)
        ordered = sorted(blocks, key=lambda b: (-b.h, -b.w))
        for aspect in aspects:
            for f in (0.8, 0.9, 1.0, 1.15, 1.3):
                w, h, placed = _layout(ordered, gap, max(wmin, f * math.sqrt(area * aspect)))
                if abs(math.log((w / h) / aspect)) > math.log(1.6):
                    continue
                if aspect not in best or w * h < best[aspect][0] * best[aspect][1]:
                    best[aspect] = (w, h, placed)
    if not best:   # e.g. one very elongated child: accept its natural shape
        best[aspects[0]] = _layout(combos[0], gap, max(b.w for b in combos[0]))
    return [_block(*v) for v in best.values()]


def place(insts, meta, gap, group_gap, aspect, prefix='', width=None):
    """Hierarchical packing by instance-path groups; returns the best Block.

    Every group keeps its devices together (matched pairs stay adjacent) but
    offers several shapes, so the parent can fit groups together tightly.
    With `width`, the top level packs into that width at the lowest height.
    """
    return min(_place(insts, meta, gap, group_gap, (aspect,), prefix, width), key=lambda b: b.w * b.h)


def _place(insts, meta, gap, group_gap, aspects, prefix, width=None):
    if insts and all(meta[i.key]['kind'] == 'standard' for i in insts):
        # Each group is tap / logic / tap, abutted horizontally. Pack these
        # segments into rows: 2.6 um clears two 0.43 um well overhangs plus
        # the 1.7 um different-potential well-spacing rule.
        segments = defaultdict(list)
        for inst in insts:
            segments[inst.group].append(inst)
        options = []
        for segment in segments.values():
            x, items = 0.0, []
            height = meta[segment[0].key]['size'][1]
            for inst in segment:
                if meta[inst.key]['size'][1] != height:
                    raise ValueError('Mixed standard-cell row heights')
                items.append((inst, x, 0.0))
                x += meta[inst.key]['size'][0]
            options.append([Block(x, height + 2.6, items)])
        packed = pack(options, 0.0, aspects, width=None if width is None else width - 2)
        return [Block(b.w + 2, b.h + 2, [(i, x + 1, y + 1) for i, x, y in b.items]) for b in packed]
    children = defaultdict(list)
    direct = []
    for inst in insts:
        rest = inst.group[len(prefix):].lstrip('/') if inst.group.startswith(prefix) else inst.group
        head = rest.split('/')[0] if rest else ''
        (children[head] if head else direct).append(inst)
    options = [[Block(*meta[i.key]['size'], [(i, 0.0, 0.0)])] for i in direct]
    for head, group in children.items():
        options.append(_place(group, meta, gap, group_gap, SHAPES, (prefix + '/' + head).lstrip('/')))
    return pack(options, group_gap if children else gap, aspects, width=width)


def overlay_caps(caps, devs, meta, width, height, gap):
    """Tile caps over the device area, each near the devices on its top plate.

    Slots come from skyline-packing the caps into the device-region width;
    caps of equal size are then greedily matched to the slot closest to the
    centroid of their TOP-net device pins. Returns the overall width/height.
    """
    if not caps:
        return width, height
    blocks = [Block(*meta[c.key]['size'], [(c, 0.0, 0.0)]) for c in caps]
    slots = skyline(sorted(blocks, key=lambda b: (-b.h, -b.w)), max(width, max(b.w for b in blocks)), gap)
    pins = defaultdict(list)
    for d in devs:
        w, h = meta[d.key]['size']
        for net in d.conns.values():
            pins[net].append((d.x + w / 2, d.y + h / 2))
    by_size = defaultdict(list)
    for b, x, y in slots:
        by_size[(b.w, b.h)].append((x, y))
    for size, free in by_size.items():
        group = [c for c in caps if tuple(meta[c.key]['size']) == size]
        want = {}
        for c in group:
            pts = pins.get(c.conns['TOP']) or [(width / 2, height / 2)]
            want[c.name] = (sum(p[0] for p in pts) / len(pts) - size[0] / 2, sum(p[1] for p in pts) / len(pts) - size[1] / 2)
        pairs = sorted((math.dist(want[c.name], s), c.name, s) for c in group for s in free)
        used_c, used_s = set(), set()
        for _, name, slot in pairs:
            if name in used_c or slot in used_s:
                continue
            c = next(c for c in group if c.name == name)
            c.x, c.y = slot
            used_c.add(name)
            used_s.add(slot)
    return (max(width, max(c.x + meta[c.key]['size'][0] for c in caps)),
            max(height, max(c.y + meta[c.key]['size'][1] for c in caps)))


def pin_plan(ports, west, other='E'):
    """Boundary pin sides: `west` ports on the west edge, others on `other` (E or N)."""
    return {p: ('W' if p in west else other) for p in ports}


def write_def(path, top, insts, meta, ports, sides, die, power):
    w, h = die
    nets = defaultdict(list)
    for inst in insts:
        for term, net in inst.conns.items():
            nets[net].append((inst.name, term))
    lines = ['VERSION 5.8 ;', 'DIVIDERCHAR "/" ;', 'BUSBITCHARS "[]" ;', f'DESIGN {top} ;',
             f'UNITS DISTANCE MICRONS {DBU} ;', f'DIEAREA ( 0 0 ) ( {round(w * DBU)} {round(h * DBU)} ) ;',
             ]
    for layer, pitch in TRACK_PITCH.items():
        step = round(pitch * DBU)
        for axis, extent in (('X', w), ('Y', h)):
            lines.append(f'TRACKS {axis} {step // 2} DO {int(extent * DBU // step)} STEP {step} LAYER {layer} ;')
    lines.append(f'COMPONENTS {len(insts)} ;')
    for inst in insts:
        lines.append(f'- {inst.name} {inst.key} + FIXED ( {round(inst.x * DBU)} {round(inst.y * DBU)} ) N ;')
    lines += ['END COMPONENTS', f'PINS {len(ports)} ;']
    by_side = defaultdict(list)
    for p in ports:
        if p not in power:
            by_side[sides[p]].append(p)
    half = round(.14 * DBU)
    for side, sig in by_side.items():
        if side == 'N':
            # Vertical Metal2 pins spread along the top edge, on the M2 tracks.
            step = round(TRACK_PITCH['Metal2'] * DBU)
            pitch = (w - 40) / max(len(sig), 1)
            for i, p in enumerate(sig):
                x = round((20 + (i + .5) * pitch) * DBU) // step * step + step // 2
                lines.append(f'- {p} + NET {p} + DIRECTION INOUT + USE SIGNAL + PORT + LAYER Metal2 '
                             f'( {-half} 0 ) ( {half} {round(1 * DBU)} ) + FIXED ( {x} {round((h - 1) * DBU)} ) N ;')
            continue
        pitch = (h - 40) / max(len(sig), 1)
        for i, p in enumerate(sig):
            y = leaves.snap(20 + (i + .5) * pitch)
            x = 0 if side == 'W' else w
            lines.append(f'- {p} + NET {p} + DIRECTION INOUT + USE SIGNAL + PORT + LAYER Metal3 '
                         f'( 0 {-half} ) ( {round(1 * DBU)} {half} ) + FIXED ( {round((x if side == "W" else x - 1) * DBU)} {round(y * DBU)} ) N ;')
    for p, (y0, y1) in zip(power, SUPPLY_BANDS):
        half = round((y1 - y0) / 2 * DBU)
        # USE SIGNAL so the macro router still connects the devices to it.
        lines.append(f'- {p} + NET {p} + DIRECTION INOUT + USE SIGNAL + PORT + LAYER Metal5 '
                     f'( 0 {-half} ) ( {round(w * DBU)} {half} ) + FIXED ( 0 {round((y0 + y1) / 2 * DBU)} ) N ;')
    lines += ['END PINS', f'NETS {len(nets)} ;']
    for net, conns in nets.items():
        pin = f' ( PIN {net} )' if net in ports else ''
        lines.append(f'- {_safe(net) if net not in ports else net}{pin} ' + ' '.join(f'( {i} {t} )' for i, t in conns) + ' ;')
    lines += ['END NETS', 'END DESIGN']
    Path(path).write_text('\n'.join(lines) + '\n')
    return nets


ROUTE_TCL = r'''
read_lef {tlef}
read_lef {leaf_lef}
{standard_lef}
read_def {def_in}
set_routing_layers -signal Metal2-Metal5
set_global_routing_layer_adjustment Metal2-Metal5 0.3
global_route -allow_congestion -verbose -congestion_report_file {out}/congestion.rpt
set_thread_count {threads}
detailed_route -output_drc {out}/drt.rpt -droute_end_iter {iters} -verbose 1
write_def {def_out}
'''


def run(cmd, cwd, log, timeout=None, env=None):
    t = time.monotonic()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                          env=dict(os.environ, **(env or {})))
    Path(log).write_text(proc.stdout + proc.stderr)
    return proc, time.monotonic() - t


def write_blackbox(path, top, ports, power, inputs=(), outputs=()):
    """Verilog boundary for synthesis/P&R; ports and order follow the subcircuit."""
    def decl(p):
        return ('input' if p in inputs else 'output' if p in outputs else 'inout') + f' wire {p}'
    signals = [p for p in ports if p not in power]
    body = ',\n'.join(f'    {decl(p)}' for p in signals)
    pwr = ''.join(f'    inout wire {p},\n' for p in power)
    Path(path).write_text(f'// Generated by analog/layout/macro.py from the {top} subcircuit.\n'
                          f'(* blackbox *)\nmodule {top} (\n`ifdef USE_POWER_PINS\n{pwr}`endif\n{body}\n);\nendmodule\n')


def build(top, netlist_path, out, pdk, tlef, west_ports=(), power=('vdd', 'vss'),
          gap=2.0, group_gap=4.0, aspect=1.0, threads=12, iters=64, edge=10.0,
          inputs=(), outputs=(), other_side='E', max_width=None, placement_only=False):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lib = netlist.Library().read(netlist_path)
    devices = lib.flatten(top)
    ports = lib.subckts[top].ports
    cell_root = standard_cells.root(pdk)
    netlist.write_flat(devices, top, ports, out / f'{top}_flat.spice',
                       cell_root / 'spice' / (standard_cells.LIBRARY + '.spice'))
    write_blackbox(out / f'{top}.v', top, ports, power, inputs, outputs)
    specs, insts = build_instances(devices, set(ports))
    meta = leaves.build(specs, out / 'leaves', pdk)
    bad = {k: m['drc'] for k, m in meta.items() if m['drc']}
    if bad:
        raise RuntimeError(f'leaf DRC errors: {bad}')
    cell_models = sorted({d.model for d in devices if d.model in standard_cells.PORTS})
    meta.update(standard_cells.metadata(cell_models, pdk) if cell_models else {})
    if cell_models:
        standard_cells.routing_lef(pdk, out / 'standard_cells.lef')
    # MIM caps occupy only Metal4/Metal5 (bottom plate mostly VSS, shielding
    # what lies below) while every device leaf stays on Metal1/Metal2, so the
    # caps are stacked over the packed devices instead of beside them.
    caps = [i for i in insts if meta[i.key]['kind'] == 'cap']
    devs = [i for i in insts if meta[i.key]['kind'] != 'cap']
    packed = place(devs, meta, gap, group_gap, aspect, width=None if max_width is None else max_width - 2 * edge)
    for inst, dx, dy in packed.items:
        inst.x, inst.y = dx, dy
    w, h = overlay_caps(caps, devs, meta, packed.w, packed.h, gap)
    for inst in insts:
        inst.x, inst.y = leaves.snap(edge + inst.x), leaves.snap(edge + inst.y)
    die = (leaves.snap(w + 2 * edge), leaves.snap(h + 2 * edge))
    sides = pin_plan([p for p in ports if p not in power], set(west_ports), other_side)
    nets = write_def(out / f'{top}_placed.def', top, insts, meta, ports, sides, die, list(power))
    report = dict(top=top, devices=netlist.summary(devices), instances=len(insts),
                  leaf_cells=len(meta), standard_cell_instances=sum(d.model in standard_cells.PORTS for d in devices),
                  nets=len(nets), die_um=list(die),
                  die_mm2=die[0] * die[1] / 1e6,
                  placed_leaf_area_mm2=sum(meta[i.key]['size'][0] * meta[i.key]['size'][1] for i in insts) / 1e6)
    (out / 'route.tcl').write_text(ROUTE_TCL.format(
        tlef=tlef, leaf_lef=out / 'leaves/leaves.lef',
        standard_lef=f'read_lef {out / "standard_cells.lef"}' if cell_models else '',
        def_in=out / f'{top}_placed.def',
        def_out=out / f'{top}_routed.def', out=out, threads=threads, iters=iters))
    if placement_only:
        report['status'] = 'placement only; not routed or signoff qualified'
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        return report
    proc, secs = run(['openroad', '-exit', '-no_init', str(out / 'route.tcl')], out, out / 'openroad.log')
    report['route_seconds'] = round(secs)
    log = (out / 'openroad.log').read_text()
    violations = re.findall(r'Number of violations = (\d+)', log)
    report['drt_violations'] = int(violations[-1]) if violations else None
    if proc.returncode or not (out / f'{top}_routed.def').exists():
        report['error'] = 'openroad failed'
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        raise RuntimeError(f'OpenROAD failed; see {out / "openroad.log"}')
    report.update(magic_signoff(top, out, pdk, tlef, specs, cell_models))
    mark_pins(out / f'{top}.lef', power, inputs, outputs)
    report.update(klayout_drc(top, out, pdk, threads))
    report.update(lvs(top, out, pdk))
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def mark_pins(lef, power, inputs=(), outputs=()):
    """Magic writes every DEF pin as an INOUT signal. Flag the supply bands for
    the top PDN and give the digital pins their direction: without a liberty
    view, OpenROAD takes it from the LEF, and an INOUT control pin is a second
    driver on its net."""
    text = Path(lef).read_text()

    def pin(p):
        block = re.search(rf'^  PIN {re.escape(p)}\n.*?^  END {re.escape(p)}\n', text, re.M | re.S)
        if not block:
            raise RuntimeError(f'{lef}: no {p} pin')
        return block[0]

    for p, use in zip(power, ('POWER', 'GROUND')):
        block = pin(p)
        fixed = re.sub(r'^(\s*)USE \w+ ;', rf'\1USE {use} ;', block, flags=re.M)
        if 'USE ' not in fixed:
            fixed = fixed.replace(f'  PIN {p}\n', f'  PIN {p}\n    USE {use} ;\n', 1)
        text = text.replace(block, fixed)
    for ports, direction in ((inputs, 'INPUT'), (outputs, 'OUTPUT')):
        for p in ports:
            block = pin(p)
            text = text.replace(block, re.sub(r'DIRECTION \w+ ;', f'DIRECTION {direction} ;', block))
    Path(lef).write_text(text)


def magic_signoff(top, out, pdk, tlef, specs, cell_models=()):
    leafdir = out / 'leaves'
    script = ['drc off', 'snap internal', f'lef read {tlef}']
    script += [f'load {leafdir / k}' for k in specs]
    script += [f'load {standard_cells.root(pdk) / "mag" / k}' for k in cell_models]
    script += [f'def read {out / (top + "_routed.def")}', f'load {top}', 'select top cell',
               f'save {top}', f'gds write {top}.gds', f'lef write {top}.lef -hide',
               'extract all', 'ext2spice lvs', 'ext2spice subcircuit on',
               f'ext2spice -o {out / (top + "_extracted.spice")}',
               'ext2spice cthresh 0', f'ext2spice -o {out / (top + "_cap.spice")}',
               'drc on', 'drc style drc(full)', 'drc check', 'drc catchup',
               'puts "MACRO_DRC [drc list count total]"',
               f'puts "MACRO_BOX [box values]"']
    log = leaves.magic(pdk, out, script, 'signoff')
    count = re.search(r'MACRO_DRC (\d+)', log)
    drc_errors = int(count[1]) if count else None
    if drc_errors:
        why = leaves.magic(pdk, out, [f'load {top}', 'drc style drc(full)', 'select top cell',
                                      'drc check', 'drc catchup', 'puts [drc listall why]'], 'drc_why')
        (out / 'drc_why.txt').write_text(why)
    return dict(magic_drc=drc_errors)


def klayout_drc(top, out, pdk, threads):
    """Foundry rule deck, as run by the LibreLane/wafer.space precheck."""
    deck = pdk / 'libs.tech/klayout/tech/drc/gf180mcu.drc'
    db = out / 'klayout_drc.lyrdb'
    db.unlink(missing_ok=True)
    run(['klayout', '-b', '-r', str(deck), '-rd', f'input={out / (top + ".gds")}', '-rd', f'topcell={top}',
         '-rd', 'variant=gf180mcuD', '-rd', 'decks=all,-antenna,-density', '-rd', f'report={db}',
         '-rd', f'threads={threads}', '-rd', 'run_mode=deep'], out, out / 'klayout_drc.log')
    if not db.exists():
        return dict(klayout_drc=None)
    rules = re.findall(r'<item>.*?<category>\'?([^<\']+)\'?</category>', db.read_text(), re.S)
    counts = {r: rules.count(r) for r in sorted(set(rules))}
    return dict(klayout_drc=len(rules), klayout_drc_rules=counts)


def lvs(top, out, pdk):
    rpt = out / 'lvs.rpt'
    rpt.unlink(missing_ok=True)
    proc, _ = run(['netgen', '-batch', 'lvs', f'{out / (top + "_extracted.spice")} {top}',
                   f'{out / (top + "_flat.spice")} {top}',
                   str(pdk / 'libs.tech/netgen/gf180mcuD_setup.tcl'), str(rpt)],
                  out, out / 'netgen.log')
    text = rpt.read_text() if rpt.exists() else ''
    ok = 'Circuits match uniquely.' in text and 'Property errors' not in text
    return dict(lvs='unique match' if ok else 'MISMATCH')
