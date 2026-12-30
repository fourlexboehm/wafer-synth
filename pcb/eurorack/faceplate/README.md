# Six Voice PCB faceplate

A separate 26 HP / 3U, 131.78 × 128.5 mm, **2.0 mm FR4** front panel.
Black solder mask, white silkscreen, two copper layers with no copper features.
No electrical assembly or stencil. All holes are unplated; USB uses a routed
13 × 6 mm rounded opening. Order `fabrication/six-voice-faceplate-gerbers.zip`
separately from the four-layer synth PCB. Do not merge the two archives.

`preview.png` shows ghosted 20 mm knobs for appearance. `fabrication-preview.svg`
is the actual KiCad silkscreen/outline plot, without knobs. The native board is
`six-voice-faceplate.kicad_pcb`. All 16 shaft locations are read from the current
routed main PCB, with its existing 2.39 / 8.25 mm panel offset. Four board-only M2.5 mounting
holes are now added to the main PCB, and its planes and fabrication files
are regenerated. All existing signal tracks/vias and component positions
are preserved. Use the new main-board Gerbers with this faceplate.

## Controls and firmware

The mapping is currently compiled into `mcu/ssi_rp2354/main.cpp`, function
`pot()`. It can be changed by editing and reflashing firmware; there is no
runtime mapping editor or saved user mapping yet. These are global patch
controls shared across the six voices. The faceplate matches the current map:

| Position, left to right | Controls |
|---|---|
| Top row, RV1–RV5 | Wave, cutoff, resonance, filter envelope amount, amp attack |
| Middle row, RV6–RV10 | Amp decay, amp sustain, amp release, filter attack, filter decay |
| Third row, RV11–RV15 | Filter sustain, filter release, LFO rate, LFO depth, velocity amount |
| Bottom left, RV16 | Master volume |

Wave selects triangle / saw / pulse in three pot regions. Filter envelope amount
is bipolar. LFO depth modulates filter cutoff in the current firmware. Attack
ranges from 1 ms to 2 s, decay 1 ms to 4 s, release 1 ms to 5 s, and LFO rate
0.05–20 Hz. Cutoff is an uncalibrated normalized control, not a printed Hz scale.
The J15 button is labeled PANIC because the current firmware uses it for panic;
a future SHIFT menu is not implemented. No display, preset selector, front
BOOTSEL or front RESET is added; board buttons remain service controls.

Changing the firmware mapping may require different printed labels. The build
checks each label's mapping against the actual `pot()` cases before exporting.

## Hardware and mounting

- Keep the existing **Bourns PTV09A-4020F-B103**, bushingless 6 mm D shaft,
  and use 6 mm D-shaft knobs no larger than 20 mm diameter. Shaft holes are
  6.5 mm. These pots have no threaded bushings and cannot hold the PCB by nuts.
- Use **four M2.5 female-female nylon standoffs, 12 mm long**, maximum
  outside diameter 5 mm. Fit them between the panel rear and main PCB front.
  Main PCB holes MH1–MH4 and matching panel holes are 2.7 mm NPTH. Use
  M2.5 × 6 mm screws at each end (eight total), with insulating washers.
  Check screw insertion against the purchased spacer's thread depth; screws
  must clamp the board without bottoming out. Do not use metal spacers that
  can touch routed copper. No printed clips or carriers are required.
- Main-PCB hole centers are (41.5,2.5), (116.5,3.5), (65,96.5) and
  (124,96.5) mm. Matching panel centers are (43.89,10.75), (118.89,11.75),
  (67.39,104.75) and (126.39,104.75) mm. These deliberately avoid existing
  routing, component bodies, knob sweeps, USB hardware and jack nuts.
- The **main PCB front is 12 mm behind the panel rear**. This is the starting
  stack height, not a physical fit guarantee. Dry-fit shaft engagement,
  knobs, rear wiring and connector bodies together before final assembly.
  A different spacer length requires all those checks again.
- Audio: two **WQP518MA / PJ398SM mono Thonkiconn** jacks, nuts and washers,
  in the 6.2 mm holes at (41,111) and (57,111) mm. Wire tip/sleeve to J12/J13;
  leave switched contacts disconnected. They are panel-retained and hand wired,
  not attached to a new jack circuit board.
- MIDI: **PJ366ST green stereo Thonkiconn**, nut and washer, in the 6.2 mm hole
  at (73,111). Wire ring → J14.1, tip → J14.2, leave sleeve disconnected.
  Verify contacts with a plug/meter; stereo and mono contact allocations differ.
  Keep every MIDI conductor isolated from audio ground and the USB shield.
- These jack bodies are about 9–10 mm behind their shoulder. Shorten/bend
  unused PCB leads and solder wires sideways, then insulate them; **total rear
  envelope including insulation must stay below 11 mm** for the 12 mm standoffs.
  If this cannot be achieved, revise the stack height before assembly. The
  longer Tayda EJ214M-style jack does not fit this stack; do not substitute it.
- USB: use **Adafruit 5993 vertical breakout**, not the earlier horizontal
  4090 or a floating-CC USB pigtail. Four M2 screw clearances lie on the actual
  25.4 × 10.16 mm mounting pattern from Adafruit's Eagle CAD. Connector envelope
  from that CAD is 12 × 4.84 mm. Use insulating spacers and M2 hardware; start
  with an approximately 8 mm panel-rear-to-breakout-front spacing and adjust
  until the socket mouth/cable plug seats fully through the 2 mm faceplate.
  Its rear solder joints must clear the main PCB by at least 1 mm. Do not fit
  breadboard headers: solder the short four-wire harness directly, insulate it,
  and follow `../FRONT_WIRING.md`. CC resistors are already on the breakout.
- PANIC: normally-open momentary button for a **6.35 mm panel cutout**, hole
  at (122,111), to J15. Choose a body/wired rear envelope below 11 mm. Exact
  switch MPN remains a procurement choice; do not buy a larger 12/16 mm button.
- Rack attachment uses four 5.5 × 3.2 mm M3 slots on the HP rail grid. Use
  insulating/nylon washers under rack and standoff screws. No copper connects
  the jack bushings, MIDI sleeve, USB shield or rail screws on this panel.

**Physical release remains pending a dry fit** of the purchased knobs, jacks,
button, USB spacers and main-PCB standoffs. A 1:1 paper print of the SVG is useful
for checking hand access, but cannot establish rear clearance or connector
retention. This panel makes a complete front layout; it does not establish a
production-qualified mechanical assembly.

## Rebuild and checks

From this directory:

```
/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 generate.py
python3 export.py
/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 check.py
```

DRC: zero violations / opens. Checks cover 16 main-board shaft alignments,
32 NPTH holes, four paired mounting holes and standoff body-clearance regions, board isolation, archive CRC
and source/export hashes. Physical fit remains explicitly false
in `fabrication/export_manifest.json` until measured.

References: [Bourns PTV09 drawing](https://www.bourns.com/docs/product-datasheets/PTV09.pdf),
[Doepfer module mechanics](https://www.doepfer.de/a100_man/a100m_e.htm),
[Thonk jack drawings](https://www.thonk.co.uk/shop/thonkiconn/),
[Adafruit 5993](https://www.adafruit.com/product/5993),
[Adafruit source CAD](https://github.com/adafruit/Adafruit-USB-Type-C-Vertical-Breakout-PCB).
Only mounting dimensions are used from the reference CAD; no Adafruit board
artwork, library or circuit files are redistributed here.
