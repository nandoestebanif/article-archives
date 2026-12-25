"""O11: ¿el Δh de P4 vino del desnivel del terreno que la app precargaba? Cruza cada evaluación con su huella."""
import json, numpy as np
from pathlib import Path
import cv2
B=Path(r'E:\Projects\deep learning\SOCIS'); D=B/'Data/de_5090_18dic/para_laptop_18dic'
H=json.load(open(D/'4_terreno/huellas_candidatas.geojson',encoding='utf8'))['features']
J=json.load(open(B/'_repo_limpio/resultados/indice_piloto/fichas_pdf_extraidas.json',encoding='utf8'))
ID=dict(zip([f'E{i:02d}' for i in range(1,18)],'155626 162638 164640 164558 172032 154857 174748 163258 172842 151508 165301 172242 174000 155439 165451 170621 172724'.split()))
IV=dict(E01=(15.0,15.0),E02=(22.2,22.2),E03=(26.8,26.8),E04=(38.9,64.4),E05=(36.9,64.4),E06=(54.6,54.6),E07=(48.7,81.7),E08=(23.5,23.5),E09=(51,75),E10=(13.4,13.4),E11=(48.4,89.2),E12=(39.9,68.6),E13=(37.6,37.6),E14=(25.8,32.4),E15=(13.7,13.7),E16=(54.9,72.5),E17=(17.0,34.6))
K=dict(A=0,B=5,C=25,D=45); cat=lambda v:'baja' if v<15 else 'media' if v<35 else 'alta'
def ras(p,o): m=np.zeros((1200,1200),np.uint8); cv2.fillPoly(m,[np.round((np.array(p)-o)*10).astype(int)],1); return m
for e,i in ID.items():
    f=D/f'5_casas_17dic/V20261217_{i}/evaluacion.json'; pol=json.load(open(f,encoding='utf8')).get('poligono') if f.exists() else None
    p4=J['V20261217_'+i]['P'].get('4'); r=None
    if pol:
        P=np.array(pol); o=P.min(0)-30; a=ras(P,o); best=(0,None)
        for h in H:
            q=np.array(h['geometry']['coordinates'][0] if h['geometry']['type']=='Polygon' else h['geometry']['coordinates'][0][0])[:,:2]
            if abs(q.mean(0)-P.mean(0)).max()>25: continue
            b=ras(q,o); u=(a&b).sum()/max(1,(a|b).sum())
            if u>best[0]: best=(u,h['properties'])
        r=best
    x=''
    if r and r[1]:
        pr=r[1]; p,dh=pr.get('pendiente_terreno_pct'),pr.get('desnivel_m'); x=f"IoU {r[0]:.2f} huella {pr['id']} pendiente {p} desnivel {dh}"
        if p4=='D' and p is not None and p<=50:
            lo,hi=IV[e]
            for c in 'BC': x+=f" | si P4={c}: {lo-(45-K[c])*.75/3.825:.1f}-{hi-(45-K[c])*.75/3.825:.1f} {cat(lo-(45-K[c])*.75/3.825)}/{cat(hi-(45-K[c])*.75/3.825)}"
    print(e,i,'P4',p4,IV[e],x or 'sin contorno')
