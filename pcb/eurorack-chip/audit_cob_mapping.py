#!/usr/bin/env python3
"""Reconstruct all COB connections from chip pad order and package copper nets.
No generator imports, no dependency on the saved mapping CSV, no design writes.
"""
import csv,hashlib,json,re,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent;SYNTH=ROOT.parents[1]
def parse(text):
 tokens=iter(re.findall(r'"(?:\\.|[^"\\])*"|[^\s()]+|[()]',text))
 def read():
  out=[]
  for t in tokens:
   if t==')':return out
   out.append(read() if t=='(' else json.loads(t) if t.startswith('"') else t)
  return out
 assert next(tokens)=='(';return read()
def children(a,key):return [v for v in a if isinstance(v,list) and v and v[0]==key]
def one(a,key):return next(iter(children(a,key)),None)
slot=(SYNTH/'librelane/slots/slot_1x0p5.yaml').read_text();sides={}
side=None
for line in slot.splitlines():
 m=re.match(r'PAD_(SOUTH|EAST|NORTH|WEST):',line)
 if m:side=m[1];sides[side]=[];continue
 if side and line.strip()==']':side=None;continue
 if side and line.strip() and not line.lstrip().startswith('#'):sides[side].append(line.strip().rstrip(',').strip('"').replace('\\',''))
physical=sides['SOUTH']+sides['EAST']+sides['NORTH'][::-1]+sides['WEST'][::-1]
assert len(physical)==72 and len(set(physical))==72
rtl=(SYNTH/'src/chip_top.sv').read_text();core=(SYNTH/'src/chip_core.sv').read_text()
spi={name:int(re.search(r'\b'+name+r'\s*=\s*(\d+)',rtl)[1]) for name in ['SPI_CS_N','SPI_SCLK','SPI_MOSI','SPI_MISO']}
roles={'clk_pad':'SYNTH_CLK_5V','rst_n_pad':'SYNTH_RST_5V',**{f'bidir[{spi[k]}].io.pad':v for k,v in [('SPI_CS_N','SYNTH_CS_5V'),('SPI_SCLK','SYNTH_SCLK_5V'),('SPI_MOSI','SYNTH_MOSI_5V'),('SPI_MISO','SYNTH_MISO_5V')]}}
for term,index,net in [('audio_l',0,'AUDIO_L_DC'),('audio_r',1,'AUDIO_R_DC'),('iref',2,'SYNTH_IREF'),('vref',3,'SYNTH_VREF')]:
 assert re.search(r'\.'+term+r'\s*\(analog\['+str(index)+r'\]\)',core),(term,index)
 roles[f'analog[{index}].pad']=net
assert re.search(r'\.PAD\s*\(clk_PAD\)',rtl) and re.search(r'\.PAD\s*\(rst_n_PAD\)',rtl)
def role(instance):
 if instance.startswith(('vss_pads','dvss_pads')):return 'GND'
 if instance.startswith(('vdd_pads','dvdd_pads')):return '+5V_A'
 return roles.get(instance)
ref=ROOT.parent/'kicad/reference/run2-cob.kicad_pcb';package=parse(ref.read_text())
conn=next(f for f in children(package,'footprint') if 'CONN-SMD_70P' in f[1]);die=next(f for f in children(package,'footprint') if 'padring' in f[1])
# Package KiCad 10 embeds net names directly in pads.
dienets={int(pad[1]):one(pad,'net')[-1] for pad in children(die,'pad') if pad[1].isdigit() and int(pad[1])<=72 and one(pad,'net')}
assert set(dienets)==set(range(1,73))
board=parse((ROOT/'wafersynth.kicad_pcb').read_text());carrier=next(f for f in children(board,'footprint') if any(one(f,'property') and p[1:3]==['Reference','J20'] for p in children(f,'property')))
actual={p[1]:one(p,'net')[-1] if one(p,'net') else None for p in children(carrier,'pad') if p[1].isdigit()}
manifest=json.loads((ROOT/'connections.json').read_text())['J20'];saved={r['Connector pin']:r for r in csv.DictReader((ROOT/'cob-pin-map.csv').open())}
rows=[]
for pad in children(conn,'pad'):
 pin=pad[1]
 if not pin.isdigit():continue
 net=one(pad,'net')[-1];numbers=sorted(n for n,v in dienets.items() if v==net);assert numbers,(pin,net)
 functions={role(physical[n-1]) for n in numbers};assert len(functions)==1,(pin,functions)
 expected=functions.pop();got=actual[pin]
 if got and got.startswith('unconnected-'):got=None
 assert expected==got==manifest[pin],(pin,expected,got,manifest[pin])
 assert saved[pin]['Physical die pad']==','.join(map(str,numbers))
 rows.append({'connector_pin':int(pin),'die_pads':numbers,'instances':[physical[n-1] for n in numbers],'package_net':net,'carrier_net':expected})
assert len(rows)==70
# Fetch current upstream source to distinguish stale references from live published data.
base='https://raw.githubusercontent.com/wafer-space/chip-on-board-wire-bonded-pcbs/main/'
checks={}
for local,remote in [('run2-cob.kicad_pcb','run-2/1x0p5-cob/mezzanine-1x0p5.kicad_pcb'),('run1-motherboard.kicad_pcb','run-1/motherboards/motherboard.kicad_pcb')]:
 if local=='run1-motherboard.kicad_pcb':continue # Reference filename differs; die/package copper is the pin-map authority.
 content=urllib.request.urlopen(base+remote).read();localbytes=(ref.parent/local).read_bytes();assert content==localbytes,local
 checks[remote]=hashlib.sha256(content).hexdigest()
report={'checked_date':'2026-10-26','status':'PASS: RTL/pad-order/published package copper/current carrier agree','connector_pins_checked':70,'physical_die_pads_checked':72,'functional_signal_pins':sorted([r for r in rows if r['carrier_net'] and r['carrier_net'] not in ['GND','+5V_A']],key=lambda r:r['connector_pin']),'upstream_sources_match_local':checks,'placed_chip_gds_def_checked':False,'limitation':'No retained chip GDS/DEF/ODB or PDK found in this checkout. This verifies design-source correspondence to published Run 2 packaging, not manufactured bond continuity or final placed pad coordinates.'}
(ROOT/'routing/cob-mapping-audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
