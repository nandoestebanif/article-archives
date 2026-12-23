"""Figura 13: aciertos y errores típicos del modelo A (cada foto predicha por el modelo que NO la vio). 22-dic-2026.
Estilo del artículo: Arial, azul #1F4E79, poco texto. La persona de la última foto se difumina. Todo local."""
import csv
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch

P = Path(r'E:\Projects\deep learning\SOCIS\Para_Colab\runs_local\elementos_var\predicciones_figuras')
OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
PAL = {1: '#F4A261', 2: '#E9C46A', 3: '#D62828', 4: '#3A86FF', 5: '#2A9D8F', 6: '#8338EC'}
NOM = {1: 'muro', 2: 'muro ligero', 3: 'columna', 4: 'viga o banda', 5: 'ventana', 6: 'puerta'}
FILAS = [('DJI_20260626095235_0109_V', '', 'Acierto', None),
         ('E022_DSC00761', '', 'Acierto', None),
         ('DJI_20260910104254_0001_V', '', 'Error: viga y casa del fondo', None),
         ('20260910_112936', '', 'Error: fachada pintada', None)]
MET = {r['stem']: r for r in csv.DictReader(open(P / 'por_foto.csv', encoding='utf-8'))}


def color(m, foto):
    o = (foto * 0.35).astype(np.uint8)
    for c, hx in PAL.items():
        rgb = np.array([int(hx[k:k + 2], 16) for k in (1, 3, 5)]); o[m == c] = (0.25 * foto[m == c] + 0.75 * rgb).astype(np.uint8)
    o[m == 255] = (209, 213, 219)
    return o


def recorte(a, asp):
    h, w = a.shape[:2]
    if w / h > asp: nw = int(h * asp); x0 = (w - nw) // 2; return a[:, x0:x0 + nw]
    nh = int(w / asp); y0 = (h - nh) // 2; return a[y0:y0 + nh]


ANCHO, ALTO, GAP, X0 = 52.5, 35, 2.5, 0
alto_fig = 8 + len(FILAS) * (ALTO + 6) + 8
fig, ax = plt.subplots(figsize=(165 * MM, alto_fig * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, alto_fig); ax.axis('off')
for j, t in enumerate(('Foto', 'Referencia', 'Predicción del modelo A')):
    ax.text(X0 + j * (ANCHO + GAP) + ANCHO / 2, alto_fig - 3.5, t, ha='center', va='center', fontsize=8, fontweight='bold', color=AZ)
asp = ANCHO / ALTO
for i, (s, fuente, que, borrar) in enumerate(FILAS):
    foto = cv2.cvtColor(cv2.imread(str(P / f'{s}_foto.jpg')), cv2.COLOR_BGR2RGB)
    if borrar:
        h, w = foto.shape[:2]; x0, x1, y0, y1 = int(borrar[0] * w), int(borrar[1] * w), int(borrar[2] * h), int(borrar[3] * h)
        foto[y0:y1, x0:x1] = cv2.GaussianBlur(foto[y0:y1, x0:x1], (0, 0), 25)
    ref = cv2.imread(str(P / f'{s}_ref.png'), 0); pred = cv2.imread(str(P / f'{s}_pred.png'), 0)
    y = alto_fig - 8 - (i + 1) * (ALTO + 6) + 6
    for j, im in enumerate((foto, color(ref, foto), color(pred, foto))):
        x = X0 + j * (ANCHO + GAP)
        ax.imshow(recorte(im, asp), extent=(x, x + ANCHO, y, y + ALTO), interpolation='lanczos', zorder=1)
        ax.add_patch(Rectangle((x, y), ANCHO, ALTO, fc='none', ec='#9CA3AF', lw=0.4, zorder=2))
    error = que.startswith('Error')
    ax.add_patch(FancyBboxPatch((X0 + 1.2, y + ALTO - 5.2), 2 + 1.45 * len(que) * 1.1, 4,
                                boxstyle='round,pad=0,rounding_size=0.8', fc='white' if not error else '#FDECEC', ec='none', alpha=0.92, zorder=3))
    ax.text(X0 + 2.2, y + ALTO - 3.2, que, fontsize=6.6, fontweight='bold', va='center',
            color='#B42318' if error else AZ, zorder=4)
    m = MET[s]
    txt_m = f'IoU columna {float(m["iou_columna"]):.2f}' + ('' if m['iou_viga'] == 'nan' else f' · viga {float(m["iou_viga"]):.2f}')
    ax.text(X0 + 2 * (ANCHO + GAP) + ANCHO / 2, y - 2.6, txt_m.replace('.', ','),
            ha='center', va='center', fontsize=6.6, color=TXT)
# leyenda
items = list(NOM.items()) + [(255, 'no se evalúa')]
for k, (c, t) in enumerate(items):
    x = 3 + k * 23
    ax.add_patch(Rectangle((x, 2), 2.6, 2.6, fc=PAL.get(c, '#D1D5DB'), ec='none'))
    ax.text(x + 3.4, 3.3, t, fontsize=6.6, va='center', color=TXT)
fig.savefig(OUT / 'Fig13_segmentacion_ejemplos.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig13_segmentacion_ejemplos.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
