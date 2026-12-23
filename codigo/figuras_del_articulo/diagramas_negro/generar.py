"""Figuras de arquitectura de los tres modelos elegidos (SVG editable). 10 unidades = 1 mm; ancho 165 mm. Letra mínima 6.5 pt."""
from pathlib import Path
import base64
A=Path(__file__).parent; OUT=A/'salida'; OUT.mkdir(exist_ok=True)
W=1650; INK='#000000'; GR='#E4E4E4'; GB='#8C8C8C'; TR='#1C1C1C'; MP='#A8A8A8'; OR='#000000'
T65,T7,T8=23,24.7,28.2
def tono(c,k):
    v=[int(c[i:i+2],16) for i in (1,3,5)]; v=[int(x+(255-x)*k) if k>0 else int(x*(1+k)) for x in v]; return '#%02X%02X%02X'%tuple(v)
class S:
    def __init__(s,h):
        s.h=h; s.o=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="165mm" height="{h/10}mm" viewBox="0 0 {W} {h}"><rect width="{W}" height="{h}" fill="#fff"/>']
    def a(s,x): s.o.append(x)
    def t(s,x,y,t,z=T65,b=0,an='middle',c=INK,i=0): s.a(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{an}" font-family="Times New Roman, Times, serif" font-size="{z}" fill="{c}"{" font-weight=\"bold\"" if b else ""}{" font-style=\"italic\"" if i else ""}>{t}</text>')
    def r(s,x,y,w,h,f='#fff',c=INK,sw=2,rx=3,d=''): s.a(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{f}" stroke="{c}" stroke-width="{sw}"{" stroke-dasharray=\""+d+"\"" if d else ""}/>')
    def l(s,P,c=INK,sw=2.6,fl=1,d=''):
        P=[list(p) for p in P]; (x1,y1),(x2,y2)=P[-2],P[-1]
        if fl:
            dx,dy=(x2>x1)-(x2<x1),(y2>y1)-(y2<y1); q=13; e=5.5
            s.a(f'<polygon points="{x2:.1f},{y2:.1f} {x2-dx*q-dy*e:.1f},{y2-dy*q-dx*e:.1f} {x2-dx*q+dy*e:.1f},{y2-dy*q+dx*e:.1f}" fill="{c}"/>'); P[-1]=[x2-dx*q*.8,y2-dy*q*.8]
        s.a('<polyline points="'+' '.join(f'{x:.1f},{y:.1f}' for x,y in P)+f'" fill="none" stroke="{c}" stroke-width="{sw}"{" stroke-dasharray=\""+d+"\"" if d else ""}/>')
    def b3(s,cx,cy,h,w,f=MP):
        """Mapa de características centrado en (cx,cy): h = resolución, w = canales. Devuelve (izq, der)."""
        d=h*.30; x=cx-(w+d)/2; y=cy-(h-d)/2; k=tono(f,-.55)
        s.a(f'<g stroke="{k}" stroke-width="1.6" stroke-linejoin="round"><polygon points="{x:.1f},{y:.1f} {x+d:.1f},{y-d:.1f} {x+w+d:.1f},{y-d:.1f} {x+w:.1f},{y:.1f}" fill="{tono(f,.45)}"/><polygon points="{x+w:.1f},{y:.1f} {x+w+d:.1f},{y-d:.1f} {x+w+d:.1f},{y+h-d:.1f} {x+w:.1f},{y+h:.1f}" fill="{tono(f,-.18)}"/><rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h:.1f}" fill="{f}"/></g>'); return x,x+w+d*.75
    def op(s,cx,cy,h=84,f=TR,w=17): s.r(cx-w/2,cy-h/2,w,h,f,tono(f,-.4) if f!='#fff' else INK,1.6,2)
    def im(s,x,y,l,n,g):
        q=base64.b64encode((A/'img'/n).read_bytes()).decode(); s.a(f'<g id="{g}"><image x="{x}" y="{y}" width="{l}" height="{l}" xlink:href="data:image/jpeg;base64,{q}"/></g>'); s.r(x,y,l,l,'none',INK,1.8,0)
    def g(s,x,y,w,h,t): s.r(x,y,w,h,'none',GB,1.8,8,'9 6'); s.t(x+4,y-11,t,T8,1,'start')
    def lam(s,x,y,w,h,n,f,e=None,cand=0):
        d=9; k=e or tono(f,-.4); sw=4 if e else 1.6
        s.a(f'<g stroke="{k}" stroke-width="{sw}" stroke-linejoin="round"><polygon points="{x},{y} {x+d},{y-d} {x+w+d},{y-d} {x+w},{y}" fill="{tono(f,.4)}"/><polygon points="{x+w},{y} {x+w+d},{y-d} {x+w+d},{y+h-d} {x+w},{y+h}" fill="{tono(f,-.15)}"/><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{f}"/></g>')
        s.t(x+w/2,y+h/2+8,str(n),T65,1,c='#fff' if f==TR else INK)
    def cand(s,x,y,k=1): s.a(f'<g transform="translate({x},{y}) scale({k})"><path d="M-6,-3 v-6 a6,6 0 0 1 12,0 v6" fill="none" stroke="#333333" stroke-width="3"/><rect x="-10" y="-3" width="20" height="15" rx="2" fill="#333333"/></g>')
    def ley(s,y,L):
        an={'c':26}; tot=sum(26+10+len(t)*9.7+38 for _,t in L)-38; x=(W-tot)/2
        for c,t in L:
            if c=='salto': s.l([(x-4,y-7),(x+26,y-7)],OR,3.4,0,'9 5')
            else: s.r(x,y-17,26,19,c,tono(c,-.4) if c!='#fff' else INK,1.6,2)
            s.t(x+36,y,t,T65,an='start'); x+=26+10+len(t)*9.7+38
    def fin(s,n): (OUT/f'{n}.svg').write_text('\n'.join(s.o+['</svg>']),encoding='utf8')

def fig1():
    s=S(745); cy=178
    s.t(105,66,'Foto',T8,1); s.im(20,cy-85,170,'elem_foto.jpg','entrada'); s.t(105,cy+112,'3 × 518 × 518')
    s.g(222,55,690,250,'Codificador DINOv2 Base (ViT-B/14)')
    s.l([(190,cy),(248,cy)])
    s.r(248,cy-52,108,104,GR,GB,1.8,3)
    for i in range(1,5): s.a(f'<path d="M{248+i*21.6:.1f},{cy-52} v104 M248,{cy-52+i*20.8:.1f} h108" stroke="{GB}" stroke-width="1.3"/>')
    s.t(302,cy+80,'Parches 14 × 14'); s.t(302,cy+106,'+ posición')
    s.l([(356,cy),(392,cy)])
    X=lambda i:394+i*41.5+(10 if i>7 else 0)
    for i in range(12): s.lam(X(i),cy-58,29,116,i+1,GR if i<8 else TR)
    s.a(f'<path d="M{X(4)},{cy+58} L20,370 M{X(4)+29},{cy+58} L790,370" stroke="{GB}" stroke-width="1.5" stroke-dasharray="7 5" fill="none"/>')
    s.a(f'<path d="M{X(0)},{cy+68} v8 H{X(7)+36} v-8 M{X(8)},{cy+68} v8 H{X(11)+36} v-8" fill="none" stroke="{INK}" stroke-width="1.6"/>')
    m=(X(0)+X(7)+36)/2; s.r(m-112,cy+80,224,32,'#fff','#fff',0,0); s.cand(m-98,cy+95); s.t(m+14,cy+103,'bloques congelados'); s.t((X(8)+X(11)+36)/2,cy+103,'se ajustan')
    # cabeza
    s.g(938,55,512,250,'Cabeza'); s.l([(X(11)+38,cy),(953,cy)])
    a=s.b3(1000,cy,82,46); s.t(1000,cy+80,'768'); s.t(1000,cy+104,'37 × 37')
    s.op(1093,cy); s.t(1093,cy-84,'Conv 3 × 3'); s.t(1093,cy-58,'BN, ReLU'); s.l([(a[1],cy),(1084,cy)])
    b=s.b3(1175,cy,82,24); s.t(1175,cy+80,'256'); s.t(1175,cy+104,'37 × 37'); s.l([(1102,cy),(b[0],cy)])
    s.op(1262,cy); s.t(1262,cy-58,'Conv 1 × 1'); s.l([(b[1],cy),(1253,cy)])
    c=s.b3(1320,cy,82,7); s.t(1320,cy+80,'7'); s.t(1320,cy+104,'37 × 37'); s.l([(1271,cy),(c[0],cy)])
    s.op(1402,cy,f='#fff'); s.t(1390,cy-84,'Ampliación'); s.t(1390,cy-58,'+ softmax'); s.l([(c[1],cy),(1393,cy)])
    s.l([(1411,cy),(1462,cy)]); s.t(1547,66,'Máscara',T8,1); s.im(1462,cy-85,170,'elem_masc.jpg','salida'); s.t(1547,cy+112,'7 clases por píxel')
    # detalle del bloque
    y=468
    s.r(20,370,770,205,'#fff',GB,1.8,8); s.t(38,402,'Interior de un bloque',T8,1,'start')
    cj=[(100,96,'LayerNorm'),(262,150,'Atención de'),(505,96,'LayerNorm'),(630,84,'MLP')]
    for x,w,t in cj:
        s.r(x-w/2,y-31,w,62)
        if 'Layer' in t: s.t(x,y-4,'Layer'); s.t(x,y+20,'Norm')
        elif 'At' in t: s.t(x,y-4,t); s.t(x,y+20,'12 cabezas')
        else: s.t(x,y+8,t)
    for x in (394,728): s.a(f'<circle cx="{x}" cy="{y}" r="15" fill="#fff" stroke="{INK}" stroke-width="2.2"/><path d="M{x-9},{y} h18 M{x},{y-9} v18" stroke="{INK}" stroke-width="2.2"/>')
    s.l([(26,y),(52,y)]); s.l([(148,y),(187,y)]); s.l([(337,y),(379,y)]); s.l([(409,y),(457,y)]); s.l([(553,y),(588,y)]); s.l([(672,y),(713,y)]); s.l([(743,y),(784,y)])
    s.l([(37,y),(37,y+58),(394,y+58),(394,y+15)]); s.l([(430,y),(430,y+58),(728,y+58),(728,y+15)])
    s.t(215,y+84,'conexión residual',i=1); s.t(580,y+84,'conexión residual',i=1)
    # inferencia
    s.r(815,370,817,205,'#fff',GB,1.8,8); s.t(833,402,'Inferencia',T8,1,'start')
    s.im(840,y-42,84,'elem_foto.jpg','foto_original'); s.a(f'<g transform="translate({840+84+94},0) scale(-1,1)">'); s.im(0,y-42,84,'elem_foto.jpg','foto_espejo'); s.a('</g>')
    s.t(929,y+72,'foto y espejo'); s.l([(1024,y),(1072,y)])
    for j in (2,1,0): s.r(1074+j*13,y-26-j*13,112,62,'#fff' if j else TR,TR,2.2,3)
    s.t(1130,y+13,'Modelo A',T65,1,c='#fff'); s.t(1143,y+72,'3 semillas'); s.l([(1213,y),(1258,y)])
    for j in range(5,-1,-1): s.r(1260+j*8,y-22-j*6,58,58,MP,tono(MP,-.55),1.5,0)
    s.t(1309,y+72,'suma de 6 mapas'); s.t(1309,y+96,'de probabilidad'); 
    s.im(1520-42,y-42,84,'elem_masc.jpg','salida_inferencia'); s.l([(1362,y),(1476,y)]); s.t(1520,y+72,'clase de mayor'); s.t(1520,y+96,'suma en cada píxel')
    s.ley(640,[(GR,'pesos congelados'),(TR,'pesos que se entrenan'),(MP,'mapa de características (canales, alto × ancho)'),('#fff','operación sin pesos')])
    # colores de clases
    C=[('#F2A65A','muro'),('#E3C94B','muro ligero'),('#C62828','columna'),('#3B6FE0','viga o banda'),('#1E8E6E','ventana'),('#8E5BB5','puerta'),('#2B2B2B','fondo')]
    s.ley(695,C); s.fin('Arq1_modeloA_elementos')

def fig2():
    s=S(800); cy=205
    s.t(98,86,'Foto',T8,1); s.im(20,cy-78,156,'gri_foto.jpg','entrada'); s.t(98,cy+105,'3 × 512 × 512')
    s.g(202,60,646,310,'Codificador EfficientNet-B3')
    E=[('E1','40','256 × 256',132,14),('E2','32','128 × 128',110,12),('E3','48','64 × 64',90,16),('E4','136','32 × 32',64,26),('E5','384','32 × 32',64,46)]; P=[]
    for i,(n,c,r,h,w) in enumerate(E):
        x=270+i*127; P.append((x,)+s.b3(x,cy,h,w)); s.t(x,cy-98,n,T7,1); s.t(x,cy+105,c); s.t(x,cy+129,r)
    s.l([(176,cy),(P[0][1],cy)])
    for a,b in zip(P,P[1:]): s.l([(a[2],cy),(b[1],cy)])
    # ASPP
    s.g(876,60,756,310,'ASPP: contexto a varias escalas'); s.l([(P[4][2],cy),(912,cy)],fl=0)
    R=[('Conv 1 × 1',0),('Conv sep. 3 × 3, d = 12',5),('Conv sep. 3 × 3, d = 24',9),('Conv sep. 3 × 3, d = 36',13),('Promedio global + Conv 1 × 1',-1)]
    for i,(t,d) in enumerate(R):
        y=95+i*55; s.r(938,y-23,330,46,TR,tono(TR,-.4),1.6,3); s.l([(912,y),(938,y)]); s.l([(1268,y),(1298,y)],fl=0)
        s.t(990 if d>=0 else 953,y+8,t,T65,an='start',c='#fff')
        if d>=0:
            if d==0: s.a(f'<circle cx="963" cy="{y}" r="3" fill="#fff"/>')
            for a in range(3):
                for b in range(3):
                    if d: s.a(f'<circle cx="{963+(a-1)*d}" cy="{y+(b-1)*d}" r="2.7" fill="#fff"/>')
    s.l([(912,95),(912,315)],fl=0); s.l([(1298,95),(1298,315)],fl=0)
    q=s.b3(1360,cy,64,70); s.l([(1298,cy),(q[0],cy)]); s.t(1352,cy-88,'concatenar'); s.t(1360,cy+105,'1280'); s.t(1360,cy+129,'32 × 32')
    s.op(1462,cy,84); s.op(1486,cy,84); s.t(1482,cy-88,'Conv 1 × 1'); s.t(1482,cy-62,'y sep. 3 × 3'); s.l([(q[1],cy),(1453,cy)])
    q=s.b3(1573,cy,64,36); s.l([(1495,cy),(q[0],cy)]); s.t(1573,cy+105,'256'); s.t(1573,cy+129,'32 × 32')
    # decodificador
    yd=590; s.g(202,455,1204,256,'Decodificador')
    s.l([(1573,345),(1573,412),(700,412),(700,yd-68)]); s.r(1050,390,210,44,'#fff',INK,2,3); s.t(1155,419,'Ampliación × 4')
    s.t(712,490,'256, 128 × 128',an='start')
    s.l([(P[1][0],345),(P[1][0],yd),(462,yd)],OR,3.4,d='12 7'); s.t(P[1][0]-14,yd-34,'conexión de',an='end',c=OR,i=1); s.t(P[1][0]-14,yd-8,'salto desde E2',an='end',c=OR,i=1)
    s.op(471,yd); s.t(471,yd-58,'Conv 1 × 1')
    q=s.b3(560,yd,100,14); s.l([(480,yd),(q[0],yd)]); s.t(560,yd+87,'48'); s.t(560,yd+112,'128 × 128')
    p=s.b3(705,yd,100,44); s.l([(q[1],yd),(p[0],yd)]); s.t(705,yd+87,'concatenar: 304'); s.t(705,yd+112,'128 × 128')
    s.op(828,yd); s.t(828,yd-58,'Conv sep. 3 × 3'); s.l([(p[1],yd),(819,yd)])
    q=s.b3(935,yd,100,34); s.l([(837,yd),(q[0],yd)]); s.t(935,yd+87,'256'); s.t(935,yd+112,'128 × 128')
    s.op(1048,yd); s.t(1048,yd-58,'Conv 1 × 1'); s.l([(q[1],yd),(1039,yd)])
    q=s.b3(1140,yd,100,5); s.l([(1057,yd),(q[0],yd)]); s.t(1140,yd+87,'1'); s.t(1140,yd+112,'128 × 128')
    s.op(1298,yd,f='#fff'); s.t(1298,yd-84,'Ampliación × 4'); s.t(1298,yd-58,'+ sigmoide'); s.l([(q[1],yd),(1289,yd)])
    s.l([(1307,yd),(1456,yd)]); s.t(1534,yd-96,'Máscara',T8,1); s.im(1456,yd-78,156,'gri_masc.jpg','salida'); s.t(1534,yd+105,'1 × 512 × 512')
    s.ley(764,[(TR,'pesos que se entrenan'),(MP,'mapa de características (canales, alto × ancho)'),('#fff','operación sin pesos'),('salto','conexión de salto')]); s.fin('Arq2_deeplabv3plus_grietas')

def fig3():
    s=S(905); cy=165
    s.t(150,56,'Fotos',T8,1); s.im(20,cy-62,124,'hum_foto.jpg','entrada_humedad'); s.im(156,cy-62,124,'ace_foto.jpg','entrada_acero'); s.t(82,cy+90,'humedad'); s.t(218,cy+90,'acero expuesto'); s.t(150,cy+116,'3 × 518 × 518')
    s.g(318,50,1314,245,'Codificador DINOv2 Base (ViT-B/14), congelado'); s.l([(280,cy),(345,cy)])
    s.r(345,cy-52,108,104,GR,GB,1.8,3)
    for i in range(1,5): s.a(f'<path d="M{345+i*21.6:.1f},{cy-52} v104 M345,{cy-52+i*20.8:.1f} h108" stroke="{GB}" stroke-width="1.3"/>')
    s.t(399,cy+80,'Parches 14 × 14'); s.t(399,cy+106,'+ posición'); s.l([(453,cy),(500,cy)]); s.cand(925,32,1.05)
    X=lambda i:502+i*92
    for i in range(12):
        s.lam(X(i),cy-58,36,116,i+1,GR,OR if i%3==2 else None)
        if i<11: s.l([(X(i)+46,cy),(X(i+1)-1,cy)],sw=2)
    # proyecciones
    s.g(318,372,1314,196,'Cabeza'); yp=465
    for i in (2,5,8,11):
        x=X(i)+18; s.l([(x,cy+60),(x,yp-32)],OR,3.4,d='12 7'); s.r(x-78,yp-32,156,40,TR,tono(TR,-.4),1.6,3); s.t(x,yp-5,'Conv 1 × 1',c='#fff'); s.t(x-14,340,'768, 37 × 37',an='end')
        s.t(x-88,yp-5,'BN, ReLU',an='end'); s.l([(x,yp+8),(x,yp+30)],sw=2.2); d=s.b3(x-12,yp+58,46,13); s.t(x-40,yp+68,'128, 37 × 37',an='end'); s.l([(x-14,yp+82),(x-14,598)],fl=0)
    yd=700; s.l([(X(11)+4,598),(92,598),(92,yd-62)])
    M=[(92,'concatenar: 512','37 × 37',84,54),(290,'256','37 × 37',84,36),(478,'256','74 × 74',104,36),(690,'128','74 × 74',104,22),(870,'128','148 × 148',116,22),(1060,'2','148 × 148',116,6)]; q=[]
    for x,c,r,h,w in M: q.append(s.b3(x,yd,h,w)); s.t(x,yd+97,c); s.t(x,yd+121,r)
    def paso(i,x,T,f=TR,k=0):
        s.op(x,yd,f=f); s.l([(q[i][1],yd),(x-9,yd)]); s.l([(x+9,yd),(q[i+1][0],yd)])
        for j,t in enumerate(reversed(T)): s.t(x,yd-54-j*25,t)
    paso(0,190,['Conv 3 × 3']); s.t(190,yd+66,'BN, ReLU'); paso(1,384,['× 2'],'#fff'); paso(2,590,['Conv 3 × 3']); s.t(590,yd+66,'BN, ReLU'); paso(3,782,['× 2'],'#fff'); paso(4,975,['Conv 1 × 1'])
    s.op(1165,yd,f='#fff'); s.t(1165,yd-79,'Ampliación'); s.t(1165,yd-54,'+ softmax'); s.l([(q[5][1],yd),(1156,yd)]); s.l([(1174,yd),(1240,yd)])
    s.t(1368,624,'Máscaras',T8,1); s.im(1240,yd-62,124,'hum_masc.jpg','salida_humedad'); s.im(1372,yd-62,124,'ace_masc.jpg','salida_acero'); s.t(1302,yd+90,'humedad'); s.t(1434,yd+90,'acero expuesto'); s.t(1368,yd+116,'2 × 512 × 512')
    s.t(1507,yd-20,'Se entrena',an='start'); s.t(1507,yd+5,'por separado',an='start'); s.t(1507,yd+30,'para cada una',an='start')
    s.ley(872,[(GR,'pesos congelados'),(TR,'pesos que se entrenan'),(MP,'mapa de características (canales, alto × ancho)'),('#fff','operación sin pesos'),('salto','salidas extraídas')]); s.fin('Arq3_dinov2_humedad_acero')
if __name__=="__main__": fig1(); fig2(); fig3()
