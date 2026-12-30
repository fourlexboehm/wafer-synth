# Run with: klayout -b -r normalize_gds.py
# Correct review-only BOUND(0/0) annotations from the local Magic export.
# All fabrication layers and hierarchy remain unchanged.
from pathlib import Path
import json
import pya
SOURCE=Path(__file__).resolve().parent
HERE=SOURCE.parents[2]/"build/layout/dac-trials"
HERE.mkdir(parents=True,exist_ok=True)
results=[]
for path in sorted(HERE.glob('*.gds')):
    layout=pya.Layout();layout.read(str(path))
    boundary=layout.layer(0,0)
    old=layout.top_cell().bbox().to_dtype(layout.dbu)
    for cell in layout.each_cell(): cell.shapes(boundary).clear()
    actual={cell.cell_index():cell.bbox() for cell in layout.each_cell()}
    for cell in layout.each_cell():
        cell.shapes(boundary).insert(actual[cell.cell_index()])
    for cell in layout.each_cell(): assert cell.bbox()==actual[cell.cell_index()]
    cell=layout.top_cell();bbox=cell.bbox().to_dtype(layout.dbu)
    if path.name=='fine_dac_res_placement.gds':
        assert abs(bbox.width()-76.16)<.01 and abs(bbox.height()-375.18)<.01
        assert sum(1 for _ in cell.each_inst())==100
    temporary=path.with_name(path.stem+'.normalized.gds')
    layout.write(str(temporary));temporary.replace(path)
    results.append(dict(file=path.name,width_um=bbox.width(),height_um=bbox.height(),
                        original_bbox=str(old),normalized_bound_only=True))
(HERE/'gds_review_checks.json').write_text(json.dumps(dict(note='KLayout geometry/readability checks and BOUND 0/0 annotation normalization only. Not KLayout DRC or LVS.',files=results),indent=2)+'\n')
print(f'PASS: {len(results)} GDS review exports; BOUND annotations normalized, process geometry unchanged')
