"""Figura 3: las tres bases de datos, en el estilo «A degradado» (título + una línea) con una imagen real arriba de cada
una: foto de fachada (BD-1), grieta de cerca (BD-2) y las 441 huellas del vuelo UAV coloreadas por pendiente (BD-3,
sin coordenadas). 22-dic-2026. Todo local."""
import json
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
from matplotlib.collections import PolyCollection
from matplotlib import cm, colors

B = Path(r'E:\Projects\deep learning\SOCIS')
OUT = B / 'Paper/figuras/finales_22dic'
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
TONOS = ['#DCE7F2', '#8FB1D3', '#1F4E79']
PASOS = [('BD-1\nFachadas', '307 fotos anotadas'), ('BD-2\nPatologías', 'grietas, humedad, acero'),
         ('BD-3\nTerreno', 'ortofoto, MDS, MDT y suelo')]
foto1 = cv2.cvtColor(cv2.imread(str(B / 'Para_Colab/runs_local/elementos_var/predicciones_figuras/E022_DSC00761_foto.jpg')), cv2.COLOR_BGR2RGB)
foto2 = cv2.cvtColor(cv2.imread(str(B / '99_Archivo/Grietas_fase_anterior/prueba_campo_grietas/imagenes/G05_20260910_111713.jpg')), cv2.COLOR_BGR2RGB)
G = json.load(open(B / 'Data/de_5090_18dic/para_laptop_18dic/4_terreno/huellas_candidatas.geojson', encoding='utf-8'))


def recorte(a, asp):
    h, w = a.shape[:2]
    if w / h > asp: nw = int(h * asp); x0 = (w - nw) // 2; return a[:, x0:x0 + nw]
    nh = int(w / asp); y0 = (h - nh) // 2; return a[y0:y0 + nh]


fig, ax = plt.subplots(figsize=(165 / 25.4, 66 / 25.4)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(2, 66); ax.axis('off')
w, punta, y0, h = 166 / 3, 5, 12, 13
IW, IH = 44, 33
for i, (t, linea) in enumerate(PASOS):
    x = i * w
    pts = [(x, y0), (x + w - punta, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)]
    if i: pts.append((x + punta, y0 + h / 2))
    ax.add_patch(Polygon(pts, closed=True, fc=TONOS[i], ec='white', lw=2.4, zorder=1))
    ax.text(x + w / 2 + (punta / 2 if i else 0) - 1.5, y0 + h / 2, t, ha='center', va='center', fontsize=8, fontweight='bold',
            color='white' if i == 2 else AZ, linespacing=1.05)
    ax.text(x + w / 2, y0 - 6.5, linea, ha='center', va='center', fontsize=7.2, color=TXT)
    xi, yi = x + (w - IW) / 2, y0 + h + 6
    if i < 2:
        ax.imshow(recorte((foto1, foto2)[i], IW / IH), extent=(xi, xi + IW, yi, yi + IH), interpolation='lanczos', zorder=2)
    else:  # huellas por pendiente, en un recuadro del mismo tamaño
        polys, vals = [], []
        for f in G['features']:
            g = f['geometry']; cs = g['coordinates'][0] if g['type'] == 'Polygon' else g['coordinates'][0][0]
            p = f['properties'].get('pendiente_terreno_pct'); a = np.array(cs)[:, :2]; polys.append(np.c_[a[:, 1], -a[:, 0]]); vals.append(p if isinstance(p, (int, float)) else np.nan)
        allp = np.vstack(polys); mn, mx = allp.min(0), allp.max(0); esc = min(IW / (mx[0] - mn[0]), IH / (mx[1] - mn[1])) * 0.98
        off = np.array([xi + (IW - (mx[0] - mn[0]) * esc) / 2, yi + (IH - (mx[1] - mn[1]) * esc) / 2])
        cmap = colors.LinearSegmentedColormap.from_list('p', ['#DCE7F2', '#8FB1D3', '#1F4E79', '#0B2545'])
        norm = colors.Normalize(0, 60)
        fc = [cmap(norm(v)) if not np.isnan(v) else (0.85, 0.85, 0.85, 1) for v in vals]
        ax.add_collection(PolyCollection([(p - mn) * esc + off for p in polys], facecolors=fc, edgecolors='white', linewidths=0.15, zorder=2))
        ax.add_patch(Rectangle((xi, yi), IW, IH, fc='#F7F8FA', ec='none', zorder=1))
        # escala de color pequeña
        for k in range(30):
            ax.add_patch(Rectangle((xi + 12 + k * 0.6, yi - 3.2), 0.6, 1.4, fc=cmap(k / 30), ec='none', zorder=3))
        ax.text(xi + 11, yi - 2.5, 'pendiente 0 %', fontsize=5.8, color=GRIS, ha='right', va='center', zorder=3)
        ax.text(xi + 31, yi - 2.5, '≥ 60 %', fontsize=5.8, color=GRIS, ha='left', va='center', zorder=3)
    ax.add_patch(Rectangle((xi, yi), IW, IH, fc='none', ec='#9CA3AF', lw=0.4, zorder=4))

fig.savefig(OUT / 'Fig03_fuentes_datos.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig03_fuentes_datos.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
