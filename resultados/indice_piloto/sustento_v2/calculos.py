"""Cálculos que sustentan la v64 (respuesta a la revisión). Solo lee; imprime y guarda calculos.txt."""
import json, csv, math, numpy as np, io, sys
from pathlib import Path
from collections import defaultdict
B=Path(r'E:\Projects\deep learning\SOCIS'); R=B/'_repo_limpio/resultados'; out=[]
def pr(*a): s=' '.join(map(str,a)); print(s); out.append(s)
K={1:[0,5,20,45],2:[0,5,25,45],3:[0,5,25,45],4:[0,5,25,45],5:[0,5,15,45],6:[0,5,25,45],7:[0,5,25,45],8:[0,5,25,45],9:[0,15,25,45],10:[0,0,25,45],11:[0,5,25,45]}
W={1:1,2:.25,3:1.5,4:.75,5:1,6:.5,7:1,8:.25,9:1,10:.25,11:1}
J=json.load(open(R/'indice_piloto/fichas_pdf_extraidas.json',encoding='utf8'))
A2=dict(E01=15.0,E02=22.2,E03=26.8,E04=(38.9,64.4),E05=(36.9,64.4),E06=54.6,E07=(48.7,81.7),E08=23.5,E09=(51,75),E10=13.4,E11=(48.4,89.2),E12=(39.9,68.6),E13=37.6,E14=(25.8,32.4),E15=13.7,E16=(54.9,72.5),E17=(17.0,34.6))
ID=dict(zip(A2,'155626 162638 164640 164558 172032 154857 174748 163258 172842 151508 165301 172242 174000 155439 165451 170621 172724'.split()))
P3={'E04':'ABCD','E05':'CD','E09':'ABCD','E11':'CD','E12':'CD','E16':'ABCD','E17':'ABCD'}   # rangos (α de las fichas; E16 y E17: no observado)
cat=lambda v:'baja' if v<15 else 'media' if v<35 else 'alta'
pts=lambda i,c:K[i]['ABCD'.index(c)]*W[i]/3.825
pr('== O10: P3 y P8 (y además P1) sin croquis = A a D')
for tag,ps in (('P3+P8',(3,8)),('P1+P3+P8',(1,3,8))):
    n=defaultdict(list)
    for e,v in A2.items():
        lo,hi=v if isinstance(v,tuple) else (v,v); d=J['V20261217_'+ID[e]]['P']; l2,h2=lo,hi
        for p in ps:
            c=P3.get(e) if p==3 and e in P3 else d.get(str(p))
            c=c or 'ABCD'; inc=str(p) not in d and not(p==3 and e in P3)
            l2-=min(pts(p,x) for x in c); h2+=pts(p,'D')-max(pts(p,x) for x in c)
        r=cat(l2) if cat(l2)==cat(h2) else f'{cat(l2)}–{cat(h2)}'; n[cat(lo)+'->'+r].append(e); pr(tag,e,cat(lo),f'{lo}-{hi}  => {l2:.1f}-{h2:.1f}',r,'(P sin clase única en ficha:',[p for p in ps if str(p) not in d],')')
    pr(tag,dict(n))
pr('== O09: E10, ejemplo (croquis modelo 6)')
M='Y,3.95,13,Sí;Y,2.99,13,Sí;Y,2.95,13,Sí;Y,3.95,13,Sí;Y,2.99,13,Sí;Y,2.95,13,Sí;X,2.66,13,Sí;X,2.63,13,Sí;X,2.66,13,Sí;X,1.63,13,No;X,1.65,13,No;Y,1.07,13,No'
m=[(a,float(b),float(c)/100,d) for a,b,c,d in (x.split(',') for x in M.split(';'))]
ax=sum(l*t for a,l,t,c in m if a=='X' and c=='Sí'); ay=sum(l*t for a,l,t,c in m if a=='Y' and c=='Sí'); am=sum(l*t for _,l,t,_ in m); at=52
mejor=[]
for N in (1,2,3):
  for h in range(200,351,5):
    for u,(a,b) in {'art':(51,51),'ind':(82,82),'NV':(51,92)}.items():
        def al(tk,todos=1):
            q=(am if todos else ax+ay)*h/100*1.8/at+.45; a0=ax/at; g=ay/ax; return a0*tk/(q*N)*math.sqrt(1+q*N/(1.5*a0*tk*(1+g)))/.4,q,a0,g
        x=al(.35*a)[0],al(.5*b)[0]; mejor.append((max(abs(x[0]-1.92),abs(x[1]-2.65)),N,h,u,x,al(.35*a)[1:],al(.35*a,0)[0]))
pr('Ax',round(ax,3),'Ay',round(ay,3),'Am',round(am,3)); [pr(z) for z in sorted(mejor,key=lambda z:z[0])[:4]]
P=J['V20261217_151508']['P']; pr('E10',{p:(P[str(p)],round(pts(p,P[str(p)]),2)) for p in K},'suma Iv',sum(K[p]['ABCD'.index(P[str(p)])]*W[p] for p in K), 'Ivn',sum(pts(p,P[str(p)]) for p in K))
pr('== O08: esfuerzo resistente GNDT frente a E.070 (MPa), muro de 3 m')
for vm in (.5,.8):
  for s in (.05,.1,.2,.3):
    tk=.5*vm; g=tk*math.sqrt(1+s/(1.5*tk)); g35=.35*vm*math.sqrt(1+s/(1.5*.35*vm)); pr("v'm",vm,'sigma',s,'GNDT',round(g,3),'GNDT 0.35',round(g35,3),'E.070 a=1',round(.5*vm+.23*s,3),f'({100*(g/(.5*vm+.23*s)-1):+.0f}%)','a=0.5',round(.25*vm+.23*s,3),f'({100*(g/(.25*vm+.23*s)-1):+.0f}%)', '0.35 vs a=.5',f'({100*(g35/(.25*vm+.23*s)-1):+.0f}%)')
pr('== O16: grietas sin originales compartidos, IC por imagen')
D=B/'Data/colab_grietas/comparacion_22dic'; c=json.load(open(D/'control.json')); fu=set(json.load(open(B/'Data/colab_grietas/revision_fuga/fuga.json'))); pr(list(c['tp_fp_fn']))
rng=np.random.default_rng(0)
for k,F in c['tp_fp_fn'].items():
    F=np.array(F)
    for q,msk in (('1582',[x[0]=='prueba' for x in c['lista']]),('sin compartidas',[x[0]=='prueba' and x[1] not in fu for x in c['lista']])):
        G=F[np.array(msk)]; idx=rng.integers(0,len(G),(2000,len(G))); 
        def met(t): tp,fp,fn=t.T; return np.stack([2*tp/(2*tp+fp+fn),tp/(tp+fp+fn),tp/(tp+fp),tp/(tp+fn)])
        S=np.array([G[i].sum(0) for i in idx]); b=met(S); a=met(G.sum(0)[None])[:,0]; pr(k,q,len(G),'Dice IoU P R',[(round(x,3),*np.round(np.percentile(y,[2.5,97.5]),3)) for x,y in zip(a,b)])
pr('== O24/O26: intervalos exactos (Clopper-Pearson)')
from math import comb
def cp(k,n):
    f=lambda p,j0,j1:sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(j0,j1+1))
    def bis(g):
        a,b=0,1
        for _ in range(60):
            q=(a+b)/2
            if g(q): a=q
            else: b=q
        return q
    return (0 if k==0 else bis(lambda p:f(p,k,n)<.025), 1 if k==n else bis(lambda p:f(p,0,k)>.025))
for k,n in ((6,6),(0,19),(4,11),(8,10),(9,10),(0,15),(26,47),(46,48),(1,52),(8,27)): pr(k,n,[round(100*x,1) for x in cp(k,n)])
pr('== O25: humedad, puntajes por foto'); H=R/'humedad/dinov2'
for s in ('s0_original','s1_original','s2_original'):
    f=list(csv.DictReader(open(H/s/'puntajes.csv',encoding='utf-8-sig'))); pr(s,len(f),list(f[0].items())[:6]); pr(open(H/s/'resultados.json').read().replace('\n',''))
pr('== O29: cota del 45%'); pr(158/352,158/441,(158+89)/441)
(Path(__file__).parent/'calculos.txt').write_text('\n'.join(out),encoding='utf8')
