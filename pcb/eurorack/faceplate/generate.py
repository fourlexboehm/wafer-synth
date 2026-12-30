#!/usr/bin/env python3
"""Build the separate, electrically inert 26HP PCB faceplate.
Run with KiCad Python. Never edits the synth PCB or its fabrication directory.
"""
import hashlib,json,math,subprocess,zipfile
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
CLI='/Applications/KiCad.app/Contents/MacOS/kicad-cli'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
source=ROOT/'discrete.kicad_pcb';initial_sha=sha(source)
main=p.LoadBoard(str(source));fps={f.GetReference():f for f in main.GetFootprints()}
placement=json.loads((ROOT/'single-board-placement.json').read_text())
offset=placement['panel_offset_mm'];centers=[]
for i in range(16):
 f=fps['RV'+str(i+1)];assert f.GetOrientationDegrees()==0
 centers.append([round(p.ToMM(f.GetPosition().x)+7+offset[0],3),round(p.ToMM(f.GetPosition().y)-2.5+offset[1],3)])
assert centers==placement['pot_centers_panel_mm']
labels=['WAVE','CUTOFF','RESONANCE','FILTER ENV','AMP ATTACK',
        'AMP DECAY','AMP SUSTAIN','AMP RELEASE','FILTER ATTACK','FILTER DECAY',
        'FILTER SUSTAIN','FILTER RELEASE','LFO RATE','LFO DEPTH','VELOCITY','VOLUME']
# Pin scanner channel n is POT_WIPER_n and RV(n+1); labels audited against firmware.
firmware=(ROOT/'../../mcu/ssi_rp2354/main.cpp').resolve()
body=firmware.read_text().split('void pot(unsigned i, uint16_t raw) {',1)[1].split('} // namespace',1)[0]
expected=['wave','cutoff','resonance','filter_amount','attack','decay','sustain','release',
          'filter_attack','filter_decay','filter_sustain','filter_release','lfo_hz','lfo_depth','velocity_amount','volume']
for i,name in enumerate(expected):assert 'p.'+name+' =' in body.split('case '+str(i)+':',1)[1].split('break;',1)[0]
W,H=131.78,128.5
board=p.BOARD();board.GetDesignSettings().SetBoardThickness(p.FromMM(2))
board.SetCopperLayerCount(2)
lib=HERE/'Faceplate.pretty';lib.mkdir(exist_ok=True)
(HERE/'fp-lib-table').write_text('(fp_lib_table\n (version 7)\n (lib (name "Faceplate")(type "KiCad")(uri "${KIPRJMOD}/Faceplate.pretty")(options "")(descr "Mechanical holes"))\n)\n')
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">',
     '<rect width="100%" height="100%" fill="#171b20"/>']
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def line(a,b,layer=p.F_SilkS,width=.18):
 s=p.PCB_SHAPE();s.SetShape(p.SHAPE_T_SEGMENT);s.SetStart(mm(*a));s.SetEnd(mm(*b));s.SetLayer(layer);s.SetWidth(p.FromMM(width));board.Add(s)
 if layer==p.F_SilkS:svg.append(f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" stroke="#f1eee3" stroke-width="{width}"/>')
def text(s,x,y,size=1.5,layer=p.F_SilkS):
 t=p.PCB_TEXT(board);t.SetText(s);t.SetPosition(mm(x,y));t.SetTextSize(mm(size,size));t.SetTextThickness(p.FromMM(.18 if size<2 else .28));t.SetLayer(layer);t.SetMirrored(layer==p.B_SilkS);board.Add(t)
 if layer==p.F_SilkS:svg.append(f'<text x="{x}" y="{y}" fill="#f1eee3" text-anchor="middle" dominant-baseline="central" font-family="DejaVu Sans,sans-serif" font-size="{size*1.18}" font-weight="500">{s}</text>')
for a,b in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:line(a,b,p.Edge_Cuts,.05)
holes=[]
def hole(ref,x,y,dx,dy=None,kind='NPTH'):
 dy=dx if dy is None else dy
 f=p.FOOTPRINT(board);f.SetReference(ref);f.SetValue(kind);f.SetPosition(mm(x,y));f.SetAttributes(p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES)
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 a=p.PAD(f);a.SetAttribute(p.PAD_ATTRIB_NPTH);a.SetShape(p.PAD_SHAPE_CIRCLE if dx==dy else p.PAD_SHAPE_OVAL);a.SetSize(mm(dx,dy));a.SetDrillSize(mm(dx,dy));a.SetDrillShape(p.PAD_DRILL_SHAPE_CIRCLE if dx==dy else p.PAD_DRILL_SHAPE_OBLONG);a.SetLayerSet(p.LSET.AllCuMask());f.Add(a)
 name=f'{ref}_{kind}';f.SetFPID(p.LIB_ID('Faceplate',name));board.Add(f)
 clone=f.Duplicate();clone.SetPosition(mm(0,0));p.PCB_IO_MGR.PluginFind(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(lib),clone)
 holes.append({'ref':ref,'center_mm':[x,y],'size_mm':[dx,dy],'kind':kind})
 if dx==dy:svg.append(f'<circle cx="{x}" cy="{y}" r="{dx/2}" fill="#ffffff"/>')
 else:svg.append(f'<rect x="{x-dx/2}" y="{y-dy/2}" width="{dx}" height="{dy}" rx="{min(dx,dy)/2}" fill="#ffffff"/>')
for i,(x,y) in enumerate([(7.5,3),(124.34,3),(7.5,125.5),(124.34,125.5)],1):hole('RAIL'+str(i),x,y,5.5,3.2,'rack_slot')
for i,(x,y) in enumerate(centers):
 hole('POT'+str(i+1),x,y,6.5,kind='shaft_clearance')
 # Scale around a 20mm knob. No marks under the knob or text through holes.
 for j in range(15):
  t=math.radians(130+j*20);r=10.8;rr=12 if j in (0,7,14) else 11.5
  line((x+r*math.sin(t),y+r*math.cos(t)),(x+rr*math.sin(t),y+rr*math.cos(t)))
 text(labels[i],x,y+13,1.42)
 # Preview only: grey ghost knobs, deliberately absent from copper/silk export.
 svg.append(f'<circle cx="{x}" cy="{y}" r="9.8" fill="#363d45" stroke="#77818d" stroke-width=".3"/>')
 svg.append(f'<path d="M{x} {y-8}v4" stroke="#f1eee3" stroke-width=".8" stroke-linecap="round"/>')
text('SIX VOICE',65.89,7.6,3.4)
text('ANALOG POLYSYNTH  /  SSI',65.89,12,1.25)
# Matching M2.5 nylon standoffs through board-only holes in the main PCB.
mounting=json.loads((ROOT/'mounting-holes.json').read_text())
mounts=[]
for mount in mounting['mounts']:
 x,y=mount['panel_mm']
 hole(mount['ref'],x,y,2.7,kind='M2p5_standoff');mounts.append([x,y])
# Panel jacks remain wired. Three 6.2mm holes accept the specified M6 bushings;
# verify purchased part drawing and maximum body depth in the assembly notes.
for ref,x,label in [('OUTL',41.,'OUT L'),('OUTR',57.,'OUT R'),('MIDI',73.,'MIDI IN')]:
 hole(ref,x,111,6.2,kind='jack_M6');text(label,x,122.5,1.5)
hole('PANIC',122.,111.,6.4,kind='button_6p35');text('PANIC',122,122.5,1.5)
# ADA5993 source Eagle CAD: connector center (15.24,7.62), mounting centers
# (2.54,2.54),(27.94,2.54),(2.54,12.7),(27.94,12.7). USB shell 12x4.84.
ux,uy=96.5,111.;uw,uh,r=13.,6.,1.
left,right,top,bottom=ux-uw/2,ux+uw/2,uy-uh/2,uy+uh/2
for a,b in [((left+r,top),(right-r,top)),((right,top+r),(right,bottom-r)),((right-r,bottom),(left+r,bottom)),((left,bottom-r),(left,top+r))]:line(a,b,p.Edge_Cuts,.05)
for cx,cy,start in [(right-r,top+r,-90),(right-r,bottom-r,0),(left+r,bottom-r,90),(left+r,top+r,180)]:
 pts=[mm(cx+r*math.cos(math.radians(start+a)),cy+r*math.sin(math.radians(start+a))) for a in (0,45,90)]
 arc=p.PCB_SHAPE();arc.SetShape(p.SHAPE_T_ARC);arc.SetArcGeometry(*pts);arc.SetLayer(p.Edge_Cuts);arc.SetWidth(p.FromMM(.05));board.Add(arc)
svg.append(f'<rect x="{left}" y="{top}" width="{uw}" height="{uh}" rx="1" fill="white"/>')
for i,(dx,dy) in enumerate([(-12.7,-5.08),(12.7,-5.08),(-12.7,5.08),(12.7,5.08)],1):hole('USB'+str(i),ux+dx,uy+dy,2.3,kind='USB_M2')
text('USB DATA',ux,122.5,1.5)
text('26 HP  /  R1',65.89,126,1.)
# Rear notes never appear in front legend.
text('SIX VOICE FACEPLATE R1 - 2mm FR4',65.89,7.6,1.5,p.B_SilkS)
text('NO CIRCUIT - DO NOT CONNECT MIDI SLEEVE',65.89,12,1.1,p.B_SilkS)
path=HERE/'six-voice-faceplate.kicad_pcb';p.SaveBoard(str(path),board)
svg.append('</svg>');(HERE/'preview.svg').write_text('\n'.join(svg)+'\n')
record={'panel_mm':[W,H],'hp':26,'thickness_mm':2,'pot_centers_panel_mm':centers,'labels':labels,'holes':holes,
        'usb_cutout_mm':{'center':[ux,uy],'size':[uw,uh],'radius':r},'usb_breakout':'Adafruit 5993 vertical',
        'standoff_screws_panel_mm':mounts,'main_pcb_offset_mm':offset,'main_pcb_front_to_panel_rear_mm':12,
        'main_pcb_sha256':initial_sha,'firmware_sha256':sha(firmware),
        'status':'Fabrication files generated; physical fit and standoff height not bench-qualified.'}
(HERE/'mechanical.json').write_text(json.dumps(record,indent=2)+'\n')
assert sha(source)==initial_sha,'Main PCB changed unexpectedly'
print('Built 26HP faceplate: 16 shaft holes, 4 rack slots, 4 standoff holes, 3 jacks, 1 button, USB cutout and 4 USB mounting holes.')
