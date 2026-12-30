"""Foundry cells used by the in-voice serial receiver, retained as physical leaves."""
from pathlib import Path
import re

LIBRARY = 'gf180mcu_fd_sc_mcu7t5v0'
PORTS = {
    LIBRARY + '__dffq_1': 'D CLK Q VDD VNW VPW VSS'.split(),
    LIBRARY + '__dffrnq_1': 'D RN CLK Q VDD VNW VPW VSS'.split(),
    LIBRARY + '__dffsnq_1': 'D SETN CLK Q VDD VNW VPW VSS'.split(),
    LIBRARY + '__buf_4': 'I Z VDD VNW VPW VSS'.split(),
    LIBRARY + '__inv_4': 'I ZN VDD VNW VPW VSS'.split(),
    LIBRARY + '__filltie': 'VDD VSS'.split(),
}


def root(pdk):
    return Path(pdk) / 'libs.ref' / LIBRARY


def metadata(models, pdk):
    text = (root(pdk) / 'lef' / (LIBRARY + '.lef')).read_text()
    result = {}
    for model in models:
        block = re.search(rf'^MACRO {re.escape(model)}\s*\n(.*?)^END {re.escape(model)}\s*$', text, re.M | re.S)
        if not block:
            raise ValueError(f'Missing physical cell {model}')
        size = re.search(r'\bSIZE ([\d.]+) BY ([\d.]+)', block[1])
        if not size or not (root(pdk) / 'mag' / (model + '.mag')).exists():
            raise ValueError(f'Incomplete physical views for {model}')
        result[model] = dict(kind='standard', size=[float(size[1]), float(size[2])],
                             terminals=PORTS[model])
    return result


def routing_lef(pdk, output):
    """Match the analog router's signal-routed supplies without editing the PDK."""
    text = (root(pdk) / 'lef' / (LIBRARY + '.lef')).read_text()
    for pin in ('VDD', 'VSS'):
        pattern = rf'(^  PIN {pin}\s*\n.*?^  END {pin}\s*$)'
        text = re.sub(pattern, lambda match: re.sub(r'\bUSE (POWER|GROUND)\s*;', 'USE SIGNAL ;', match[0]),
                      text, flags=re.M | re.S)
    Path(output).write_text(text)
