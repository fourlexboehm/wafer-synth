#!/usr/bin/env python3
"""Fixed USB full-speed route, including both USB-C orientation pin pairs.
Moves only the two series resistors; all other placement remains unchanged.
"""
import math
import pcbnew as p

def apply(b):
    for item in list(b.GetTracks()):
     if item.GetNetname() in {'D+','D-','USB_DP','USB_DM'}:b.Delete(item)
    fps={f.GetReference():f for f in b.GetFootprints()}
    def mm(x,y):return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
    def track(net,points,layer=p.F_Cu):
     for a,c in zip(points,points[1:]):
      t=p.PCB_TRACK(b);t.SetStart(mm(*a));t.SetEnd(mm(*c));t.SetWidth(p.FromMM(.16));t.SetLayer(layer);t.SetNet(b.FindNet(net));t.SetLocked(True);b.Add(t)
    def via(net,x,y):
     v=p.PCB_VIA(b);v.SetPosition(mm(x,y));v.SetWidth(p.FromMM(.45));v.SetDrill(p.FromMM(.2));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNet(b.FindNet(net));v.SetLocked(True);b.Add(v)
    def length(points):return sum(math.dist(a,c) for a,c in zip(points,points[1:]))
    for r,x in [('R16',28.7),('R17',30.5)]:fps[r].SetOrientationDegrees(270);fps[r].SetPosition(mm(x,11.5))
    plus=[(11.75,1.955),(11.75,2.8),(11.45,3.1),(11.45,7.7),(11.75,8),(16.15,12.4),(20.15,12.4),(23.15,9.4),(28.7,9.4),(28.7,10.675)]
    minus=[(12.25,1.955),(12.25,2.8),(12.6,3.15),(12.6,7.442893),(12.25,7.792893),(16.457107,12.0),(19.984314,12.0),(22.984314,9.0),(28.825,9.0),(30.5,10.675)]
    chipplus=[(26.4,18.55),(26.4,17.175),(27.5,16.075),(27.5,14.325),(28.7,13.125),(28.7,12.325)]
    chipminus=[(26.8,18.55),(26.8,17.341),(27.9,16.241),(27.9,14.925),(30.5,12.325)]
    delta=length(minus)+length(chipminus)-length(plus)-length(chipplus)
    height=(delta-2*(math.sqrt(.5)-.5))/2
    plus[6:6]=[(18,12.4),(18.5,12.9),(18.5,12.9+height),(19.5,12.9+height),(19.5,12.9),(20,12.4)]
    track('D+',plus);track('D-',minus);track('USB_DP',chipplus);track('USB_DM',chipminus)
    track('D+',[(12.75,1.955),(12.75,2.8),(13.2,3.25),(13.2,3.9)])
    track('D-',[(11.25,1.955),(11.25,2.8),(10.65,3.4),(10.65,4.8)])
    for n,x,y in [('D+',11.45,3.9),('D+',13.2,3.9),('D-',10.65,4.8),('D-',12.6,4.8)]:via(n,x,y)
    track('D+',[(11.45,3.9),(13.2,3.9)],p.B_Cu);track('D-',[(10.65,4.8),(12.6,4.8)],p.B_Cu)
    report={'source':'J3 A6/A7 to U1 52/51, excluding resistor body length','dp_length_mm':length(plus)+length(chipplus),'dm_length_mm':length(minus)+length(chipminus),'width_mm':.16,'main_pair_center_spacing_mm':.4,'stackup':'JLC04161H-3313, 1.6 mm nominal, 1 oz outer / 0.5 oz inner copper', 'calculator_target_ohm':90, 'calculator_spacing_mm':.24, 'calculator_width_mm':.161, 'calculator_source':'https://jlcpcb.com/pcb-impedance-calculator/', 'note':'Main pair uses 0.16 mm width; pin breakouts, a short matching meander and USB-C orientation ties depart from ideal coupling. Vendor confirmation of 90 ohm +/-10% and prototype USB testing remain required.'}
    return report
