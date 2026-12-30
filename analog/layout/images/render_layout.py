# /// script
# dependencies = ["pillow"]
# ///
"""Draw actual GDS polygons exported by KLayout, with explicitly labelled scope."""
from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).resolve().parent;panels=json.loads((HERE.parents[2]/'build/layout/images/geometry.json').read_text())
S=2;W,H=1800,1060;im=Image.new('RGB',(W*S,H*S),'#101720');draw=ImageDraw.Draw(im)
font='/System/Library/Fonts/Supplemental/Arial.ttf'
def text(x,y,value,size=24,color='#e9eef3'):
 draw.text((x*S,y*S),value,font=ImageFont.truetype(font,size*S),fill=color)
text(50,35,'WS180-6 • analog layout progress',36)
text(50,87,'Actual GF180 GDS geometry · DAC building blocks · not a complete voice or chip',23,'#adb9c7')
colors={21:('#32533e',180),204:('#304b64',150),55:('#42576d',80),22:('#55b876',200),31:('#6375a0',100),32:('#628b65',100),30:('#e17c74',220),49:('#bc9fe1',150),34:('#609dec',210),36:('#e1b960',205),42:('#bb80e1',190),46:('#56c9cc',190),81:('#e7d794',185),33:('#e1e7ed',220),35:('#e1e7ed',220),38:('#e1e7ed',220),40:('#e1e7ed',220),41:('#e1e7ed',220)}
order=[21,204,55,31,32,22,49,30,34,33,36,35,42,38,46,40,81,41]
for i,p in enumerate(panels):
 x=45+i*585;y=150;pw=555;ph=755
 draw.rounded_rectangle((x*S,y*S,(x+pw)*S,(y+ph)*S),radius=14*S,fill='#18222f',outline='#334151',width=2*S)
 text(x+20,y+20,p['title'],25)
 a,b,c,d=p['bounds_um'];scale=min((pw-65)/(c-a),(ph-150)/(d-b));cx=x+pw/2;cy=y+ph/2+15
 def point(v):return ((cx+(v[0]-(a+c)/2)*scale)*S,(cy-(v[1]-(b+d)/2)*scale)*S)
 for layer in sorted(p['layers'],key=lambda l:order.index(l['layer']) if l['layer'] in order else -1):
  if layer['layer'] not in colors:continue
  overlay=Image.new('RGBA',im.size,(0,0,0,0));pen=ImageDraw.Draw(overlay);hexcolor,alpha=colors[layer['layer']];rgb=tuple(int(hexcolor[j:j+2],16) for j in (1,3,5))
  for polygon in layer['polygons']:pen.polygon([point(v) for v in polygon],fill=rgb+(alpha,))
  im=Image.alpha_composite(im.convert('RGBA'),overlay).convert('RGB');draw=ImageDraw.Draw(im)
 text(x+20,y+ph-55,f'{c-a:.2f} × {d-b:.2f} µm · independently scaled',19,'#b7c4d2')
text(50,940,'Local DRC + LVS passed · capacitance extraction available · full chip signoff pending',23)
text(50,981,'Diffusion: green   Poly: red   Metal 1: blue   Metal 2: gold   Metal 3: purple   Metal 4: cyan   Metal 5: pale gold',19,'#adb9c7')
(HERE.parents[2]/'reports/images').mkdir(parents=True,exist_ok=True)
im.resize((W,H),Image.Resampling.LANCZOS).save(HERE.parents[2]/'reports/images/layout_progress.png')
print(HERE.parents[2]/'reports/images/layout_progress.png')
