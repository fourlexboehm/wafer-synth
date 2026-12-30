"""Parse a hierarchical project SPICE netlist and flatten it to PDK leaf devices.

Follows ngspice semantics the project decks rely on: `.include` is relative to
the including file, a later global `.param` overrides an earlier one, and a
later `.subckt` definition of the same name replaces the earlier one.
MIM capacitors wider than the 100 um PCell limit become parallel 100 um tiles.
"""
from dataclasses import dataclass, field
from pathlib import Path
import math
import re
import standard_cells

MOS = {'nfet_06v0', 'pfet_06v0'}
RES = {'ppolyf_u'}
CAP = {'cap_mim_2f0_m4m5_noshield'}
LEAF = MOS | RES | CAP
MIM_MAX_UM = 100


@dataclass
class Subckt:
    name: str
    ports: list
    defaults: dict
    body: list = field(default_factory=list)


@dataclass
class Device:
    path: str            # hierarchical instance name, '/'-separated
    model: str
    nodes: list          # MOS: d g s b; RES: a b sub; CAP: top bottom
    w: float             # um; caps: c_width
    l: float             # um; caps: c_length
    m: int = 1

    @property
    def group(self):
        return self.path.rsplit('/', 1)[0] if '/' in self.path else ''


def _number(text):
    text = text.strip()
    scale = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'meg': 1e6}
    match = re.fullmatch(r'([-+]?[\d.]+(?:e[-+]?\d+)?)(meg|[fpnumk])?', text, re.I)
    if not match:
        raise ValueError(text)
    return float(match[1]) * scale.get((match[2] or '').lower(), 1)


def evaluate(text, env):
    text = text.strip().strip("'")
    if text.startswith('{') and text.endswith('}'):
        text = text[1:-1]
    try:
        return _number(text)
    except ValueError:
        pass
    # Engineering suffixes inside expressions, e.g. {2u*k}.
    expr = re.sub(r'(?<![\w.])([\d.]+)(meg|[fpnumk])\b',
                  lambda m: repr(_number(m[0])), text, flags=re.I)
    return float(eval(expr, {'__builtins__': {}, 'max': max, 'min': min, 'abs': abs,
                             'sqrt': math.sqrt}, dict(env)))


def _params(tokens, env):
    out = {}
    for token in tokens:
        key, value = token.split('=', 1)
        out[key.lower()] = evaluate(value, env)
    return out


def _lines(path):
    joined = []
    for raw in Path(path).read_text().splitlines():
        line = raw.split('$')[0].rstrip() if not raw.startswith('*') else ''
        if not line.strip():
            continue
        if line.startswith('+') and joined:
            joined[-1] += ' ' + line[1:].strip()
        else:
            joined.append(line.strip())
    return joined


def _split_params(text):
    # 'name=value' tokens may contain spaces inside braces.
    return re.findall(r'\w+\s*=\s*(?:\{[^}]*\}|\'[^\']*\'|\S+)', text)


class Library:
    def __init__(self):
        self.subckts = {}
        self.globals = {}

    def read(self, path):
        path = Path(path).resolve()
        current = None
        for line in _lines(path):
            lower = line.lower()
            if lower.startswith('.include'):
                self.read(path.parent / line.split(maxsplit=1)[1].strip('"\''))
            elif lower.startswith('.param') and current is None:
                for token in _split_params(line[6:]):
                    key, value = token.split('=', 1)
                    self.globals[key.strip().lower()] = value.strip()
            elif lower.startswith('.subckt'):
                head, _, ptext = line.partition('params:')
                fields = head.split()
                positional = [f for f in fields[2:] if '=' not in f]
                inline = [f for f in fields[2:] if '=' in f] + _split_params(ptext)
                defaults = dict(t.split('=', 1) for t in inline)
                current = Subckt(fields[1], positional, {k.lower(): v for k, v in defaults.items()})
            elif lower.startswith('.ends'):
                self.subckts[current.name] = current
                current = None
            elif current is not None and lower[0] == 'x':
                current.body.append(line)
        return self

    def global_env(self):
        env = {}
        for key, value in self.globals.items():
            env[key] = evaluate(value, env)
        return env

    def flatten(self, top):
        devices = []
        self._expand(top, {}, self.global_env(), '', devices, {})
        return devices

    def _expand(self, name, overrides, genv, prefix, devices, netmap):
        sub = self.subckts[name]
        env = dict(genv)
        for key, value in sub.defaults.items():
            env[key] = evaluate(value, env)
        env.update(overrides)

        def net(node):
            if node in ('0', 'gnd'):
                return 'vss'
            return netmap.get(node, prefix + node)

        for line in sub.body:
            fields = line.split()
            inst = fields[0]
            idx = _model_index(fields)
            model, nodes = fields[idx], [net(n) for n in fields[1:idx]]
            params = _params(_split_params(' '.join(fields[idx + 1:])), env)
            path = prefix + inst
            if model in standard_cells.PORTS:
                terminals = standard_cells.PORTS[model]
                if len(nodes) != len(terminals) or params:
                    raise ValueError(f'{path}: invalid standard-cell instance')
                pins = dict(zip(terminals, nodes))
                if pins.get('VNW', pins['VDD']) != pins['VDD'] or pins.get('VPW', pins['VSS']) != pins['VSS']:
                    raise ValueError(f'{path}: receiver well pins must follow its supplies')
                devices.append(Device(path, model, nodes, 0, 0))
            elif model in self.subckts:
                child = self.subckts[model]
                assert len(child.ports) == len(nodes), (path, child.ports, nodes)
                self._expand(model, params, genv, path + '/', devices, dict(zip(child.ports, nodes)))
            elif model in MOS:
                w, l = params['w'] * 1e6, params['l'] * 1e6
                devices.append(Device(path, model, nodes, round(w, 4), round(l, 4),
                                      int(round(params.get('m', 1)))))
            elif model in RES:
                devices.append(Device(path, model, nodes, round(params['r_width'] * 1e6, 4),
                                      round(params['r_length'] * 1e6, 4)))
            elif model in CAP:
                w, l = round(params['c_width'] * 1e6, 4), round(params['c_length'] * 1e6, 4)
                if w > MIM_MAX_UM or l > MIM_MAX_UM:
                    if w % MIM_MAX_UM or l % MIM_MAX_UM:
                        raise ValueError(f'{path}: cannot tile {w}x{l} um MIM')
                    for i in range(int(w // MIM_MAX_UM) * int(l // MIM_MAX_UM)):
                        devices.append(Device(f'{path}_{i}', model, nodes, MIM_MAX_UM, MIM_MAX_UM))
                else:
                    devices.append(Device(path, model, nodes, round(w, 4), round(l, 4)))
            else:
                raise ValueError(f'{path}: unsupported model {model}')


def _model_index(fields):
    # Last positional token before parameters is the model/subcircuit name.
    positional = [i for i, f in enumerate(fields) if '=' not in f and not f.startswith('{')]
    return positional[-1]


def write_flat(devices, top, ports, path, standard_library=None):
    """Fully evaluated flat netlist: LVS reference and post-layout comparison."""
    lines = [f'* Flattened {top}: generated by analog/layout/netlist.py']
    if any(d.model in standard_cells.PORTS for d in devices):
        if standard_library is None or not Path(standard_library).exists():
            raise ValueError('A foundry SPICE library is required for standard-cell LVS')
        lines.append(f'.include "{Path(standard_library).resolve()}"')
    lines.append(f'.subckt {top} {" ".join(ports)}')
    for d in devices:
        name = 'X' + d.path.replace('/', '.')
        if d.model in standard_cells.PORTS:
            lines.append(f'{name} {" ".join(d.nodes)} {d.model}')
        elif d.model in MOS:
            lines.append(f'{name} {" ".join(d.nodes)} {d.model} w={d.w}u l={d.l}u' + (f' m={d.m}' if d.m > 1 else ''))
        elif d.model in RES:
            lines.append(f'{name} {" ".join(d.nodes)} {d.model} r_width={d.w}u r_length={d.l}u')
        else:
            lines.append(f'{name} {" ".join(d.nodes)} {d.model} c_width={d.w}u c_length={d.l}u')
    lines.append(f'.ends {top}')
    Path(path).write_text('\n'.join(lines) + '\n')


def summary(devices):
    out = {'devices': len(devices), 'fingers': sum(d.m for d in devices if d.model in MOS),
           'nets': len({n for d in devices for n in d.nodes})}
    for kind, models in [('mos', MOS), ('res', RES), ('cap', CAP)]:
        out[kind] = sum(1 for d in devices if d.model in models)
    out['mim_plate_mm2'] = sum(d.w * d.l for d in devices if d.model in CAP) / 1e6
    out['mos_gate_mm2'] = sum(d.w * d.l * d.m for d in devices if d.model in MOS) / 1e6
    return out
