"""Placeholder body for labs, and the CC0 anatomy base the character artists model over.
usage: python3 -I tools/mannequin.py <ual1.glb> <rig.json> <out.glb>   (fingers are folded into the hand bone)"""
import json, struct, sys, importlib.util, os
import numpy as np
spec = importlib.util.spec_from_file_location('ca', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'convert_anims.py'))
src = open(spec.origin).read().rsplit('\nmain()', 1)[0]; ca = {}; exec(compile(src, 'ca', 'exec'), ca)
g = ca['Glb'](sys.argv[1]); rig = json.load(open(sys.argv[2]))
names = [b['name'] for b in rig['bones']]
jn = [g.j['nodes'][i]['name'] for i in g.j['skins'][0]['joints']]
def to(n):
    if n in ca['UAL1']: return ca['UAL1'].index(n)
    if n.endswith('.L') and ('f_' in n or 'thumb' in n): return names.index('hand_l')
    if n.endswith('.R') and ('f_' in n or 'thumb' in n): return names.index('hand_r')
    return 0
M = np.array([to(n) for n in jn]); P=[];N=[];U=[];J=[];W=[];I=[];base=0
for pr in g.j['meshes'][0]['primitives']:
    at = pr['attributes']; p=g.acc(at['POSITION']); P.append(p); N.append(g.acc(at['NORMAL'])); U.append(g.acc(at['TEXCOORD_0']) if 'TEXCOORD_0' in at else np.zeros((len(p),2)))
    j=M[g.acc(at['JOINTS_0']).astype(int)]; w=g.acc(at['WEIGHTS_0']); w=w/ w.sum(1,keepdims=True)
    d=np.zeros((len(p),22)); 
    for k in range(4): np.add.at(d,(np.arange(len(p)),j[:,k]),w[:,k])
    o=np.argsort(-d,1)[:,:4]; J.append(o); ww=np.take_along_axis(d,o,1); W.append(ww/ww.sum(1,keepdims=True)); I.append(g.acc(pr['indices'])[:,0].astype(int)+base); base+=len(p)
P,N,U,J,W,I=[np.concatenate(x) for x in (P,N,U,J,W,I)]
print('verts',len(P),'tris',len(I)//3,'bounds',P.min(0).round(3),P.max(0).round(3))
H=np.array([b['head'] for b in rig['bones']]); par=[b['parent'] for b in rig['bones']]
bufs=[]; views=[]; acc=[]; off=0
def add(a,comp,typ,target=None,mm=False):
    global off
    b=a.tobytes(); b+=b'\0'*(-len(b)%4); v={'buffer':0,'byteOffset':off,'byteLength':len(b)}
    if target: v['target']=target
    views.append(v); d={'bufferView':len(views)-1,'componentType':comp,'count':len(a),'type':typ}
    if mm: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
    acc.append(d); bufs.append(b); off+=len(b); return len(acc)-1
A={'POSITION':add(P.astype('<f4'),5126,'VEC3',34962,True),'NORMAL':add(N.astype('<f4'),5126,'VEC3',34962),'TEXCOORD_0':add(U.astype('<f4'),5126,'VEC2',34962),'JOINTS_0':add(J.astype('u1'),5121,'VEC4',34962),'WEIGHTS_0':add(W.astype('<f4'),5126,'VEC4',34962)}
ix=add(I.astype('<u4').reshape(-1,1),5125,'SCALAR',34963)
ib=np.tile(np.eye(4),(22,1,1)); ib[:,:3,3]=-H; ibi=add(ib.transpose(0,2,1).reshape(22,16).astype('<f4'),5126,'MAT4')
nodes=[{'name':names[i],'translation':(H[i]-(H[par[i]] if par[i]>=0 else 0)).tolist(),'children':[c for c in range(22) if par[c]==i]} for i in range(22)]
for n in nodes:
    if not n['children']: del n['children']
nodes+=[{'name':'body','mesh':0,'skin':0}]
j={'asset':{'version':'2.0','generator':'slowburn mannequin.py'},'scene':0,'scenes':[{'nodes':[0,22]}],'nodes':nodes,'meshes':[{'name':'body','primitives':[{'attributes':A,'indices':ix,'material':0}]}],'materials':[{'name':'body','pbrMetallicRoughness':{'baseColorFactor':[.6,.6,.65,1],'metallicFactor':0,'roughnessFactor':.6}}],'skins':[{'joints':list(range(22)),'inverseBindMatrices':ibi,'skeleton':0}],'buffers':[{'byteLength':off}],'bufferViews':views,'accessors':acc}
js=json.dumps(j).encode(); js+=b' '*(-len(js)%4); bb=b''.join(bufs)
open(sys.argv[3],'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(bb))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(bb),0x004E4942)+bb)
json.dump({'extraBones':[],'chains':[]},open(sys.argv[3].replace('.glb','.json'),'w'))
