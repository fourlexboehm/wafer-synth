"""Bring the buck RF input bypass next to VIN with short plane returns."""
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text();fps={f.GetReference():f for f in b.GetFootprints()}
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def xy(v):return tuple(p.ToMM(v))
oldground={(35.5,104.225),(36.5,104.225),(36.5,98.525),(37.8,98.525)}
for t in list(b.GetTracks()):
 a,c=xy(t.GetStart()),xy(t.GetEnd());n=t.GetNetname()
 if n=='GND' and (a in oldground or c in oldground):b.Delete(t)
 elif n=='+12V_A' and min(a[0],c[0])>=33 and max(a[0],c[0])<=40.2 and min(a[1],c[1])>=98 and max(a[1],c[1])<=106.5:b.Delete(t)
 elif n in {'RACK_NEG','RACK_NEG_FUSED'} and min(a[1],c[1])>93:b.Delete(t)
for ref,x,y,a in [('C227',33.5,100.5,90),('C228',36.875,100.05,180),('F2',36.5,106.5,90)]:f=fps[ref];f.SetPosition(mm(x,y));f.SetOrientationDegrees(a)
def track(n,points,w):
 for a,c in zip(points,points[1:]):
  t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(w));t.SetLayer(p.B_Cu);t.SetNet(b.FindNet(n));t.SetLocked(True);b.Add(t)
def ground(points):
 track('GND',points,.4);v=p.PCB_VIA(b);v.SetPosition(mm(*points[-1]));v.SetWidth(p.FromMM(.45));v.SetDrill(p.FromMM(.2));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNet(b.FindNet('GND'));v.SetLocked(True);b.Add(v)
track('+12V_A',[(39.8625,100.05),(37.65,100.05)],.4)
track('+12V_A',[(37.65,100.05),(37.65,102.95),(34.475,102.95),(33.5,101.975)],.4)
ground([(36.1,100.05),(36.1,101.1)])
ground([(33.5,99.025),(33.5,97.5)])
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('RF input bypass moved to 2.21mm VIN path; input bulk and fuse spaced for rear assembly')
