"""O32/O11/O10: índice de la jornada, índice depurado (P4 sin Δh del terreno) y sin croquis (P3 y P8 de A a D). Escribe depurado.json."""
import json, re
from pathlib import Path
B=Path(r'E:\Projects\deep learning\SOCIS'); s=(Path(__file__).parent/'calculos.py').read_text(encoding='utf8').split("pr('== O10")[0]
exec(s.replace("import json, csv, math, numpy as np, io, sys","import json, csv, math, sys; import numpy as np"))
# P4 = D registrada con pendiente <= 50 %: solo pudo salir de Δh > 1 m (o de falta de cimiento con p > 30). Con Δh no observado, clases compatibles en suelo:
P4={'E04':'BCD','E06':'BCD','E13':'BCD',   # pendiente 17–20 %
    'E12':'CD',                            # 33 %
    'E07':'ABCD','E11':'ABCD',             # comparten huella: pendiente y desnivel sin validez para una de las dos
    'E05':'BD',                            # 16 %; el Δh = 1.0 m también venía del terreno
    'E01':'BCD','E16':'BCD'}               # contorno no guardado: no se puede comprobar; p <= 50 y > 50 siguen siendo posibles
nd=lambda a,b:cat(a) if cat(a)==cat(b) else f'No determinable ({cat(a)}–{cat(b)})'
R={}; C={}
for e,v in A2.items():
    lo,hi=v if isinstance(v,tuple) else (v,v); d=J['V20261217_'+ID[e]]['P']; l=lo
    if e in P4: l=lo-pts(4,d['4'])+min(pts(4,c) for c in P4[e]); hi+=pts(4,'D')-pts(4,d['4'])
    l2,h2=l,hi
    for p in (3,8):
        c=(P3.get(e) if p==3 and e in P3 else d.get(str(p))) or 'ABCD'
        l2-=min(pts(p,x) for x in c); h2+=pts(p,'D')-max(pts(p,x) for x in c)
    h0=v[1] if isinstance(v,tuple) else v; R[e]=dict(lo=lo,hi=h0,cl=nd(lo,h0),dlo=round(l,1),dhi=hi,dcl=nd(l,hi),slo=round(l2,1),shi=round(h2,1),scl=nd(l2,h2)); print(e,R[e])
for k in ('cl','dcl','scl'):
    from collections import Counter; print(k,Counter(r[k].split(' (')[0] for r in R.values()))
c2=lambda v:'baja' if v<20 else 'media' if v<40 else 'alta'; print('20/40 jornada', {e:(c2(r['lo']),c2(r['hi'])) for e,r in R.items() if c2(r['lo'])!=c2(r['hi']) or c2(r['lo'])!=r['cl']})
json.dump(R,open(Path(__file__).parent/'depurado.json','w'),indent=1)
