#!/usr/bin/env python3
"""Generate the WS180-6 minimal motherboard KiCad project.

Reads nothing, writes:
  kicad/ws1806_motherboard.kicad_pro
  kicad/ws1806_motherboard.kicad_sch
  kicad/ws1806_motherboard.kicad_pcb

Design source of truth is pcb/README.md (minimal Teensy 3.6 hookup).
Connector is the wafer.space 70-pin mezzanine, motherboard side
(LCSC C19089262, HCTL HC-PBB40C-70DS). Pad geometry below matches the
official wafer.space footprint exactly (2x35, 0.4 mm pitch, 0.2x0.7 pads,
rows at y=+-1.54). Teensy pad coordinates match XenGi teensy.pretty
Teensy35_36 so a real Teensy 3.6 drops in.

COB PIN MAPPING (single dict to edit when the final run mapping lands):
  connector pin -> (die signal, motherboard net)
Only the signals in COB_MAP are used; every other pin is NC.
IREF/VREF ride on in_1/in_0 positions: the stock default COB only breaks
out an_0/an_1, so the WS180-6 COB must be routed custom (wafer.space
allows user-definable traces) to bring analog[2]/analog[3] to those pins.
"""
import uuid
from pathlib import Path

OUT = Path(__file__).with_name("kicad")
PROJ = "ws1806_motherboard"

def U():
    return str(uuid.uuid4())

# ---------------------------------------------------------------- maps
# connector pin -> (die pad name, net)
COB_MAP = {
    7:  ("rst_n",   "RST_N"),
    8:  ("clk",     "CLK"),
    9:  ("VDD_IO",  "+5V_A"),
    10: ("GND",     "GND"),
    11: ("VDD_CORE","+5V_A"),
    18: ("GND",     "GND"),
    19: ("PWR_AUX", "+5V_A"),
    24: ("VDD_IO",  "+5V_A"),
    25: ("GND",     "GND"),
    26: ("in_1",    "IREF"),      # custom COB: analog[2]
    27: ("in_0",    "VREF"),      # custom COB: analog[3]
    28: ("an_1",    "AUDIO_R"),   # analog[1]
    29: ("an_0",    "AUDIO_L"),   # analog[0]
    44: ("VDD_IO",  "+5V_A"),
    45: ("GND",     "GND"),
    46: ("VDD_CORE","+5V_A"),
    48: ("bidir_24","MISO_COB"),
    49: ("bidir_23","SPI_CS"),
    51: ("bidir_21","SPI_SCK"),
    53: ("GND",     "GND"),
    54: ("PWR_AUX", "+5V_A"),
    55: ("bidir_19","SPI_MOSI"),
    61: ("GND",     "GND"),
    62: ("VDD_IO",  "+5V_A"),
}
# full default pin names for the symbol (run-1/run-2 1x0p5, for reference)
COB_PIN_NAME = {
    1:"bidir_5",2:"bidir_4",3:"bidir_3",4:"bidir_2",5:"bidir_1",6:"bidir_0",
    7:"rst_n",8:"clk",9:"VDD_IO",10:"GND",11:"VDD_CORE",
    12:"in_11",13:"in_10",14:"in_9",15:"in_8",16:"in_7",17:"in_6",
    18:"GND",19:"PWR_AUX",20:"in_5",21:"in_4",22:"in_3",23:"in_2",
    24:"VDD_IO",25:"GND",26:"in_1",27:"in_0",28:"an_1",29:"an_0",
    30:"bidir_39",31:"bidir_38",32:"bidir_37",33:"bidir_36",34:"bidir_35",
    35:"bidir_34",36:"bidir_33",37:"bidir_32",38:"bidir_31",39:"bidir_30",
    40:"bidir_29",41:"bidir_28",42:"bidir_27",43:"bidir_26",
    44:"VDD_IO",45:"GND",46:"VDD_CORE",47:"bidir_25",48:"bidir_24",
    49:"bidir_23",50:"bidir_22",51:"bidir_21",52:"bidir_20",
    53:"GND",54:"PWR_AUX",55:"bidir_19",56:"bidir_18",57:"bidir_17",
    58:"bidir_16",59:"bidir_15",60:"bidir_14",
    61:"GND",62:"VDD_IO",63:"bidir_13",64:"bidir_12",65:"bidir_11",
    66:"bidir_10",67:"bidir_9",68:"bidir_8",69:"bidir_7",70:"bidir_6",
}
# Teensy 3.6 (XenGi numbering): pin -> (arduino name, net or None)
TEENSY_MAP = {
    1:  ("GND", "GND"),
    5:  ("D3", "CLK"),        # 10 MHz PWM clock out
    11: ("D9", "RST_N"),
    12: ("D10", "SPI_CS"),
    13: ("D11", "SPI_MOSI"),
    14: ("D12", "MISO_T"),
    27: ("GND", "GND"),
    39: ("GND", "GND"),
    40: ("D13", "SPI_SCK"),
    53: ("VIN", "+5V_USB"),
}
TEENSY_PIN_NAME = {  # XenGi Teensy3.6 symbol, pins 1..60
    1:"GND",2:"D0",3:"D1",4:"D2",5:"D3",6:"D4",7:"D5",8:"D6",9:"D7",
    10:"D8",11:"D9",12:"D10",13:"D11",14:"D12",15:"3V3",16:"D24",
    17:"D25",18:"D26",19:"D27",20:"D28",21:"D29",22:"D30",23:"D31",
    24:"D32",25:"VBAT",26:"3V3b",27:"GNDb",28:"PROGRAM",29:"RESET",
    30:"D33",31:"D34",32:"D35",33:"D36",34:"D37",35:"D38",36:"D39",
    37:"DAC0",38:"DAC1",39:"GNDc",40:"D13",41:"D14",42:"D15",43:"D16",
    44:"D17",45:"D18",46:"D19",47:"D20",48:"D21",49:"D22",50:"D23",
    51:"3V3c",52:"AGND",53:"VIN",54:"VUSB",55:"AREF",56:"A10",57:"A11",
    58:"5V",59:"A26",60:"A25",
}
NETS = ["", "GND", "+5V_A", "+5V_USB", "CLK", "RST_N", "SPI_CS", "SPI_SCK",
        "SPI_MOSI", "MISO_COB", "MISO_T", "IREF", "VREF", "AUDIO_L",
        "AUDIO_L_AC", "AUDIO_R", "AUDIO_R_AC"]
NET_ID = {n: i for i, n in enumerate(NETS)}

PASSIVES = [  # ref, value, footprint, net1, net2
    ("FB1", "ferrite", "0805", "+5V_USB", "+5V_A"),
    ("C1", "100nF", "0805", "+5V_A", "GND"),
    ("C2", "100uF/10V", "ELEC_R5", "+5V_A", "GND"),
    ("R1", "1k", "0805", "MISO_COB", "MISO_T"),
    ("R2", "2k", "0805", "MISO_T", "GND"),
    ("R3", "390k 1%", "0805", "IREF", "GND"),
    ("R4", "560R", "0805", "+5V_A", "VREF"),
    ("C3", "10uF", "1206", "VREF", "GND"),
    ("C4", "10uF", "1206", "AUDIO_L", "AUDIO_L_AC"),
    ("R5", "100k", "0805", "AUDIO_L_AC", "GND"),
    ("C5", "10uF", "1206", "AUDIO_R", "AUDIO_R_AC"),
    ("R6", "100k", "0805", "AUDIO_R_AC", "GND"),
]

# ---------------------------------------------------------------- helpers
def font(sz=1.27):
    return f"(effects (font (size {sz} {sz})))"

def sch_property(name, value, x, y, hide=False):
    h = "\n\t\t\t(hide yes)" if hide else ""
    return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at {x} {y} 0){h}\n'
            f'\t\t\t{font()}\n\t\t)')

def sch_pindef(number, name, x, y, angle=0):
    return (f'\t\t\t(pin passive line\n\t\t\t\t(at {x} {y} {angle})\n'
            f'\t\t\t\t(length 2.54)\n\t\t\t\t(name "{name}" {font()})\n'
            f'\t\t\t\t(number "{number}" {font()})\n\t\t\t)')

def sch_symbol_def(lib, ref, unit_count, units):
    # units: list of (unit_index, [(number, name, side), ...]); side L/R
    s = [f'\t\t(symbol "{lib}"',
         '\t\t\t(exclude_from_sim no)', '\t\t\t(in_bom yes)',
         '\t\t\t(on_board yes)', '\t\t\t(in_pos_files yes)',
         '\t\t\t(duplicate_pin_numbers_are_jumpers no)',
         f'\t\t\t(property "Reference" "{ref}"\n\t\t\t\t(at 0 -12 0)\n\t\t\t\t{font()}\n\t\t\t)',
         f'\t\t\t(property "Value" "{lib.split(":")[1]}"\n\t\t\t\t(at 0 12 0)\n\t\t\t\t{font()}\n\t\t\t)',
         f'\t\t\t(property "Footprint" ""\n\t\t\t\t(at 0 0 0)\n\t\t\t\t(hide yes)\n\t\t\t\t{font()}\n\t\t\t)',
         f'\t\t\t(property "Datasheet" ""\n\t\t\t\t(at 0 0 0)\n\t\t\t\t(hide yes)\n\t\t\t\t{font()}\n\t\t\t)',
         '\t\t\t(embedded_fonts no)']
    for ui, pins in units:
        w = 20
        h = len(pins) * 2.54 + 5
        s.append(f'\t\t\t(symbol "{lib.split(":")[1]}_{ui}_1"')
        s.append(f'\t\t\t\t(rectangle (start {-w/2} {h/2}) (end {w/2} {-h/2}) '
                 '(stroke (width 0.254) (type default)) (fill (type background)))')
        for i, (num, name, side) in enumerate(pins):
            y = h/2 - 2.54 - i * 2.54
            if side == "R":
                s.append(sch_pindef(num, name, w/2, round(y, 2), 180))
            else:
                s.append(sch_pindef(num, name, -w/2, round(y, 2), 0))
        s.append('\t\t\t)')
    s.append('\t\t)')
    return "\n".join(s)

def sch_instance(lib, ref, value, footprint, x, y, unit, unit_pins, path_uuid):
    s = [f'\t(symbol (lib_id "{lib}") (at {x} {y} 0) (unit {unit})',
         '\t\t(in_bom yes)', '\t\t(on_board yes)', '\t\t(dnp no)',
         '\t\t(fields_autoplaced yes)', f'\t\t(uuid "{U()}")',
         sch_property("Reference", ref, x, y - 8),
         sch_property("Value", value, x, y + 8),
         f'\t\t(property "Footprint" "{footprint}"\n\t\t\t(at {x} {y} 0)\n\t\t\t(hide yes)\n\t\t\t{font()}\n\t\t)',
         f'\t\t(property "Datasheet" ""\n\t\t\t(at {x} {y} 0)\n\t\t\t(hide yes)\n\t\t\t{font()}\n\t\t)']
    for pin in unit_pins:
        s.append(f'\t\t(pin "{pin[0]}" (uuid "{U()}"))')
    s.append(f'\t\t(instances (project "{PROJ}" (path "/{path_uuid}" '
             f'(reference "{ref}") (unit {unit}))))')
    s.append('\t)')
    return "\n".join(s)

def sch_wire(x1, y1, x2, y2):
    return (f'\t(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) '
            f'(stroke (width 0.1524) (type default)) (uuid "{U()}"))')

def sch_label(name, x, y, justify="left"):
    return (f'\t(label "{name}" (at {x} {y} 0) (fields_autoplaced yes) '
            f'(uuid "{U()}") (effects (font (size 1.27 1.27)) (justify {justify} bottom)))')

def sch_text(text, x, y):
    safe = text.replace('"', "'")
    return (f'\t(text "{safe}" (at {x} {y} 0) (uuid "{U()}") '
            f'(effects (font (size 1.27 1.27)) (justify left top)))')

# ---------------------------------------------------------------- schematic
def build_sch():
    L = []
    L.append('(kicad_sch (version 20250101) (generator "eeschema") '
             '(generator_version "10.0")')
    L.append(f'\t(uuid "{U()}")')
    L.append('\t(paper "A3")')
    L.append('\t(title_block (title "WS180-6 motherboard (minimal)") '
             '(date "2026-10-10") (rev "v1") (company "wafer-synth"))')
    L.append('\t(lib_symbols)')
    # library symbols
    cob_u1 = [(i, COB_PIN_NAME[i], "L") for i in range(1, 36)]
    cob_u2 = [(i, COB_PIN_NAME[i], "L") for i in range(36, 71)]
    t_u1 = [(i, TEENSY_PIN_NAME[i], "L") for i in range(1, 31)]
    t_u2 = [(i, TEENSY_PIN_NAME[i], "L") for i in range(31, 61)]
    lib = []
    lib.append(sch_symbol_def("mylib:COB70", "J", 2, [(1, cob_u1), (2, cob_u2)]))
    lib.append(sch_symbol_def("mylib:TEENSY36", "U", 2, [(1, t_u1), (2, t_u2)]))
    lib.append(sch_symbol_def("mylib:R", "R", 1, [(1, [("1", "", "L"), ("2", "", "R")])]))
    lib.append(sch_symbol_def("mylib:C", "C", 1, [(1, [("1", "", "L"), ("2", "", "R")])]))
    lib.append(sch_symbol_def("mylib:U3LM", "U", 1, [(1, [("1", "A", "L"), ("2", "K", "L")])]))
    lib.append(sch_symbol_def("mylib:JACK", "J", 1, [(1, [("T", "TIP", "L"), ("R", "RING", "L"), ("S", "SLEEVE", "L")])]))
    L.append('\t(lib_symbols')
    for sym in lib:
        # strip outer wrapper indent quirk: symbols already indented; insert as-is
        L.append(sym)
    L.append('\t)')  # end lib_symbols

    # placement: y grows downward on screen; coordinates in mm
    # left column pins at box_x-10, endpoint at box_x-12.54
    J1A = (170, 60)
    J1B = (170, 165)
    T1 = (45, 60)
    T2 = (45, 165)
    BOXW = 20
    # instances
    L.append(sch_instance("mylib:COB70", "J1", "COB-70-mezz",
             "Connector_Mezzanine:CONN-SMD_70P-P0.40_HC-PBB40C-70DS-0.4V-3.0-02",
             J1A[0], J1A[1], 1, cob_u1, U()))
    L.append(sch_instance("mylib:COB70", "J1", "COB-70-mezz",
             "Connector_Mezzanine:CONN-SMD_70P-P0.40_HC-PBB40C-70DS-0.4V-3.0-02",
             J1B[0], J1B[1], 2, cob_u2, U()))
    L.append(sch_instance("mylib:TEENSY36", "U1", "Teensy-3.6",
             "mylib:Teensy35_36", T1[0], T1[1], 1, t_u1, U()))
    L.append(sch_instance("mylib:TEENSY36", "U1", "Teensy-3.6",
             "mylib:Teensy35_36", T2[0], T2[1], 2, t_u2, U()))

    def pin_xy(box, idx_in_unit, unit_len, side="L"):
        h = unit_len * 2.54 + 5
        y = box[1] + h/2 - 2.54 - idx_in_unit * 2.54
        x = box[0] + BOXW/2 if side == "R" else box[0] - BOXW/2
        return (round(x, 2), round(y, 2))

    def stub_label(box, idx, unit_len, net, side="L"):
        x, y = pin_xy(box, idx, unit_len, side)
        if side == "R":
            L.append(sch_wire(x + 2.54, y, x + 2.54 + 6, y))
            L.append(sch_label(net, x + 2.54 + 6, y, justify="right"))
        else:
            L.append(sch_wire(x - 2.54, y, x - 2.54 - 6, y))
            L.append(sch_label(net, x - 2.54 - 6, y))

    # COB stubs (unit A pins 1..35 -> idx 0..34; unit B 36..70 -> idx 0..34)
    for pin, (_, net) in COB_MAP.items():
        if pin <= 35:
            stub_label(J1A, pin - 1, 35, net)
        else:
            stub_label(J1B, pin - 36, 35, net)
    # Teensy stubs
    for pin, (_, net) in TEENSY_MAP.items():
        if net is None:
            continue
        if pin <= 30:
            stub_label(T1, pin - 1, 30, net)
        else:
            stub_label(T2, pin - 31, 30, net)

    # passives: pin1 left, pin2 right; U2/jacks use exact pin rows
    px = 250
    py = 40
    for ref, val, fp, n1, n2 in PASSIVES:
        pins = [("1", "", "L"), ("2", "", "R")]
        L.append(sch_instance("mylib:R" if ref[0] in "RF" else "mylib:C",
                 ref, val, f"mylib:{fp}", px, py, 1, pins, U()))
        stub_label((px, py), 0, 2, n1, "L")
        stub_label((px, py), 1, 2, n2, "R")
        py += 14
    # VREF shunt: pin1 A -> GND, pin2 K -> VREF (both left, exact rows)
    L.append(sch_instance("mylib:U3LM", "U2", "LM4040-2.5", "mylib:SOT-23",
             px, py, 1, [("1", "A", "L"), ("2", "K", "L")], U()))
    stub_label((px, py), 0, 2, "GND")
    stub_label((px, py), 1, 2, "VREF")
    py += 14
    for ref, sig in (("J2", "AUDIO_L_AC"), ("J3", "AUDIO_R_AC")):
        pins = [("T", "TIP", "L"), ("R", "RING", "L"), ("S", "SLEEVE", "L")]
        L.append(sch_instance("mylib:JACK", ref, "6.35mm-mono", "mylib:Jack_6.35mm",
                 px, py, 1, pins, U()))
        stub_label((px, py), 0, 3, sig)
        stub_label((px, py), 1, 3, "GND")
        stub_label((px, py), 2, 3, "GND")
        py += 16

    L.append(sch_text("Nets join by label. Unused J1/U1 pins are NC.", 20, 285))
    L.append(sch_text("IREF/VREF use in_1/in_0 COB positions: needs custom COB routing (see kicad_gen.py).", 20, 292))
    L.append(sch_text("MISO: chip 5V -> 1k/2k divider -> Teensy 3.3V. Teensy VIN=USB 5V feeds FB1.", 20, 299))
    L.append('\t(sheet_instances (path "/" (page "1")))')
    L.append(')')
    return "\n".join(L)

# ---------------------------------------------------------------- pcb
def fp_text(kind, text, x, y, layer):
    return (f'\t\t(fp_text {kind} "{text}" (at {x} {y}) (layer "{layer}") '
            f'(uuid "{U()}") {font(1.0)})')

def pad_smd(num, x, y, w, h, net):
    nid = NET_ID[net]
    return (f'\t\t(pad "{num}" smd rect (at {x} {y}) (size {w} {h}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (net {nid} "{net}") (uuid "{U()}"))')

def pad_th(num, x, y, drill, dia, net, shape="circle"):
    nid = NET_ID[net]
    return (f'\t\t(pad "{num}" thru_hole {shape} (at {x} {y}) (size {dia} {dia}) '
            f'(drill {drill}) (layers "*.Cu" "*.Mask") (net {nid} "{net}") (uuid "{U()}"))')

def footprint_open(ref, value, fpname, x, y, rot=0):
    return [f'\t(footprint "{fpname}" (version 20241001) (generator "pcbnew")',
            f'\t\t(layer "F.Cu") (uuid "{U()}") (at {x} {y} {rot})',
            f'\t\t(property "Reference" "{ref}" (at 0 -4) (layer "F.SilkS") (uuid "{U()}") {font(1.0)})',
            f'\t\t(property "Value" "{value}" (at 0 4) (layer "F.Fab") (uuid "{U()}") {font(1.0)})',
            f'\t\t(property "Footprint" "{fpname}" (at 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}") {font(1.0)})',
            '\t\t(attr smd)']

def footprint_close():
    return ['\t)']

def fp_rect_courtyard(x1, y1, x2, y2):
    return (f'\t\t(fp_line (start {x1} {y1}) (end {x2} {y1}) (stroke (width 0.05) '
            f'(type solid)) (layer "F.CrtYd") (uuid "{U()}"))\n'
            f'\t\t(fp_line (start {x2} {y1}) (end {x2} {y2}) (stroke (width 0.05) '
            f'(type solid)) (layer "F.CrtYd") (uuid "{U()}"))\n'
            f'\t\t(fp_line (start {x2} {y2}) (end {x1} {y2}) (stroke (width 0.05) '
            f'(type solid)) (layer "F.CrtYd") (uuid "{U()}"))\n'
            f'\t\t(fp_line (start {x1} {y2}) (end {x1} {y1}) (stroke (width 0.05) '
            f'(type solid)) (layer "F.CrtYd") (uuid "{U()}"))')

def chip_0805(ref, value, x, y, net1, net2):
    f = footprint_open(ref, value, "mylib:R_0805", x, y)
    f.append(pad_smd("1", -0.95, 0, 1.0, 1.3, net1))
    f.append(pad_smd("2", 0.95, 0, 1.0, 1.3, net2))
    f.append(fp_rect_courtyard(-1.9, -1.5, 1.9, 1.5))
    f += footprint_close()
    return f

def chip_1206(ref, value, x, y, net1, net2):
    f = footprint_open(ref, value, "mylib:C_1206", x, y)
    f.append(pad_smd("1", -1.6, 0, 1.1, 1.6, net1))
    f.append(pad_smd("2", 1.6, 0, 1.1, 1.6, net2))
    f.append(fp_rect_courtyard(-2.6, -1.7, 2.6, 1.7))
    f += footprint_close()
    return f

def build_pcb():
    P = []
    P.append('(kicad_pcb (version 20241001) (generator "pcbnew") (generator_version "10.0")')
    P.append('\t(general (thickness 1.6))')
    P.append('\t(paper "A3")')
    P.append('\t(layers')
    for lid, name, typ in [(0,"F.Cu","signal"),(31,"B.Cu","signal"),(34,"B.Adhes","user"),
                           (39,"F.Adhes","user"),(33,"F.Paste","user"),(32,"B.Paste","user"),
                           (37,"F.SilkS","user"),(36,"B.SilkS","user"),(35,"F.Mask","user"),
                           (30,"B.Mask","user"),(29,"Dwgs.User","user"),(28,"Cmts.User","user"),
                           (27,"Eco1.User","user"),(26,"Eco2.User","user"),(24,"Edge.Cuts","user"),
                           (25,"Margin","user"),(22,"F.CrtYd","user"),(23,"B.CrtYd","user"),
                           (21,"F.Fab","user"),(20,"B.Fab","user")]:
        P.append(f'\t\t({lid} "{name}" {typ})')
    P.append('\t)')
    P.append('\t(setup (pad_to_mask_clearance 0.05) (pcbplotparams '
             '(layerselection 0x00000000_00000000_55555555_5755f5ff) '
             '(plot_on_all_layers_selection 0x0) (mode 1) (useauxorigin no)))')
    for nid, name in enumerate(NETS):
        P.append(f'\t(net {nid} "{name}")')
    P.append('\t(net_class "Default" "all nets" (clearance 0.2) '
             '(trace_width 0.25) (via_dia 0.8) (via_drill 0.4) (uvia_dia 0.3) (uvia_drill 0.1))')

    F = []
    # J1 mezzanine, exact pad geometry from wafer.space footprint
    f = footprint_open("J1", "COB-70-mezz",
        "Connector_Mezzanine:CONN-SMD_70P-P0.40_HC-PBB40C-70DS-0.4V-3.0-02", 70, 28)
    for i in range(1, 36):
        x = round(-6.8 + (i - 1) * 0.4, 2)
        net = COB_MAP.get(i, (None, ""))[1]
        f.append(pad_smd(str(i), x, 1.54, 0.2, 0.7, net))
    for i in range(36, 71):
        x = round(6.8 - (i - 36) * 0.4, 2)
        net = COB_MAP.get(i, (None, ""))[1]
        f.append(pad_smd(str(i), x, -1.54, 0.2, 0.7, net))
    f.append(fp_rect_courtyard(-8.5, -3.5, 8.5, 3.5))
    f += footprint_close()
    F += f

    # U1 Teensy 3.6, pad coords from XenGi teensy.pretty
    tnet = {}
    for pin, (_, net) in TEENSY_MAP.items():
        tnet[str(pin)] = net
    f = footprint_open("U1", "Teensy-3.6", "mylib:Teensy35_36", 36, 42)
    f[-1] = '\t\t(attr through_hole)'
    for k in range(24):
        num = str(k + 1)
        f.append(pad_th(num, round(-29.21 + k * 2.54, 2), 7.62, 1.1, 1.7, tnet.get(num, "")))
    for k in range(24):
        num = str(53 - k)
        f.append(pad_th(num, round(-29.21 + k * 2.54, 2), -7.62, 1.1, 1.7, tnet.get(num, "")))
    for k, num in enumerate(["25", "26", "27", "28", "29"]):
        f.append(pad_th(num, 16.51, round(5.08 - k * 2.54, 2), 1.1, 1.7, tnet.get(num, "")))
    for k, num in enumerate(["54", "55", "56", "57"]):
        f.append(pad_th(num, round(-26.67 + k * 2.54, 2), -5.08, 1.1, 1.7, tnet.get(num, "")))
    for k, num in enumerate(["58", "59", "60"]):
        f.append(pad_th(num, round(-22.86 + k * 2.54, 2), 4.62, 1.1, 1.7, tnet.get(num, "")))
    f.append(fp_rect_courtyard(-32, -10, 32, 10))
    f += footprint_close()
    F += f

    # passives
    place = {  # ref -> (x, y)
        "FB1": (52, 14), "C1": (60, 14), "C2": (52, 22),
        "R1": (58, 34), "R2": (58, 40), "R3": (82, 44),
        "R4": (88, 52), "C3": (94, 52), "C4": (88, 34),
        "R5": (94, 40), "C5": (88, 60), "R6": (94, 66),
    }
    nets = {"FB1": ("+5V_USB", "+5V_A"), "C1": ("+5V_A", "GND"),
            "C2": ("+5V_A", "GND"), "R1": ("MISO_COB", "MISO_T"),
            "R2": ("MISO_T", "GND"), "R3": ("IREF", "GND"),
            "R4": ("+5V_A", "VREF"), "C3": ("VREF", "GND"),
            "C4": ("AUDIO_L", "AUDIO_L_AC"), "R5": ("AUDIO_L_AC", "GND"),
            "C5": ("AUDIO_R", "AUDIO_R_AC"), "R6": ("AUDIO_R_AC", "GND")}
    vals = {"FB1": "ferrite", "C1": "100nF", "C2": "100uF/10V",
            "R1": "1k", "R2": "2k", "R3": "390k", "R4": "560R",
            "C3": "10uF", "C4": "10uF", "R5": "100k", "C5": "10uF", "R6": "100k"}
    for ref, (x, y) in place.items():
        n1, n2 = nets[ref]
        if ref in ("C3", "C4", "C5"):
            F += chip_1206(ref, vals[ref], x, y, n1, n2)
        elif ref == "C2":
            g = footprint_open(ref, vals[ref], "mylib:ELEC_R5", x, y)
            g[-1] = '\t\t(attr through_hole)'
            g.append(pad_th("1", -1.27, 0, 0.8, 1.6, n1))
            g.append(pad_th("2", 1.27, 0, 0.8, 1.6, n2))
            g.append(fp_rect_courtyard(-3.5, -3.5, 3.5, 3.5))
            g += footprint_close()
            F += g
        else:
            F += chip_0805(ref, vals[ref], x, y, n1, n2)
    # U2 LM4040 SOT-23: K=VREF? LM4040: pin1 NC/ADJ, pin2 GND? use K->VREF A->GND
    g = footprint_open("U2", "LM4040-2.5", "mylib:SOT-23", 82, 52)
    g.append(pad_smd("1", -0.95, 0.95, 0.6, 0.9, ""))
    g.append(pad_smd("2", -0.95, -0.95, 0.6, 0.9, "GND"))
    g.append(pad_smd("3", 0.95, 0, 0.6, 0.9, "VREF"))
    g.append(fp_rect_courtyard(-2, -2, 2, 2))
    g += footprint_close()
    F += g
    # J2/J3 6.35mm jacks at right edge (verify against part!)
    for ref, ac, y in (("J2", "AUDIO_L_AC", 34), ("J3", "AUDIO_R_AC", 60)):
        g = footprint_open(ref, "6.35mm-mono", "mylib:Jack_6.35mm", 102, y)
        g[-1] = '\t\t(attr through_hole)'
        g.append(pad_th("T", -2.54, 0, 1.6, 3.0, ac))
        g.append(pad_th("S", 2.54, 0, 1.6, 3.0, "GND"))
        g.append(pad_th("M1", -2.54, 5.08, 2.5, 4.0, ""))
        g.append(pad_th("M2", 2.54, 5.08, 2.5, 4.0, ""))
        g.append(fp_rect_courtyard(-6, -4, 6, 8))
        g += footprint_close()
        F += g
    # mounting holes
    for i, (x, y) in enumerate([(8, 10), (104, 10), (8, 70), (104, 70)]):
        g = footprint_open(f"H{i+1}", "M3", "mylib:MountingHole_3.2mm", x, y)
        g[-1] = '\t\t(attr through_hole)'
        g.append(f'\t\t(pad "1" thru_hole circle (at 0 0) (size 6 6) '
                 f'(drill 3.2) (layers "*.Cu" "*.Mask") (net 1 "GND") (uuid "{U()}"))')
        g += footprint_close()
        F += g

    P += F
    # board outline 110x80 at (2,2)
    for x1, y1, x2, y2 in [(2, 2, 112, 2), (112, 2, 112, 82),
                           (112, 82, 2, 82), (2, 82, 2, 2)]:
        P.append(f'\t(gr_line (start {x1} {y1}) (end {x2} {y2}) '
                 f'(stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{U()}"))')
    P.append(f'\t(gr_text "WS180-6 motherboard v1  UNROUTED - route in KiCad, verify jack + COB map" '
             f'(at 6 5) (layer "F.SilkS") (uuid "{U()}") {font(1.0)})')
    # GND pour, bottom layer
    P.append(f'\t(zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "{U()}") '
             '(hatch edge 0.5) (connect_pads (clearance 0.4)) (min_thickness 0.25) '
             '(fill (thermal_gap 0.4) (thermal_bridge_width 0.4)) '
             '(polygon (pts (xy 3 3) (xy 111 3) (xy 111 81) (xy 3 81))))')
    P.append(')')
    return "\n".join(P)

PRO_TEXT = """{
  "meta": {"version": 1, "filename": "ws1806_motherboard.kicad_pro"},
  "net_settings": {"classes": [{"name": "Default", "clearance": 0.2,
    "track_width": 0.25, "via_dia": 0.8, "via_drill": 0.4,
    "uvia_dia": 0.3, "uvia_drill": 0.1, "nets": []}]},
  "text_variables": {}
}
"""

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{PROJ}.kicad_pro").write_text(PRO_TEXT)
    (OUT / f"{PROJ}.kicad_sch").write_text(build_sch() + "\n")
    (OUT / f"{PROJ}.kicad_pcb").write_text(build_pcb() + "\n")
    print("wrote", OUT)

if __name__ == "__main__":
    main()
