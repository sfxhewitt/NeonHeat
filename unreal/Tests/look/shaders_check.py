import sys,re,subprocess,os
sys.path.insert(0,'/home/claude/ue/unreal/Scripts'); sys.dont_write_bytecode=True
import shaders as h
src=open('/home/claude/ue/unreal/Scripts/build_content.py').read()
glass=h.NOISE+re.search(r"M_Glass'.*?hl\.NOISE \+ '''(.*?)'''",src,re.S).group(1)
decal=re.search(r"custom\('(float4 a = .*?)',\n",src).group(1)
f1,f2,f3,f4='float','float2','float3','float4'
T='Texture2D'
S={
'SURFACE':(h.SURFACE,dict(UV=f2,WP=f3,T=f1,VC=f3,VCA=f1,NW=f3,TA=T,TN=T,Metal=f1,Wet=f1,Rain=f1,Bump=f1),dict(Rough=f1,NormalW=f3,MetalO=f1,AO=f1),f3),
'NEON':(h.NEON,dict(UV=f2,UV1=f2,VC=f3,VCA=f1,T=f1,G0=f1,G1=f1,G2=f1,Gain=f1),{},f3),
'SCREEN':(h.SCREEN,dict(UV=f2,VC=f3,VCA=f1,T=f1,TA=T,Gain=f1),{},f3),
'BODY':(h.BODY,dict(UV=f2,WP=f3,T=f1,NW=f3,TA=T,TN=T,TM=T,Glow=f3,GlowGain=f1,Tint=f3,Wet=f1,Hit=f1,Cam=f3),dict(Rough=f1,NormalT=f3,MetalO=f1,AO=f1,Emit=f3),f3),
'HOLE':(h.HOLE,dict(UV=f2,Seed=f1),dict(Depth=f1,NormalT=f3),f1),
'RAIN':(h.RAIN_WPO,dict(OP=f3,Cam=f3,T=f1,Rnd=f1,Wind=f3,Half=f3,TR=T,At=f3,Size=f3),{},f3),
'SMOKE':(h.SMOKE,dict(NW=f3,Cam=f3,Rnd=f1,Life=f1,Alpha=f1),{},f1),
'GLASS':(glass,dict(UV=f2,Tint=f3),dict(NormalT=f3,Alpha=f1,Rough=f1),f3),
'DECAL':(decal,dict(UV=f2,VC=f3,VCA=f1,TA=T),dict(Alpha=f1,Rough=f1),f3),
}
dxc=[os.path.join(r,'dxc') for r,_,f in os.walk('/tmp/dxc') if 'dxc' in f and 'bin' in r][0]
for n,(code,ins,outs,ret) in S.items():
    a=['FMaterialPixelParameters Parameters']; call=['P']; decl=''
    for k,t in ins.items():
        a.append(f'{t} {k}'); 
        if t==T: a.append(f'SamplerState {k}Sampler'); decl+=f'Texture2D g_{k}; SamplerState g_{k}S;\n'; call+= [f'g_{k}',f'g_{k}S']
        else: call.append(f'({t})uv.x')
    pre=''
    for k,t in outs.items(): a.append(f'inout {t} {k}'); pre+=f'{t} o_{k}=0;'; call.append('o_'+k)
    use=' + '.join([f'dot((float3)f(ARGS),1)']+[f'dot((float3)o_{k},1)' for k in outs])
    body=f'''struct FMaterialPixelParameters {{ float3x3 TangentToWorld; }};
#define Texture2DSample(t,s,u) t.Sample(s,u)
#define Texture2DSampleLevel(t,s,u,l) t.SampleLevel(s,u,l)
{decl}
{ret} f({', '.join(a)}) {{
{code}
}}
float4 main(float2 uv:TEXCOORD0):SV_Target {{ FMaterialPixelParameters P; P.TangentToWorld=(float3x3)uv.x; {pre} float r = dot((float3)f({', '.join(call)}),1); {' '.join(f'r += dot((float3)o_{k},1);' for k in outs)} return r; }}'''
    open(f'/tmp/uechk/{n}.hlsl','w').write(body)
    r=subprocess.run([dxc,'-T','ps_6_6','-HV','2021','-E','main',f'/tmp/uechk/{n}.hlsl','-Fo','/dev/null'],capture_output=True,text=True)
    print(n,'ok' if r.returncode==0 else 'FAIL',(r.stderr or '')[:900])
