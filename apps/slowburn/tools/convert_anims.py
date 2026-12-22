"""Turn the CC0 Universal Animation Library GLBs (Quaternius) into this game's rig and clip bank.

The game's rig is "translation only": in the bind pose every bone's local axes line up with model
space (+Y up, facing +Z, the character's left is +X). A clip stores, per frame, the hips position and
one parent-relative rotation per bone, all relative to that bind pose. Forward kinematics is then just
  worldQ[i] = worldQ[parent] * q[i];  worldP[i] = worldP[parent] + worldQ[parent] * offset[i]
and the skinning matrix is T(worldP) * R(worldQ) * T(-restHead).

usage: python3 -I convert_anims.py <ual1.glb> <ual2.glb> <out rig.json> <out dir>
"""
import json, struct, sys, os
import numpy as np

NAMES = ['hips','spine1','spine2','spine3','neck','head',
         'clav_l','uarm_l','farm_l','hand_l','clav_r','uarm_r','farm_r','hand_r',
         'thigh_l','calf_l','foot_l','toe_l','thigh_r','calf_r','foot_r','toe_r']
PARENT = [-1,0,1,2,3,4, 3,6,7,8, 3,10,11,12, 0,14,15,16, 0,18,19,20]
UAL1 = ['DEF-hips','DEF-spine.001','DEF-spine.002','DEF-spine.003','DEF-neck','DEF-head',
        'DEF-shoulder.L','DEF-upper_arm.L','DEF-forearm.L','DEF-hand.L','DEF-shoulder.R','DEF-upper_arm.R','DEF-forearm.R','DEF-hand.R',
        'DEF-thigh.L','DEF-shin.L','DEF-foot.L','DEF-toe.L','DEF-thigh.R','DEF-shin.R','DEF-foot.R','DEF-toe.R']
UAL2 = ['pelvis','spine_01','spine_02','spine_03','neck_01','Head',
        'clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r',
        'thigh_l','calf_l','foot_l','ball_l','thigh_r','calf_r','foot_r','ball_r']
FPS = 30

def qmul(a,b):
    ax,ay,az,aw=np.moveaxis(a,-1,0); bx,by,bz,bw=np.moveaxis(b,-1,0)
    return np.stack([aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx, aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz],-1)
def qinv(q): return q*np.array([-1,-1,-1,1.0])
def qrot(q,v):
    u=q[...,:3]; w=q[...,3:]; t=2*np.cross(u,v); return v+w*t+np.cross(u,t)
def m2q(m):
    m=m/np.linalg.norm(m,axis=0,keepdims=True); K=np.array([
      [m[0,0]-m[1,1]-m[2,2],0,0,0],[m[1,0]+m[0,1],m[1,1]-m[0,0]-m[2,2],0,0],
      [m[2,0]+m[0,2],m[2,1]+m[1,2],m[2,2]-m[0,0]-m[1,1],0],[m[2,1]-m[1,2],m[0,2]-m[2,0],m[1,0]-m[0,1],m[0,0]+m[1,1]+m[2,2]]])/3
    w,v=np.linalg.eigh(K); q=v[:,np.argmax(w)]; return q if q[3]>=0 else -q

class Glb:
    def __init__(s,p):
        b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; s.j=json.loads(b[20:20+n]); s.bin=b[20+n+8:]
        s.par=[-1]*len(s.j['nodes'])
        for i,nd in enumerate(s.j['nodes']):
            for c in nd.get('children',[]): s.par[c]=i
        s.idx={nd.get('name'):i for i,nd in enumerate(s.j['nodes'])}
    def acc(s,i):
        a=s.j['accessors'][i]; bv=s.j['bufferViews'][a['bufferView']]
        t={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4',5122:'<i2',5120:'i1'}[a['componentType']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        off=bv.get('byteOffset',0)+a.get('byteOffset',0); st=bv.get('byteStride')
        dt=np.dtype(t)
        if st and st!=dt.itemsize*k:
            return np.stack([np.frombuffer(s.bin,dt,k,off+st*r) for r in range(a['count'])]).astype(np.float64)
        return np.frombuffer(s.bin,dt,a['count']*k,off).reshape(a['count'],k).astype(np.float64)
    def bind(s):
        sk=s.j['skins'][0]; ib=s.acc(sk['inverseBindMatrices']); out={}
        for n,m in zip(sk['joints'],ib):
            M=np.linalg.inv(m.reshape(4,4).T); out[s.j['nodes'][n]['name']]=(M[:3,3],m2q(M[:3,:3]),M)
        return out
    def clip(s,a,fps=FPS):
        dur=max(s.acc(x['input'])[-1,0] for x in a['samplers']); nf=max(2,int(round(dur*fps))+1); ts=np.linspace(0,dur,nf)
        N=len(s.j['nodes']); T=np.zeros((N,nf,3)); R=np.zeros((N,nf,4)); S=np.ones((N,nf,3)); R[...,3]=1
        for i,nd in enumerate(s.j['nodes']):
            if 'translation' in nd: T[i]=nd['translation']
            if 'rotation' in nd: R[i]=nd['rotation']
            if 'scale' in nd: S[i]=nd['scale']
        for ch in a['channels']:
            sm=a['samplers'][ch['sampler']]; t=s.acc(sm['input'])[:,0]; v=s.acc(sm['output']); n=ch['target']['node']; p=ch['target']['path']
            if sm.get('interpolation')=='CUBICSPLINE': v=v.reshape(len(t),3,-1)[:,1]
            k=np.clip(np.searchsorted(t,ts,side='right')-1,0,len(t)-1); k2=np.minimum(k+1,len(t)-1)
            f=np.where(k2>k,(ts-t[k])/np.maximum(t[k2]-t[k],1e-9),0)[:,None]; f=np.clip(f,0,1)
            if sm.get('interpolation')=='STEP': f=f*0
            if p=='rotation':
                a0=v[k]; b0=v[k2]; d=np.sum(a0*b0,-1,keepdims=True); b0=np.where(d<0,-b0,b0); q=a0*(1-f)+b0*f; R[n]=q/np.linalg.norm(q,axis=-1,keepdims=True)
            elif p=='translation': T[n]=v[k]*(1-f)+v[k2]*f
            elif p=='scale': S[n]=v[k]*(1-f)+v[k2]*f
        order=[]; 
        def visit(i):
            order.append(i)
            for c in s.j['nodes'][i].get('children',[]): visit(c)
        for i in range(N):
            if s.par[i]<0: visit(i)
        WP=np.zeros((N,nf,3)); WQ=np.zeros((N,nf,4)); WS=np.ones((N,nf,3))
        for i in order:
            p=s.par[i]
            if p<0: WP[i],WQ[i],WS[i]=T[i],R[i],S[i]
            else: WP[i]=WP[p]+qrot(WQ[p],T[i]*WS[p]); WQ[i]=qmul(WQ[p],R[i]); WS[i]=WS[p]*S[i]
        return dur,nf,WP,WQ

def main():
    g1,g2=Glb(sys.argv[1]),Glb(sys.argv[2]); rigp,outd=sys.argv[3],sys.argv[4]
    b1=g1.bind(); heads=np.array([b1[n][0] for n in UAL1])
    rig={'units':'metres','up':'+Y','facing':'+Z','left':'+X','pose':'T','bones':[{'name':n,'parent':PARENT[i],'head':[round(float(x),5) for x in heads[i]]} for i,n in enumerate(NAMES)]}
    # tips, for capsules and IK
    tips={'head':(b1['DEF-head'][2]@np.array([0,0.24,0,1]))[:3],'hand_l':b1['DEF-f_middle.02.L'][0],'hand_r':b1['DEF-f_middle.02.R'][0]}
    rig['tips']={k:[round(float(x),5) for x in v] for k,v in tips.items()}
    json.dump(rig,open(rigp,'w'),indent=1)
    offs=np.array([heads[i]-(heads[PARENT[i]] if PARENT[i]>=0 else 0) for i in range(22)])
    clips=[]; blob=bytearray()
    for g,names,src in ((g1,UAL1,'ual1'),(g2,UAL2,'ual2')):
        bd=g.bind(); hb=bd[names[0]][0]; scale=heads[0][1]/hb[1]
        for a in g.j['animations']:
            dur,nf,WP,WQ=g.clip(a); ix=[g.idx[n] for n in names]
            G=[qmul(WQ[ix[i]],np.broadcast_to(qinv(bd[names[i]][1]),(nf,4))) for i in range(22)]
            q=np.stack([G[i] if PARENT[i]<0 else qmul(qinv(G[PARENT[i]]),G[i]) for i in range(22)],1)
            q/=np.linalg.norm(q,axis=-1,keepdims=True)
            for f in range(1,nf):
                s=np.sum(q[f]*q[f-1],-1,keepdims=True); q[f]=np.where(s<0,-q[f],q[f])
            hp=WP[ix[0]]*scale
            # foot heights / FK check
            clips.append({'name':a['name'],'src':src,'frames':nf,'fps':round((nf-1)/dur,4),'dur':round(dur,4),'loop':a['name'].endswith('_Loop'),'off':len(blob)})
            blob+=hp.astype('<f4').tobytes(); blob+=np.round(q*32767).astype('<i2').tobytes()
    os.makedirs(outd,exist_ok=True)
    json.dump({'bones':NAMES,'clips':clips},open(os.path.join(outd,'clips.json'),'w'))
    open(os.path.join(outd,'clips.bin'),'wb').write(blob)
    print('rig height',heads[5][1],'clips',len(clips),'bytes',len(blob))
    for n,h in zip(NAMES,heads): print(f'{n:9s}',np.round(h,3))
    print('tips',rig['tips'])
main()
