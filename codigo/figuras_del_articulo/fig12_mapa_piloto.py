"""Figura 12 (provisional, 22-dic): las 441 huellas del vuelo UAV en gris claro y las viviendas del piloto del 17-dic
coloreadas por clase. Sin coordenadas, sin ejes ni escala con números. Cuando llegue la ortofoto de la 5090 se pone
debajo. La vivienda evaluada dos veces (165451 = 171415) se dibuja una vez, con la clase del inspector que la completó.
Todo local."""
import json, csv, math
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, Circle
from matplotlib.collections import PolyCollection

B = Path(r'E:\Projects\deep learning\SOCIS')
D = B / 'Data/de_5090_18dic/para_laptop_18dic'
OUT = B / 'Paper/figuras/finales_22dic'
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
COL = {'ALTA': '#0B2545', 'MEDIA': '#5B87B6', 'BAJA': '#C6D8EA', 'INCOMPLETA': '#FFFFFF'}
NOM = {'ALTA': 'alta', 'MEDIA': 'media', 'BAJA': 'baja', 'INCOMPLETA': 'incompleta'}


def utm18s(lat, lon):
    """lat/lon WGS84 → UTM zona 18 sur (EPSG:32718), fórmulas estándar de Krüger (error < 1 m)."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2); lon0 = math.radians(-75)
    p, l = math.radians(lat), math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(p) ** 2); T = math.tan(p) ** 2; C = ep2 * math.cos(p) ** 2; A = math.cos(p) * (l - lon0)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * p - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * p)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * p) - (35 * e2 ** 3 / 3072) * math.sin(6 * p))
    x = k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000
    y = k0 * (M + N * math.tan(p) * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24 + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720))
    return x, y + 10000000


# huellas
G = json.load(open(D / '4_terreno/huellas_candidatas.geojson', encoding='utf-8'))
huellas = []
for f in G['features']:
    g = f['geometry']; cs = g['coordinates'][0] if g['type'] == 'Polygon' else g['coordinates'][0][0]; huellas.append(np.array(cs)[:, :2])
# viviendas del piloto: clase de la tabla; forma del servidor (polígono o punto) o del GPS de la ficha PDF
filas = [r for r in csv.DictReader(open(B / 'Data/Campo_17dic/evaluaciones_campo_17dic.csv', encoding='utf-8-sig'))
         if r['es_prueba'] == 'no' and r['id'] != 'V20261217_165451']   # 165451 = 171415 (misma vivienda)
viv = []
for r in filas:
    j = D / '3_campo/evaluaciones_app' / f"{r['id']}.json"
    if j.exists():
        pol = np.array(json.load(open(j, encoding='utf-8'))['poligono'])
    else:
        pol = np.array([utm18s(float(r['lat']), float(r['lon']))])
    viv.append((r['id'], r['clase'], pol))
print(len(viv), 'viviendas;', {c: sum(v[1] == c for v in viv) for c in COL})

todo = np.vstack(huellas + [v[2] for v in viv]); mn, mx = todo.min(0) - 8, todo.max(0) + 8
# girar 90° para aprovechar el ancho de la página (no hay norte ni coordenadas en la figura)
def rot(p): return np.c_[p[:, 1] - mn[1], mx[0] - p[:, 0]]
ancho, alto = mx[1] - mn[1], mx[0] - mn[0]
esc = 160 / ancho; H = alto * esc
fig, ax = plt.subplots(figsize=(165 / 25.4, (H + 14) / 25.4)); ax.set_xlim(-2.5, 162.5); ax.set_ylim(-12, H + 2); ax.axis('off'); ax.set_aspect('equal')
ax.add_collection(PolyCollection([rot(p) * esc for p in huellas], facecolors='#E5E7EB', edgecolors='#C7CBD1', linewidths=0.2, zorder=1))
for vid, clase, pol in viv:
    pr = rot(pol) * esc
    if len(pol) >= 3:
        ax.add_patch(Polygon(pr, closed=True, fc=COL[clase], ec=AZ, lw=0.7, zorder=3))
    else:
        ax.add_patch(Circle(pr[0], 1.6, fc=COL[clase], ec=AZ, lw=0.7, zorder=3))
# leyenda y escala gráfica sin números de coordenadas
ax.text(2, -7, 'Vulnerabilidad:', fontsize=6.8, va='center', color=TXT, fontweight='bold')
for k, c in enumerate([c for c in COL if any(v[1] == c for v in viv)]):
    x = 26 + k * 16.5
    ax.add_patch(Rectangle((x, -8.5), 3, 3, fc=COL[c], ec=AZ, lw=0.6)); ax.text(x + 4.2, -7, NOM[c], fontsize=6.8, va='center', color=TXT)
ax.add_patch(Circle((98.5, -7), 1.4, fc='white', ec=AZ, lw=0.6)); ax.text(101, -7, 'ubicación aproximada', fontsize=6.8, va='center', color=TXT)
ax.add_patch(Rectangle((134, -8.5), 3, 3, fc='#E5E7EB', ec='#C7CBD1', lw=0.4)); ax.text(138.2, -7, 'vivienda (UAV)', fontsize=6.8, va='center', color=TXT)
L = 50 * esc
ax.plot([160 - L, 160], [-2.5, -2.5], color=TXT, lw=1); ax.text(160 - L / 2, -1, '50 m', ha='center', fontsize=6.5, color=TXT)
fig.savefig(OUT / 'Fig12_piloto_huellas.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig12_piloto_huellas.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
