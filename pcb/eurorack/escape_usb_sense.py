"""Reassign an existing legal via position to USB sensing; relocate SPI fanout.
Only the clock tracks attached to this via are removed for local rerouting.
"""
from pathlib import Path
import wx,pcbnew as p
app=wx.App(False);wx.Log.EnableLogging(False)
ROOT=Path(__file__).resolve().parent;b=p.LoadBoard(str(ROOT/'discrete.kicad_pcb'));project=(ROOT/'discrete.kicad_pro').read_text()
def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
v=next(t for t in b.GetTracks() if t.m_Uuid.AsString()=='b63a3462-9004-4961-bc7c-f8d4d100c3fd');assert v.GetNetname()=='SPI_SCLK'
old=v.GetPosition();cut=[]
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA) or t.GetNetname()!='SPI_SCLK':continue
 if t.GetStart()==old or t.GetEnd()==old:cut.append(t.m_Uuid.AsString());b.Delete(t)
v.SetNet(b.FindNet('USB_VBUS_SENSE'))
clock=p.PCB_VIA(b);clock.SetPosition(mm(60.75,25.5));clock.SetWidth(p.FromMM(.45));clock.SetDrill(p.FromMM(.2));clock.SetViaType(p.VIATYPE_THROUGH);clock.SetLayerPair(p.F_Cu,p.B_Cu);clock.SetNet(b.FindNet('SPI_SCLK'));b.Add(clock)
points=[(57.95,25.2),(58.3,25.2),(58.4034,25.0966),(58.6861,25.0966)]
for a,c in zip(points,points[1:]):
 t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(.1));t.SetLayer(p.B_Cu);t.SetNet(b.FindNet('USB_VBUS_SENSE'));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(ROOT/'discrete.kicad_pcb'),b);(ROOT/'discrete.kicad_pro').write_text(project)
print('USB sense GPIO reaches existing legal via position; relocated SPI via; removed attached SPI pieces:',cut)
