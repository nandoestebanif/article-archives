"""Figura nueva: cómo se desplegó el prototipo en el piloto (aplicación de prueba → túnel → servidor con GPU → propuesta →
corrección → ficha). Estilo «A degradado», título + una línea. 22-dic-2026. Sin fotos."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyBboxPatch, Arc, Rectangle
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
TONOS = ['#DCE7F2', '#C6D8EA', '#A9C3DE', '#7FA3CA', '#4F79A8', '#1F4E79']


def icono(ax, nombre, x, y, s):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(AZ)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(AZ + '55')
    for li in ax.lines[nl:]: li.set_color(AZ)


def celular(ax, x, y, s):
    ax.add_patch(FancyBboxPatch((x + 0.3 * s, y + 0.02 * s), 0.4 * s, 0.94 * s, boxstyle='round,pad=0,rounding_size=0.8', fc='white', ec=AZ, lw=0.8))
    ax.add_patch(Rectangle((x + 0.35 * s, y + 0.14 * s), 0.3 * s, 0.68 * s, fc=AZ + '55', ec=AZ, lw=0.5))
    ax.plot([x + 0.46 * s, x + 0.54 * s], [y + 0.08 * s] * 2, color=AZ, lw=0.8)


def candado(ax, x, y, s):
    ax.add_patch(Arc((x + 0.5 * s, y + 0.55 * s), 0.42 * s, 0.5 * s, theta1=0, theta2=180, color=AZ, lw=0.9))
    ax.plot([x + 0.29 * s] * 2, [y + 0.45 * s, y + 0.55 * s], color=AZ, lw=0.9); ax.plot([x + 0.71 * s] * 2, [y + 0.45 * s, y + 0.55 * s], color=AZ, lw=0.9)
    ax.add_patch(FancyBboxPatch((x + 0.18 * s, y + 0.05 * s), 0.64 * s, 0.42 * s, boxstyle='round,pad=0,rounding_size=0.6', fc=AZ + '55', ec=AZ, lw=0.8))
    ax.add_patch(plt.Circle((x + 0.5 * s, y + 0.26 * s), 0.05 * s, fc=AZ, ec='none'))


PASOS = [('Inspector', 'foto con el celular', celular), ('Túnel\nseguro', 'Tailscale', candado),
         ('Servidor', 'modelos en GPU', 'computadora'), ('Propuesta', 'máscaras e\nindicadores', 'red_neuronal'),
         ('Corrección', 'el inspector\nrevisa', 'persona'), ('Ficha', 'PDF y servidor', 'ficha')]
fig, ax = plt.subplots(figsize=(165 / 25.4, 50 / 25.4)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(0, 50); ax.axis('off')
n = len(PASOS); w = 166 / n; punta, y0, h = 4.5, 21, 13
for i, (t, linea, ic) in enumerate(PASOS):
    x = i * w
    pts = [(x, y0), (x + w - punta, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)]
    if i: pts.append((x + punta, y0 + h / 2))
    ax.add_patch(Polygon(pts, closed=True, fc=TONOS[i], ec='white', lw=2.4, zorder=1))
    ax.text(x + w / 2 + (punta / 2 if i else 0) - 1.5, y0 + h / 2, t, ha='center', va='center', fontsize=8 if max(len(s) for s in t.split('\n')) <= 10 else 7,
            fontweight='bold', color='white' if i >= n - 2 else AZ, linespacing=1.05)
    ax.text(x + w / 2, y0 - 2.5, linea, ha='center', va='top', fontsize=7.2, color=TXT, linespacing=1.15)
    if callable(ic): ic(ax, x + w / 2 - 6, y0 + h + 3.5, 12)
    else: icono(ax, ic, x + w / 2 - 6, y0 + h + 3.5, 12)
ax.text(83, 2.2, 'Aplicación de prueba, usada solo en el piloto: varios celulares a la vez; el servidor analiza una foto a la vez.',
        ha='center', va='center', fontsize=6.8, color=GRIS, style='italic')
fig.savefig(OUT / 'Fig_despliegue.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig_despliegue.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
