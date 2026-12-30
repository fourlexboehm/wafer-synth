#!/usr/bin/env python3
"""Draw the minimal Teensy 3.6 + wafer-synth hookup (pcb/README.md) as SVG."""
import sys
from pathlib import Path

W, H = 2200, 1260
out = []


def add(s):
    out.append(s)


def text(x, y, s, size=15, anchor='start', weight='normal', color='#222', italic=False):
    style = ' font-style="italic"' if italic else ''
    for i, line in enumerate(s.split('\n')):
        add(f'<text x="{x}" y="{y + i * size * 1.25:.1f}" font-size="{size}" text-anchor="{anchor}" '
            f'font-weight="{weight}" fill="{color}"{style}>{line}</text>')


def wire(*pts, w=2):
    add('<polyline fill="none" stroke="#222" stroke-width="%s" stroke-linejoin="round" points="%s"/>'
        % (w, ' '.join(f'{x},{y}' for x, y in pts)))


def dot(x, y):
    add(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#222"/>')


def term(x, y):
    add(f'<circle cx="{x}" cy="{y}" r="6" fill="#fff" stroke="#222" stroke-width="2"/>')


def box(x, y, w, h, fill, stroke, sw=2):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def gnd(x, y, lead=18):
    wire((x, y), (x, y + lead))
    for i, hw in enumerate((14, 9, 4)):
        wire((x - hw, y + lead + i * 5), (x + hw, y + lead + i * 5))


def rail(x, y, label, lead=22):
    wire((x, y), (x, y - lead))
    wire((x - 11, y - lead), (x + 11, y - lead))
    text(x, y - lead - 7, label, 13, 'middle', 'bold', '#b03030')


def res_h(x1, x2, y, label):
    m, n = (x1 + x2) / 2, 60
    a = m - n / 2
    wire((x1, y), (a, y), *[(a + n * (i + .5) / 6, y + (-9 if i % 2 == 0 else 9)) for i in range(6)], (a + n, y), (x2, y))
    text(m, y - 16, label, 13, 'middle')


def res_v(x, y1, y2, label):
    m, n = (y1 + y2) / 2, 56
    a = m - n / 2
    wire((x, y1), (x, a), *[(x + (-9 if i % 2 == 0 else 9), a + n * (i + .5) / 6) for i in range(6)], (x, a + n), (x, y2))
    text(x + 16, m - 6, label, 13)


def cap_v(x, y1, y2, label, left=False):
    m = (y1 + y2) / 2
    wire((x, y1), (x, m - 5))
    wire((x, m + 5), (x, y2))
    wire((x - 14, m - 5), (x + 14, m - 5), w=2.5)
    wire((x - 14, m + 5), (x + 14, m + 5), w=2.5)
    text(x - 14 if left else x + 14, m - 4, label, 13, 'end' if left else 'start')


def cap_h(x1, x2, y, label):
    m = (x1 + x2) / 2
    wire((x1, y), (m - 5, y))
    wire((m + 5, y), (x2, y))
    wire((m - 5, y - 14), (m - 5, y + 14), w=2.5)
    wire((m + 5, y - 14), (m + 5, y + 14), w=2.5)
    text(m, y - 22, label, 13, 'middle')


def ferrite_h(x1, x2, y, label):
    m = (x1 + x2) / 2
    wire((x1, y), (m - 20, y))
    wire((m + 20, y), (x2, y))
    add(f'<rect x="{m - 20}" y="{y - 9}" width="40" height="18" rx="3" fill="#555"/>')
    text(m, y - 16, label, 13, 'middle')


def shunt_ref(x, y1, y2, label):
    """Shunt reference drawn as a zener: cathode at y1 (top), anode at y2."""
    m = (y1 + y2) / 2
    wire((x, y1), (x, m - 10))
    wire((x, m + 10), (x, y2))
    add(f'<polygon points="{x - 11},{m + 10} {x + 11},{m + 10} {x},{m - 10}" fill="#222"/>')
    wire((x - 15, m - 15), (x - 11, m - 10), (x + 11, m - 10), (x + 15, m - 5), w=2.5)
    text(x + 20, m - 4, label, 13)


def pin(x, y, name, side):
    if side == 'l':
        text(x + 8, y + 5, name, 13)
    elif side == 'r':
        text(x - 8, y + 5, name, 13, 'end')
    elif side == 't':
        text(x, y + 18, name, 13, 'middle')
    else:
        text(x, y - 8, name, 13, 'middle')


add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
    'font-family="Helvetica, Arial, sans-serif">')
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(40, 52, 'wafer-synth — minimal board: Teensy 3.6 + chip', 26, weight='bold')
text(40, 82, 'Preliminary. Pads are named, not package pins (bond map still open). See pcb/README.md.',
     15, color='#555', italic=True)

# Signal rows shared by the Teensy and chip pins.
CLK, RST, CS, SCK, MOSI, MISO = 470, 530, 620, 680, 740, 860
AL, AR, IREF, VREF = 450, 610, 760, 880

# U1 wafer-synth
cx0, cx1, cy0, cy1 = 1000, 1360, 330, 1000
box(cx0, cy0, cx1 - cx0, cy1 - cy0, '#eaf1ff', '#2b4c8c', 3)
text(1180, 800, 'U1  wafer-synth', 24, 'middle', 'bold', '#2b4c8c')
text(1180, 828, '6 analog voices · SPI control\nGF180MCU · 5 V', 15, 'middle', color='#2b4c8c')
for y, name in ((CLK, 'CLK'), (RST, 'RST_N'), (CS, 'bidir[23]  CS_N'), (SCK, 'bidir[21]  SCLK'),
                (MOSI, 'bidir[19]  MOSI'), (MISO, 'bidir[24]  MISO')):
    pin(cx0, y, name, 'l')
for y, name in ((AL, 'AUDIO_L  analog[0]'), (AR, 'AUDIO_R  analog[1]'), (IREF, 'IREF  analog[2]'),
                (VREF, 'VREF  analog[3]')):
    pin(cx1, y, name, 'r')
pin(1180, cy0, 'VDD / DVDD', 't')
pin(1180, cy1, 'VSS / DVSS', 'b')
gnd(1180, cy1)

# U2 Teensy 3.6
tx0, tx1, ty0, ty1 = 300, 560, 330, 940
box(tx0, ty0, tx1 - tx0, ty1 - ty0, '#eefaf0', '#2b7a4c', 3)
text(430, 790, 'U2  Teensy 3.6', 21, 'middle', 'bold', '#2b7a4c')
text(430, 816, 'USB MIDI → SPI control\n3.3 V I/O, not 5 V tolerant', 13, 'middle', color='#2b7a4c')
for y, name in ((CLK, 'pin 3  10 MHz PWM'), (RST, 'pin 9'), (CS, 'pin 10  CS0'), (SCK, 'pin 13  SCK0'),
                (MOSI, 'pin 11  MOSI0'), (MISO, 'pin 12  MISO0')):
    pin(tx1, y, name, 'r')
for y in (CLK, RST, CS, SCK, MOSI):
    wire((tx1, y), (cx0, y))
pin(tx0, 450, 'USB device', 'l')
pin(tx0, 520, 'USB host', 'l')
wire((tx0, 450), (210, 450))
term(204, 450)
text(192, 446, 'computer / DAW\n(USB MIDI + power)', 13, 'end')
wire((tx0, 520), (210, 520))
term(204, 520)
text(192, 516, 'USB MIDI keyboard\n(optional)', 13, 'end')
pin(430, ty1, 'GND', 'b')
gnd(430, ty1)

# Power: Teensy VIN (USB 5 V) -> ferrite -> chip supply pads
py = 190
pin(430, ty0, 'VIN  (USB 5 V)', 't')
wire((430, ty0), (430, py), (620, py))
ferrite_h(620, 720, py, 'ferrite bead')
wire((720, py), (1180, py), (1180, cy0))
dot(780, py)
cap_v(780, py, py + 70, '100 µF')
gnd(780, py + 70)
dot(900, py)
cap_v(900, py, py + 70, '100 nF at every\nVDD/DVDD pad')
gnd(900, py + 70)
text(1188, py - 12, '+5V_A', 15, weight='bold', color='#b03030')

# MISO divider: 5 V chip output -> about 3.3 V at the Teensy
res_h(cx0, 820, MISO, '1 kΩ')
wire((820, MISO), (tx1, MISO))
dot(740, MISO)
res_v(740, MISO, MISO + 90, '2 kΩ')
gnd(740, MISO + 90)
text(640, MISO - 14, '≈ 3.3 V', 13, 'middle', color='#555')

# Analog references
wire((cx1, IREF), (1470, IREF))
res_v(1470, IREF, 840, 'R1  390 kΩ 1 %\nsets the 10 µA bias')
gnd(1470, 840)
wire((cx1, VREF), (1760, VREF))
dot(1640, VREF)
cap_v(1640, VREF, 960, '10 µF', left=True)
gnd(1640, 960)
dot(1760, VREF)
shunt_ref(1760, VREF, 960, 'U3  LM4040-2.5\nshunt reference')
gnd(1760, 960)
res_v(1760, 780, VREF, '560 Ω')
rail(1760, 780, '+5V_A')

# Audio: DC-blocking cap and bleed resistor to a line input
jx = 1980
for name, y in (('L', AL), ('R', AR)):
    cap_h(cx1, 1560, y, '10 µF')
    wire((1560, y), (jx, y))
    dot(1660, y)
    res_v(1660, y, y + 80, '100 kΩ')
    gnd(1660, y + 80)
    term(jx + 6, y)
    text(jx + 20, y - 2, f'AUDIO {name}\n→ line in', 14, weight='bold')
text(1560, 360, 'On-chip line amplifiers at ~2.5 V DC,\n~0.5 Vpp per voice, up to ~2.2 Vpp:\nconnect to a line input, no preamp.',
     13, 'middle', color='#555')

# Notes
box(40, 1060, W - 80, 160, '#fafafa', '#bbb', 1)
notes = [
    'SPI inputs switch at ~1.45 V with 5 V DVDD (pad netlist, ngspice), so 3.3 V Teensy outputs drive CLK, RST_N, CS_N, SCLK and MOSI directly.',
    'MISO swings to 5 V and the Teensy 3.6 is not 5 V tolerant, hence the 1 kΩ / 2 kΩ divider.',
    'Firmware starts the 10 MHz clock on pin 3, holds RST_N low on pin 9, then releases it. One ground plane; keep clock/SPI away from IREF, VREF and audio.',
    'VREF loads (24 R-2R DACs, ~1–2 mA, code-dependent) need the shunt reference; a resistor divider would sag and let voices modulate each other.',
]
for i, n in enumerate(notes):
    text(64, 1096 + i * 32, '•  ' + n, 15)
add('</svg>')

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('wafer_synth_board.svg')
target.write_text('\n'.join(out) + '\n')
