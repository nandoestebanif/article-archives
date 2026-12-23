"""Figura 6: arquitectura del modelo A en el estilo elegido (chevrons «A degradado»). 22-dic-2026.
Usa una foto real del UAV (DJI_..._0202_V) y la predicción del modelo de la partición que NO la vio. Todo local."""
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyBboxPatch, Rectangle, FancyArrowPatch, Patch

OUT = Path(__file__).parent
PRED = Path(r'E:\Projects\deep learning\SOCIS\Para_Colab\runs_local\elementos_var\predicciones_figuras')
STEM = 'DJI_20260626103044_0202_V'
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
TONOS = ['#DCE7F2', '#C6D8EA', '#A9C3DE', '#7FA3CA', '#4F79A8', '#1F4E79']
PALETA = {1: '#F4A261', 2: '#E9C46A', 3: '#D62828', 4: '#3A86FF', 5: '#2A9D8F', 6: '#8338EC'}
NOMBRES = {1: 'muro', 2: 'muro ligero', 3: 'columna', 4: 'viga o banda', 5: 'ventana', 6: 'puerta'}

foto = cv2.cvtColor(cv2.imread(str(PRED / f'{STEM}_foto.jpg')), cv2.COLOR_BGR2RGB)
pred = cv2.imread(str(PRED / f'{STEM}_pred.png'), 0)
mezcla = (foto * 0.35).astype(np.uint8)
for c, hx in PALETA.items():
    rgb = np.array([int(hx[i:i + 2], 16) for i in (1, 3, 5)])
    mezcla[pred == c] = (0.25 * foto[pred == c] + 0.75 * rgb).astype(np.uint8)

N, W, PUNTA, Y0, H = 6, 27.5, 4, 30, 12
fig, ax = plt.subplots(figsize=(165 * MM, 76 * MM)); ax.set_xlim(-0.5, 166); ax.set_ylim(0, 76); ax.axis('off')
PASOS = [('Foto', 'Lado mayor 1024 px', ['recortes de 518 × 518']),
         ('Parches', '14 × 14 píxeles', ['37 × 37 parches', '+ posición']),
         ('Bloques 1–8', 'Congelados', ['rasgos generales', 'de DINOv2 Base']),
         ('Bloques 9–12', 'Se ajustan', ['tasa $1 \\times 10^{-5}$', '+ normalización']),
         ('Cabeza', 'Mapa de 768 canales', ['conv 3×3 → 256', 'conv 1×1 → 7']),
         ('Máscara', 'Subida bilineal', ['7 clases', 'por píxel'])]


def chevron(i):
    x = i * W; pts = [(x, Y0), (x + W - PUNTA, Y0), (x + W, Y0 + H / 2), (x + W - PUNTA, Y0 + H), (x, Y0 + H)]
    if i: pts.append((x + PUNTA, Y0 + H / 2))
    ax.add_patch(Polygon(pts, closed=True, fc=TONOS[i], ec='white', lw=2.2, zorder=1))
    return x


import os
SIN_FOTOS = os.environ.get('SIN_FOTOS') == '1'


def imagen(arr, x, y, w):
    h = w * arr.shape[0] / arr.shape[1]
    if SIN_FOTOS:
        ax.add_patch(Rectangle((x, y), w, h, fc='#E5E7EB', ec='#9CA3AF', lw=0.4, zorder=3))
        ax.text(x + w / 2, y + h / 2, 'foto\n(se pone local)', ha='center', va='center', fontsize=5, color=GRIS, zorder=4)
        return h
    ax.imshow(arr, extent=(x, x + w, y, y + h), zorder=3, interpolation='lanczos')
    ax.add_patch(Rectangle((x, y), w, h, fc='none', ec='#9CA3AF', lw=0.4, zorder=4))
    return h


def pila(x, y, n, c, etiqueta):
    for k in range(n):
        ax.add_patch(FancyBboxPatch((x + k * 1.6, y + k * 1.6), 16, 9, boxstyle='round,pad=0,rounding_size=0.8',
                                    fc=c, ec='white', lw=0.8, zorder=3 + k))
    ax.text(x + (n - 1) * 1.6 + 8, y + (n - 1) * 1.6 + 4.5, etiqueta, ha='center', va='center', fontsize=5.2,
            color='white', fontweight='bold', zorder=10)


for i, (t, sub, ls) in enumerate(PASOS):
    x = chevron(i); xc = x + W / 2 + (PUNTA / 2 if i else 0) - 1.5
    ax.text(xc, Y0 + H / 2, t, ha='center', va='center', fontsize=6.5 if len(t) > 9 else 7, fontweight='bold',
            color='white' if i >= 4 else AZ, zorder=3)
    ax.text(x + W / 2, Y0 - 4.2, sub, ha='center', va='center', fontsize=6.2, color=GRIS, style='italic')
    for k, l in enumerate(ls): ax.text(x + W / 2, Y0 - 8.2 - 3.9 * k, l, ha='center', va='center', fontsize=6.1, color=TXT)

# dibujos sobre cada paso
YI = Y0 + H + 4
imagen(foto, 2, YI, 22)
h2 = imagen(foto, W + 3, YI, 22)
for k in range(1, 8):
    ax.plot([W + 3 + 22 * k / 8] * 2, [YI, YI + h2], color='white', lw=0.5, zorder=5)
    ax.plot([W + 3, W + 25], [YI + h2 * k / 8] * 2, color='white', lw=0.5, zorder=5)
pila(2 * W + 4.5, YI + 1, 4, '#9DB6D3', 'congelados')
pila(3 * W + 5, YI + 1, 4, AZ, 'ajustados')
for k, (txt, c) in enumerate((('3×3', '#4F79A8'), ('1×1', AZ))):
    ax.add_patch(FancyBboxPatch((4 * W + 5 + k * 9.5, YI + 3), 7.5, 9, boxstyle='round,pad=0,rounding_size=0.8', fc=c, ec='none', zorder=3))
    ax.text(4 * W + 5 + k * 9.5 + 3.75, YI + 7.5, txt, ha='center', va='center', fontsize=5.8, color='white', fontweight='bold', zorder=4)
ax.add_patch(FancyArrowPatch((4 * W + 12.7, YI + 7.5), (4 * W + 14.3, YI + 7.5), arrowstyle='-|>', mutation_scale=5, color=GRIS, lw=0.6, zorder=4))
imagen(mezcla, 5 * W + 3, YI, 22)

# leyenda de clases
for k, (c, hx) in enumerate(PALETA.items()):
    xl = 5 * W - 47 + (k % 3) * 25 + 47 - 60 + 55 if False else 112 + (k % 3) * 18.3
    yl = 70.5 - (k // 3) * 3.6
for k, (c, hx) in enumerate(PALETA.items()):
    xl, yl = 108 + (k % 3) * 19.5, 72.5 - (k // 3) * 3.6
    ax.add_patch(Rectangle((xl, yl - 1.1), 2.2, 2.2, fc=hx, ec='none'))
    ax.text(xl + 3, yl, NOMBRES[c], fontsize=5.8, va='center', color=TXT)

# banda inferior: tres semillas y pérdida
ax.add_patch(FancyBboxPatch((0.5, 0.8), 164.5, 9.5, boxstyle='round,pad=0,rounding_size=1.2', fc='#F1F5F9', ec='none'))
ax.text(3, 7.3, '× 3 semillas', fontsize=6.6, fontweight='bold', color=AZ, va='center')
ax.text(22, 7.3, 'Se suman las probabilidades de la foto y de su espejo en los tres modelos entrenados.', fontsize=6.1, color=TXT, va='center')
ax.text(3, 3.4, 'Pérdida', fontsize=6.6, fontweight='bold', color=AZ, va='center')
ax.text(22, 3.4, 'Entropía cruzada ponderada (columna × 2; viga o banda × 2,5) + Dice, sin los píxeles 255.',
        fontsize=6.1, color=TXT, va='center')

SUF = '_sin_fotos' if SIN_FOTOS else ''
fig.savefig(OUT / f'fig6_arquitectura{SUF}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / f'fig6_arquitectura{SUF}.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
