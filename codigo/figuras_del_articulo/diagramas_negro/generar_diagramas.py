"""Figuras 1, 5, 7a y 11 con el mismo estilo que las arquitecturas. La 5 sigue el diseño de Codex (PARA_CODEX_todos_los_diagramas_23dic/salida).
Textos: los aprobados (textos.json de esa carpeta). Los íconos se recortan de los SVG anteriores."""
import re, json, copy, base64, io
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from generar import *
X0=Path(r'E:\Projects\deep learning\SOCIS\PARA_CODEX_todos_los_diagramas_23dic/salida'); NS='{http://www.w3.org/2000/svg}'; ET.register_namespace('','http://www.w3.org/2000/svg'); ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
CLA='#F4F4F4'
def dibujo(n):
    r=ET.parse(X0/f'{n}.svg').getroot(); g=copy.deepcopy(r.find('{*}g')); g.attrib.pop('transform')
    for e in list(g.iter()):
        for c in list(e):
            N=[float(v) for v in re.findall(r'-?\d+\.?\d*',c.get('d') or '')]; 
            if N and (max(N[::2])-min(N[::2])>28 or 'clip' in c.tag): e.remove(c)
            elif c.tag.endswith(('defs','metadata')) and 'fig' in (e.get('id') or ''): e.remove(c)
    s=ET.tostring(g,encoding='unicode').replace('#000000',INK).replace('#d9d9d9','#CCCCCC')
    return re.sub(r'(id="|url\(#|href="#)',lambda m:m[0]+n,s)
DIB={n:dibujo(n) for n in ('Fig01_fases','Fig11a_proceso','Fig11b_indice')}
IC={'mapa':('Fig01_fases',30.5,23,23,19),'red':('Fig11a_proceso',124,15.5,26,23.5),'casa':('Fig11a_proceso',29,15,26,24),'medidor':('Fig11a_proceso',219.5,20,25,16),'persona':('Fig11a_proceso',317,16.5,19,22.5),
    'dron':('Fig11b_indice',3.5,26,21,22),'ficha':('Fig11b_indice',5.5,120.5,17,21),'usuarios':('Fig01_fases',30.5,390.5,23,20.5)}
def icono(s,k,cx,cy,h):
    n,x,y,w,a=IC[k]; W_=h*w/a; s.a(f'<svg x="{cx-W_/2:.1f}" y="{cy-h/2:.1f}" width="{W_:.1f}" height="{h}" viewBox="{x} {y} {w} {a}">{DIB[n]}</svg>')
def caja(s,x,y,w,h,L,f='#fff',c=INK,z=T8,bt=1):
    """caja con líneas centradas; la primera en negrita"""
    s.r(x,y,w,h,f,TR if f==TR else INK,2,2); n=len(L); y0=y+h/2-(n-1)*15+9
    for i,t in enumerate(L): s.t(x+w/2,y0+i*30,t,z if i<bt else T7,int(i<bt),c='#fff' if f==TR else c)

def f01():
    T=json.loads((X0.parent/'textos.json').read_text(encoding='utf8'))['Fig01_fases'][3:-1]; F=[]; i=0
    while i<len(T):                       # Fase, nombre (hasta la primera viñeta), viñetas
        t=T[i]
        if re.fullmatch(r'Fase \d',t): F.append(dict(n=t,nom=[],v=[])); m='nom'
        elif t=='•': F[-1]['v'].append([]); m='v'
        elif m=='nom': F[-1]['nom'].append(t)
        else: F[-1]['v'][-1].append(t)
        i+=1
    corte=[5,5,6,6,2]; ico=['mapa','dron','red','ficha','usuarios']; P=30; H=[max(len(sum(f['v'][:k],[]))*P+34,86+len(f['nom'])*29+58) for f,k in zip(F,corte)]
    s=S(52+sum(H)+34*4+8); cols=((4,290,'Fase'),(336,834,'Actividades'),(1216,340,'Productos'))
    for x,w,t in cols: s.r(x,3,w,40,TR,TR,2,2); s.t(x+w/2,32,t,T8,1,c='#fff')
    y=54; C=[]
    for f,k,h,ic in zip(F,corte,H,ico):
        cy=y+h/2; C.append((y,h)); s.r(4,y,290,h,GR,INK,2,2); s.r(336,y,834,h,'#fff',INK,2,2); s.r(1216,y,340,h,CLA,INK,2,2)
        b=86+len(f['nom'])*29+14; t0=cy-b/2; icono(s,ic,149,t0+30,64); s.t(149,t0+92,f['n'],T8,1,c=TR)
        for j,t in enumerate(f['nom']): s.t(149,t0+122+j*29,t,T7)
        for x,V in ((352,f['v'][:k]),(1232,f['v'][k:])):
            n=sum(map(len,V)); yy=cy-(n-1)*P/2+8
            for v in V:
                s.a(f'<circle cx="{x+6}" cy="{yy-8:.1f}" r="4" fill="{TR}"/>')
                for t in v: s.t(x+22,yy,t,T7,an='start'); yy+=P
        s.l([(294,cy),(336,cy)]); s.l([(1170,cy),(1216,cy)]); y+=h
        if f is not F[-1]: s.l([(149,y),(149,y+34)])
        y+=34
    a,b=C[3][0]+C[3][1]/2,C[2][0]+C[2][1]/2; s.l([(1556,a),(1596,a),(1596,b),(1556,b)],d='8 6'); m=(a+b)/2
    s.a(f'<text transform="translate(1628,{m:.1f}) rotate(-90)" text-anchor="middle" font-family="Times New Roman, Times, serif" font-size="{T65}" font-style="italic" fill="{INK}">correcciones y reentrenamiento (trabajo futuro)</text>'); s.fin('Fig01_fases')

def f05():
    s=S(560); im=Image.open(A.parent/'finales_tnr/Fig03_fuentes_datos.png').convert('RGB')
    for i,(x0,a,b) in enumerate(((118,'BD-1: fachadas','307 fotos anotadas'),(1118,'BD-2: patologías','grietas, humedad, acero'),(2119,'BD-3: terreno','ortofoto, MDS, MDT y suelo'))):
        c=im.crop((x0,64,x0+828,673)); q=io.BytesIO(); c.save(q,'JPEG',quality=95,subsampling=0); x=5+i*570; h=500*609/828
        s.a(f'<image x="{x}" y="5" width="500" height="{h:.1f}" preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{base64.b64encode(q.getvalue()).decode()}"/>'); s.r(x,5,500,h,'none',INK,1.8,0)
        if i==2:
            s.a('<defs><linearGradient id="pend"><stop stop-color="#E6E6E6"/><stop offset="1" stop-color="#000"/></linearGradient></defs>'); s.r(x+145,h+17,230,16,'url(#pend)',INK,1.4,0); s.t(x+135,h+33,'pendiente 0%',an='end'); s.t(x+385,h+33,'≥ 60%',an='start')
        s.l([(x+250,h+(42 if i==2 else 5)),(x+250,436)]); s.r(x,436,500,118,'#fff',TR,2,2); s.r(x,436,500,56,TR,TR,2,2); s.t(x+250,474,a,T8,1,c='#fff'); s.t(x+250,531,b,T7)
    s.fin('Fig05_bases')

def f07a():
    s=S(668); D='7 5'; f=lambda *a,**k: s.l(*a,sw=2.2,**k)
    def q(x,y,w,h,c): s.r(x,y,w,h,c,tono(c,-.4),1.4,1)
    def trap(x,y,w,h1,h2,c): s.a(f'<polygon points="{x},{y-h1/2} {x+w},{y-h2/2} {x+w},{y+h2/2} {x},{y+h1/2}" fill="{c}" stroke="{tono(c,-.4)}" stroke-width="1.4"/>')
    N=[('DeepLabV3+','EfficientNet-B3'),('U-Net','EfficientNet-B3'),('FPN','EfficientNet-B3'),('UPerNet','ConvNeXt-T'),('SegFormer','MiT-B2 y MiT-B5'),('Mask2Former','Swin-T')]
    for i,(a,b) in enumerate(N):
        x=4+i%3*556; y=4+i//3*334; s.r(x,y,530,320,'#fff',GB,1.6,2); s.t(x+265,y+34,a,T8,1); s.t(x+265,y+62,b,T65,i=1)
        if i==0:
            trap(x+45,y+155,95,130,62,MP); s.t(x+214,y+92,'ASPP')
            for j in range(4): q(x+188,y+102+j*28,52,20,TR)
            f([(x+140,y+155),(x+188,y+155)]); q(x+300,y+133,44,44,MP); f([(x+240,y+155),(x+300,y+155)]); f([(x+322,y+177),(x+322,y+238)])
            q(x+300,y+238,44,44,TR); f([(x+92,y+206),(x+92,y+260),(x+300,y+260)],d=D); trap(x+390,y+260,90,40,98,TR); f([(x+344,y+260),(x+390,y+260)])
        if i==1:
            for j in range(3):
                yy=y+90+j*52; xl=x+60+j*68; xr=x+436-j*68; q(xl,yy,34,44,MP); q(xr,yy,34,44,TR); f([(xl+34,yy+15),(xr,yy+15)],d=D)
                if j<2: f([(xl+34,yy+34),(xl+85,yy+34),(xl+85,yy+52)]); f([(xr-51,yy+52),(xr-51,yy+34),(xr,yy+34)])
            q(x+215,y+258,100,30,MP); f([(x+213,y+238),(x+213,y+246),(x+235,y+246),(x+235,y+258)]) ; f([(x+295,y+258),(x+295,y+246),(x+317,y+246),(x+317,y+238)])
        if i in (2,3):
            cl,cr=(x+135,x+385) if i==2 else (x+115,x+330)
            for j in range(4):
                yy=y+90+j*54; w=44+j*(38 if i==2 else 32); wr=w if i==2 else (70,76,108,140)[j]; q(cl-w/2,yy,w,30,MP); q(cr-wr/2,yy,wr,30,TR); f([(cl+w/2,yy+15),(cr-wr/2,yy+15)],d=D)
                if j<3: f([(cl,yy+54),(cl,yy+30)]); f([(cr,yy+30),(cr,yy+54)])
                if i==3: f([(cr+wr/2,yy+15),(x+455,yy+15)])
            if i==3: s.t(cr,y+113,'PPM',T65,1,c='#fff'); q(x+455,y+90,40,192,TR)
        if i==4:
            s.t(x+155,y+94,'transformador')
            for j in range(4): h=150-j*32; xx=x+50+j*66; q(xx,y+256-h,42,h,MP); s.l([(xx+21,y+256),(xx+21,y+282)],sw=2.2,fl=0)
            f([(x+71,y+282),(x+390,y+282)]); q(x+390,y+106,92,192,TR); s.t(x+436,y+210,'MLP',T7,1,c='#fff')
        if i==5:
            trap(x+30,y+150,88,130,62,MP); f([(x+118,y+150),(x+160,y+150)])
            for j,w in enumerate((92,68,44)): q(x+160,y+97+j*39,w,28,TR)
            f([(x+252,y+111),(x+367,y+111),(x+367,y+136)]); s.a(f'<circle cx="{x+367}" cy="{y+150}" r="14" fill="#fff" stroke="{INK}" stroke-width="2"/>'); s.t(x+367,y+158,'×',T8)
            s.t(x+82,y+246,'consultas')
            for j in range(4): q(x+54+j*16,y+256,8,34,TR)
            q(x+160,y+250,108,46,TR); s.t(x+214,y+281,'transf.',T65,1,c='#fff'); f([(x+116,y+273),(x+160,y+273)]); f([(x+182,y+203),(x+182,y+250)]); f([(x+268,y+273),(x+367,y+273),(x+367,y+164)]); f([(x+381,y+150),(x+418,y+150)])
            for j in (2,1,0): s.r(x+420+j*13,y+128-j*13,56,56,TR,'#fff',2.4,1)
    s.fin('Fig07a_comparacion')

def f11():
    s=S(1130); s.t(4,30,'(a)',T8,1,'start')
    for i,(k,t,L) in enumerate((('casa','Foto',['de la fachada']),('red','Modelos',['elementos','y daños']),('medidor','Indicadores',['pisos, ejes','y medidas']),('persona','Experto',['revisa, corrige','y completa (b)']))):
        x=20+i*436; icono(s,k,x+151,78,96 if k!='medidor' else 70); caja(s,x,142,302,78,[t],TR)
        for j,l in enumerate(L): s.t(x+151,252+j*28,l,T7)
        if i<3: s.l([(x+302,181),(x+436,181)])
    o=350; s.t(4,o+8,'(b)',T8,1,'start')
    for x,t in ((270,'Fuente del dato'),(690,'Clase por parámetro'),(1040,'Índice'),(1460,'Resultado')): s.t(x,o+36,t,T8,1,c=TR)
    Y=[o+62+i*130 for i in range(4)]; m=(Y[0]+Y[3]+106)/2
    for y,k,a,b in zip(Y,('dron','red','persona','ficha'),('UAV y ortofoto','Modelos (fotos)','Inspector','Croquis tipo y norma'),('P4 · P6 · P9','P1 · P7 · P10 · P11','P2 · P5 · confirma','P3 · P8')):
        icono(s,k,56,y+53,86); caja(s,120,y,300,106,[a,b]); s.l([(420,y+53),(476,y+53)],fl=0)
    s.l([(476,Y[0]+53),(476,Y[3]+53)],fl=0); s.l([(476,m),(540,m)]); caja(s,540,m-80,300,160,['11 parámetros','clase A–D'],TR,bt=2); s.t(690,m+112,'si falta un dato:',T7); s.t(690,m+140,'rango de clases',T7)
    s.l([(840,m),(900,m)]); s.r(900,m-80,280,160,TR,TR,2,2); s.a(f'<text x="1040" y="{m+10}" text-anchor="middle" font-family="Times New Roman, Times, serif" font-size="34" font-weight="bold" fill="#fff">Iv = Σ K·W</text>'); s.t(1040,m+112,'Iv mín – Iv máx (0 a 100)',T7); s.t(1040,m+140,'límites 15 y 35',T7)
    R=[m-53+d for d in (-140,0,140)]; s.l([(1180,m),(1236,m)],fl=0); s.l([(1236,R[0]+53),(1236,R[2]+53)],fl=0)
    for y,a,b in zip(R,('Clase','Parcial','No determinable'),('baja · media · alta','rango en una clase','rango entre clases')): s.l([(1236,y+53),(1290,y+53)]); caja(s,1290,y,340,106,[a,b])
    y=Y[3]+136; s.r(20,y,1610,62,GR,GB,2,2); s.t(825,y+40,'Alertas aparte: talud o muro de contención dañado, grietas ≥ 3 mm, desplomes, acero con pérdida de sección',T7); s.h=y+66; s.o[0]=S(round(y+68)).o[0]; s.fin('Fig11_proceso_e_indice')
f01(); f05(); f07a(); f11()
