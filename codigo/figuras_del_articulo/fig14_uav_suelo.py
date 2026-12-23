"""Figura 14: la misma vivienda vista desde el UAV y desde el suelo, con la predicción del modelo A en cada vista
(cada foto predicha por el modelo de la partición que NO la vio). Comparación cualitativa. 22-dic-2026. Todo local."""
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
PARES = [('Vivienda 1', 'DJI_20260910095120_0003_V', 'E004_DSC00684'),
         ('Vivienda 2', 'DJI_20260910101616_0055_V', 'E011_DSC00717')]


def color(m, foto):
    o = (foto * 0.35).astype(np.uint8)
    for c, hx in PAL.items():
        rgb = np.array([int(hx[k:k + 2], 16) for k in (1, 3, 5)]); o[m == c] = (0.25 * foto[m == c] + 0.75 * rgb).astype(np.uint8)
    return o


def recorte(a, asp):
    h, w = a.shape[:2]
    if w / h > asp: nw = int(h * asp); x0 = (w - nw) // 2; return a[:, x0:x0 + nw]
    nh = int(w / asp); y0 = (h - nh) // 2; return a[y0:y0 + nh]


W, H, G, GG = 39.5, 29.6, 1.5, 4.5        # ancho y alto de cada panel, separación y separación UAV|suelo
alto = 9 + len(PARES) * (H + 4) + 7
fig, ax = plt.subplots(figsize=(165 * MM, alto * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, alto); ax.axis('off')
xs = [0, W + G, 2 * W + G + GG, 3 * W + 2 * G + GG]
ax.text((xs[0] + xs[1] + W) / 2, alto - 3, 'UAV', ha='center', va='center', fontsize=8.5, fontweight='bold', color=AZ)
ax.text((xs[2] + xs[3] + W) / 2, alto - 3, 'Suelo', ha='center', va='center', fontsize=8.5, fontweight='bold', color=AZ)
for j, t in enumerate(('foto', 'predicción', 'foto', 'predicción')):
    ax.text(xs[j] + W / 2, alto - 7, t, ha='center', va='center', fontsize=7, color=GRIS, style='italic')
ax.plot([xs[2] - GG / 2] * 2, [6, alto - 1.5], color='#D1D5DB', lw=0.6)
for i, (nombre, dron, suelo) in enumerate(PARES):
    y = alto - 9 - (i + 1) * (H + 4) + 2
    for k, s in enumerate((dron, suelo)):
        foto = cv2.cvtColor(cv2.imread(str(P / f'{s}_foto.jpg')), cv2.COLOR_BGR2RGB)
        pred = cv2.imread(str(P / f'{s}_pred.png'), 0)
        for j, im in enumerate((foto, color(pred, foto))):
            x = xs[2 * k + j]
            ax.imshow(recorte(im, W / H), extent=(x, x + W, y, y + H), interpolation='lanczos', zorder=1)
            ax.add_patch(Rectangle((x, y), W, H, fc='none', ec='#9CA3AF', lw=0.4, zorder=2))
    ax.add_patch(FancyBboxPatch((1.2, y + H - 5), 17, 3.8, boxstyle='round,pad=0,rounding_size=0.8', fc='white', ec='none', alpha=0.92, zorder=3))
    ax.text(2.2, y + H - 3.1, nombre, fontsize=6.8, fontweight='bold', color=AZ, va='center', zorder=4)
for k, (c, t) in enumerate(NOM.items()):
    x = 3 + k * 27
    ax.add_patch(Rectangle((x, 1.4), 2.6, 2.6, fc=PAL[c], ec='none'))
    ax.text(x + 3.4, 2.7, t, fontsize=6.6, va='center', color=TXT)
fig.savefig(OUT / 'Fig14_uav_vs_suelo.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig14_uav_vs_suelo.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
