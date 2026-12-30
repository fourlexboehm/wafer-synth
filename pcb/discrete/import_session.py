#!/usr/bin/env python3
"""Import the subset of Specctra SES geometry emitted by Freerouting.
KiCad 9.0.7's standalone ImportSpecctraSES crashes on this host. Component
placement stays fixed; routes are decoded in explicit session resolution units.
Native KiCad DRC and netlist parity must be run after importing.
"""
import json, math, re
import pcbnew as p

def parse(text):
    tokens=iter(re.findall(r'"(?:\\.|[^"\\])*"|[^\s()]+|[()]',text))
    def read():
        result=[]
        for token in tokens:
            if token==')':return result
            result.append(read() if token=='(' else json.loads(token) if token.startswith('"') else token)
        raise ValueError('Unbalanced session')
    assert next(tokens)=='('
    return read()
def children(tree,key):return [item for item in tree if isinstance(item,list) and item and item[0]==key]
def one(tree,key):return next(iter(children(tree,key)),None)

def import_routes(board, path):
    tree=parse(path.read_text());assert tree[0]=='session'
    routes=one(tree,'routes');unit,density=one(routes,'resolution')[1:]
    assert unit=='um' and float(density)>0
    scale=1/(float(density)*1000)
    def position(x,y):return p.VECTOR2I(p.FromMM(float(x)*scale),p.FromMM(-float(y)*scale))
    placement=one(tree,'placement');placed={}
    for component in children(placement,'component'):
        for item in children(component,'place'):placed[item[1]]=item
    for fp in board.GetFootprints():
        ref=fp.GetReference();assert ref in placed, 'Footprint absent from session: '+ref
        if ref in ('R16','R17'):continue  # Fixed USB plan deliberately relocates these.
        item=placed[ref];pos=position(item[2],item[3]);old=fp.GetPosition()
        assert math.hypot(pos.x-old.x,pos.y-old.y)<=p.FromMM(.001), 'Session changed placement: '+ref
    stacks={}
    for stack in children(one(routes,'library_out'),'padstack'):
        match=re.fullmatch(r'Via\[0-3\]_(\d+):(\d+)_um',stack[1]);assert match, 'Unsupported via stack: '+stack[1]
        diameter,drill=(float(v)/1000 for v in match.groups())
        for shape in children(stack,'shape'):
            circle=one(shape,'circle');assert circle and abs(float(circle[2])*scale-diameter)<.00001
        stacks[stack[1]]=(diameter,drill)
    counts={'segments':0,'vias':0}
    assert not list(board.GetTracks()), 'Import requires a fresh unrouted board template'
    for net in children(one(routes,'network_out'),'net'):
        if net[1] in {'D+','D-','USB_DP','USB_DM'}:continue
        info=board.FindNet(net[1]);assert info is not None, 'Unknown session net: '+net[1]
        for wire in children(net,'wire'):
            path=one(wire,'path');layer=board.GetLayerID(path[1]);assert layer>=0
            width=float(path[2])*scale;coords=path[3:];assert len(coords)%2==0
            points=[position(x,y) for x,y in zip(coords[::2],coords[1::2])]
            for start,end in zip(points,points[1:]):
                if start==end:continue
                track=p.PCB_TRACK(board);track.SetStart(start);track.SetEnd(end);track.SetWidth(p.FromMM(width));track.SetLayer(layer);track.SetNet(info);board.Add(track);counts['segments']+=1
        for item in children(net,'via'):
            diameter,drill=stacks[item[1]]
            via=p.PCB_VIA(board);via.SetPosition(position(item[2],item[3]));via.SetWidth(p.FromMM(diameter));via.SetDrill(p.FromMM(drill));via.SetViaType(p.VIATYPE_THROUGH);via.SetLayerPair(p.F_Cu,p.B_Cu);via.SetNet(info);board.Add(via);counts['vias']+=1
    board.BuildConnectivity()
    print('Imported session geometry:',counts)
    return counts

def synchronize_nc(board, netlist):
    tree=parse(netlist.read_text());fp={f.GetReference():f for f in board.GetFootprints()};count=0
    for net in children(one(tree,'nets'),'net'):
        name=one(net,'name')[1]
        if not name.startswith('unconnected-'):continue
        info=board.FindNet(name)
        if info is None:
            info=p.NETINFO_ITEM(board,name);board.Add(info)
        for node in children(net,'node'):
            ref=one(node,'ref')[1];number=one(node,'pin')[1]
            for pad in fp[ref].Pads():
                if pad.GetNumber()==number:pad.SetNet(info);count+=1
    print('Synchronized',count,'intentional no-connect pad names')

def strip_routing(text):
    """Remove top-level track/via/zone blocks without touching footprint geometry."""
    depth=0;quoted=False;escape=False;start=None;key=None;spans=[]
    for i,c in enumerate(text):
        if escape:escape=False;continue
        if quoted and c=='\\':escape=True;continue
        if c=='"':quoted=not quoted;continue
        if quoted:continue
        if c=='(':
            depth+=1
            if depth==2:
                start=i;match=re.match(r'[^\s()]+',text[i+1:]);key=match[0] if match else None
        elif c==')':
            if depth==2 and key in {'segment','via','zone'}:spans.append((start,i+1))
            depth-=1
    assert depth==0 and not quoted
    chunks=[];previous=0
    for start,end in spans:chunks.append(text[previous:start]);previous=end
    chunks.append(text[previous:])
    return ''.join(chunks)
