"""Figura nueva: cómo se calcula el índice (fuentes → clase A–D por parámetro → Iv con rango → resultado + alertas).
Estilo «A degradado», poco texto. 22-dic-2026. Sin fotos."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, FancyArrowPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'


def icono(ax, nombre, x, y, s):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(AZ)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(AZ + '55')
    for li in ax.lines[nl:]: li.set_color(AZ)


def caja(ax, x, y, w, h, fc, titulo, linea, color_t=AZ, color_l=TXT, tam=7.5, dx=0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1.3', fc=fc, ec='none', zorder=1))
    x = x + dx
    if linea:
        ax.text(x + w / 2, y + h * 0.62, titulo, ha='center', va='center', fontsize=tam, fontweight='bold', color=color_t, zorder=3)
        ax.text(x + w / 2, y + h * 0.3, linea, ha='center', va='center', fontsize=6.6, color=color_l, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, titulo, ha='center', va='center', fontsize=tam, fontweight='bold', color=color_t, zorder=3, linespacing=1.1)


def flecha(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=8, color='#9CA3AF', lw=0.9, zorder=0))


fig, ax = plt.subplots(figsize=(165 / 25.4, 74 / 25.4)); ax.set_xlim(0, 165); ax.set_ylim(0, 74); ax.axis('off')
# columna 1: fuentes del dato
fuentes = [('UAV y ortofoto', 'P4 · P6 · P9', 'dron'), ('Modelos (fotos)', 'P1 · P7 · P10 · P11', 'red_neuronal'),
           ('Inspector', 'P2 · P5 · confirma', 'persona'), ('Croquis tipo y norma', 'P3 · P8', 'ficha')]
for i, (t, l, ic) in enumerate(fuentes):
    y = 56 - i * 15.5
    caja(ax, 0, y, 44, 13, '#DCE7F2', t, l, dx=5)
    icono(ax, ic, 1.6, y + 2.2, 8.6)
    flecha(ax, (44.5, y + 6.5), (53, 37))
ax.text(22, 71.5, 'Fuente del dato', ha='center', fontsize=7.5, fontweight='bold', color=GRIS)
# columna 2: clase por parámetro
caja(ax, 53.5, 26, 33, 22, '#A9C3DE', '11 parámetros\nclase A–D', None, tam=8)
ax.text(70, 21.5, 'si falta un dato:\nrango de clases', ha='center', va='center', fontsize=6.6, color=TXT, linespacing=1.1)
ax.text(70, 71.5, 'Clase por parámetro', ha='center', fontsize=7.5, fontweight='bold', color=GRIS)
flecha(ax, (87, 37), (95, 37))
# columna 3: índice con rango
caja(ax, 95.5, 26, 30, 22, '#5B87B6', 'Iv = Σ K·W', None, color_t='white', tam=8.5)
ax.text(110.5, 21.5, 'Iv mín – Iv máx (0 a 100)\ncortes 15 y 35', ha='center', va='center', fontsize=6.6, color=TXT, linespacing=1.1)
ax.text(110.5, 71.5, 'Índice', ha='center', fontsize=7.5, fontweight='bold', color=GRIS)
# columna 4: resultado
res = [('Clase', 'baja · media · alta'), ('Parcial', 'rango en una clase'), ('No determinable', 'rango entre clases')]
for i, (t, l) in enumerate(res):
    y = 50 - i * 14
    caja(ax, 132, y, 33, 12, '#1F4E79', t, l, color_t='white', color_l='#DCE7F2')
    flecha(ax, (126, 37), (131.5, y + 6))
ax.text(148.5, 71.5, 'Resultado', ha='center', fontsize=7.5, fontweight='bold', color=GRIS)
# alertas aparte
ax.add_patch(FancyBboxPatch((0, 1.5), 165, 9, boxstyle='round,pad=0,rounding_size=1.3', fc='#F3F4F6', ec='none'))
ax.text(82.5, 6, 'Alertas aparte: talud o muro de contención dañado, grietas ≥ 3 mm, desplomes, acero con pérdida de sección',
        ha='center', va='center', fontsize=6.6, color=TXT)
fig.savefig(OUT / 'Fig_indice.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig_indice.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
