# Run with klayout -b -r export_geometry.py
from pathlib import Path
import pya,json
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]/"build/layout"
(ROOT/"images").mkdir(parents=True,exist_ok=True)
panels=[]
for relative,title in [('selectors/dac_selector_128.gds','128× DAC selector'),('generated/dac_bit_slice.gds','R–2R bit slice'),('banks/bank_n_128.gds','128× NMOS bank')]:
 layout=pya.Layout();layout.read(str(ROOT/relative));top=layout.top_cell();top.flatten(True)
 layers=[];bbox=pya.Box()
 for index in layout.layer_indexes():
  info=layout.get_info(index)
  if info.layer==0 or info.datatype!=0:continue
  polygons=[]
  for shape in top.shapes(index).each():
   if shape.is_box():poly=pya.Polygon(shape.box)
   elif shape.is_polygon():poly=shape.polygon
   elif shape.is_path():poly=shape.path.polygon()
   else:continue
   bbox+=poly.bbox();polygons.append([[p.x*layout.dbu,p.y*layout.dbu] for p in poly.each_point_hull()])
  if polygons:layers.append({'layer':info.layer,'polygons':polygons})
 panels.append({'source':relative,'title':title,'bounds_um':[bbox.left*layout.dbu,bbox.bottom*layout.dbu,bbox.right*layout.dbu,bbox.top*layout.dbu],'layers':layers})
(ROOT/'images/geometry.json').write_text(json.dumps(panels))
print([(p['title'],[l['layer'] for l in p['layers']]) for p in panels])
