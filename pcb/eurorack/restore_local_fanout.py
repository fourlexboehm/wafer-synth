"""Recover validated controller escapes, preserving the new USB-sense via.
The old SPI through-via was reassigned; join its former branches at the new
clock via without restoring copper onto the USB-sense node.
"""
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));old=p.LoadBoard(str(ROOT/'layout-archive/pre-rack-interfaces/discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
def xy(v):return tuple(p.ToMM(v))
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
for t in list(b.GetTracks()):
 if t.GetNetname()=='TUNE_6':b.Delete(t)
ids={t.m_Uuid.AsString() for t in b.GetTracks()};count=0
skip={'b63a3462-9004-4961-bc7c-f8d4d100c3fd','2dcc8a82-f9fe-4b1f-b57d-536549056f55','b8c1e9a2-a104-49f0-b52b-2d95564ad7cb','d9beb671-a429-472b-9017-8e3f550b75b4'}
for t in old.GetTracks():
 net=t.GetNetname();u=t.m_Uuid.AsString()
 if u in ids or u in skip:continue
 if net=='SPI_SCLK':
  a,c=xy(t.GetStart()),xy(t.GetEnd())
  if min(a[0],c[0])<48 or max(a[0],c[0])>62 or min(a[1],c[1])<20 or max(a[1],c[1])>31:continue
 elif net!='TUNE_6':continue
 t=t.Duplicate();t.SetParent(b);t.SetNet(b.FindNet(net));b.Add(t);count+=1
for layer,points in [(p.In2_Cu,[(61.3366,25.2223),(60.75,25.5)]),(p.F_Cu,[(57.921,24.3315),(59.0895,25.5),(60.75,25.5)])]:
 for a,c in zip(points,points[1:]):
  t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(.15));t.SetLayer(layer);t.SetNet(b.FindNet('SPI_SCLK'));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('Restored',count,'validated escape/tuning pieces; joined SPI at the relocated via')
