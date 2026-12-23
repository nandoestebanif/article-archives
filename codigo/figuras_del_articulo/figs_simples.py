"""Figuras 11 y 6 SIMPLIFICADAS (22-dic): como en el artículo publicado de referencia, cada paso lleva un título y
UNA línea corta; el detalle técnico va en el texto. Estilo «A degradado». Sin fotos de casas si SIN_FOTOS=1."""
import os, sys
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, FancyBboxPatch, FancyArrowPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
PRED = Path(r'E:\Projects\deep learning\SOCIS\Para_Colab\runs_local\elementos_var\predicciones_figuras')
SIN_FOTOS = os.environ.get('SIN_FOTOS') == '1'
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'


def lienzo(alto):
    fig, ax = plt.subplots(figsize=(165 * MM, alto * MM)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(0, alto); ax.axis('off')
    return fig, ax


def chevron(ax, x, y, w, h, punta, primero, color):
    pts = [(x, y), (x + w - punta, y), (x + w, y + h / 2), (x + w - punta, y + h), (x, y + h)]
    if not primero: pts.append((x + punta, y + h / 2))
    ax.add_patch(Polygon(pts, closed=True, fc=color, ec='white', lw=2.4, zorder=1))


def icono(ax, nombre, x, y, s):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(AZ)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(AZ + '55')
    for li in ax.lines[nl:]: li.set_color(AZ)


def fila(ax, pasos, tonos, y0, h, iconos_o_dibujo):
    n = len(pasos); w = 166 / n; punta = 4.5
    for i, (titulo, linea) in enumerate(pasos):
        x = i * w; chevron(ax, x, y0, w, h, punta, i == 0, tonos[i])
        ax.text(x + w / 2 + (punta / 2 if i else 0) - 1.5, y0 + h / 2, titulo, ha='center', va='center', fontsize=8 if max(len(t) for t in titulo.split('\n')) <= 10 else 7,
                fontweight='bold', color='white' if i >= n - 2 else AZ, linespacing=1.05)
        ax.text(x + w / 2, y0 - 5, linea, ha='center', va='center', fontsize=7.2, color=TXT, linespacing=1.15)
        iconos_o_dibujo(ax, i, x, w)


def fig11():
    pasos = [('Modelos', '307 fotos'), ('Prueba\nindependiente', '34 fotos nuevas'), ('Medidas', 'wincha en 1 pared'),
             ('Piloto', '5 inspectores')]
    ics = ['red_neuronal', 'casas', 'indicador', 'personas']
    fig, ax = lienzo(45)
    fila(ax, pasos, ['#DCE7F2', '#A9C3DE', '#5B87B6', '#1F4E79'], 17, 13,
         lambda ax, i, x, w: icono(ax, ics[i], x + w / 2 - 6, 32.5, 12))
    ax.add_patch(FancyArrowPatch((2, 2.5), (164, 2.5), arrowstyle='-|>', mutation_scale=7, color='#9CA3AF', lw=0.7))
    ax.text(2, 4.6, 'más controlado', fontsize=6.5, color=GRIS); ax.text(164, 4.6, 'uso real', fontsize=6.5, color=GRIS, ha='right')
    return fig


def fig6():
    foto = cv2.cvtColor(cv2.imread(str(PRED / 'DJI_20260626103044_0202_V_foto.jpg')), cv2.COLOR_BGR2RGB)
    pred = cv2.imread(str(PRED / 'DJI_20260626103044_0202_V_pred.png'), 0)
    pal = {1: '#F4A261', 2: '#E9C46A', 3: '#D62828', 4: '#3A86FF', 5: '#2A9D8F', 6: '#8338EC'}
    mezcla = (foto * 0.35).astype(np.uint8)
    for c, hx in pal.items():
        rgb = np.array([int(hx[k:k + 2], 16) for k in (1, 3, 5)]); mezcla[pred == c] = (0.25 * foto[pred == c] + 0.75 * rgb).astype(np.uint8)
    pasos = [('Foto', 'de la fachada'), ('Parches', '14 × 14 píxeles'), ('Bloques\n1–8', 'congelados'),
             ('Bloques\n9–12', 'ajustados'), ('Cabeza', '2 convoluciones'), ('Máscara', '7 clases')]
    fig, ax = lienzo(52)

    def dibujo(ax, i, x, w):
        yb, ww = 33, 21
        def img(arr):
            hh = ww * arr.shape[0] / arr.shape[1]
            if SIN_FOTOS:
                ax.add_patch(Rectangle((x + (w - ww) / 2, yb), ww, hh, fc='#E5E7EB', ec='#9CA3AF', lw=0.4, zorder=3))
                ax.text(x + w / 2, yb + hh / 2, 'foto', ha='center', va='center', fontsize=6, color=GRIS, zorder=4)
            else:
                ax.imshow(arr, extent=(x + (w - ww) / 2, x + (w + ww) / 2, yb, yb + hh), zorder=3, interpolation='lanczos')
            return hh
        if i == 0: img(foto)
        if i == 1:
            hh = img(foto)
            for k in range(1, 7):
                ax.plot([x + (w - ww) / 2 + ww * k / 7] * 2, [yb, yb + hh], color='white', lw=0.5, zorder=5)
                ax.plot([x + (w - ww) / 2, x + (w + ww) / 2], [yb + hh * k / 7] * 2, color='white', lw=0.5, zorder=5)
        if i in (2, 3):
            c = '#9DB6D3' if i == 2 else AZ
            for k in range(4):
                ax.add_patch(FancyBboxPatch((x + 5 + k * 1.6, yb + 1 + k * 1.6), 14, 8, boxstyle='round,pad=0,rounding_size=0.8',
                                            fc=c, ec='white', lw=0.8, zorder=3 + k))
        if i == 4:
            for k in range(2):
                ax.add_patch(FancyBboxPatch((x + 6 + k * 8.5, yb + 3), 6.5, 8, boxstyle='round,pad=0,rounding_size=0.8',
                                            fc='#4F79A8' if k == 0 else AZ, ec='none', zorder=3))
        if i == 5: img(mezcla)
    fila(ax, pasos, ['#DCE7F2', '#C6D8EA', '#A9C3DE', '#7FA3CA', '#4F79A8', '#1F4E79'], 15, 13, dibujo)
    ax.text(83, 1.5, 'Se entrena 3 veces con semillas distintas y se suman las predicciones de los 3 modelos.',
            ha='center', va='center', fontsize=6.8, color=GRIS, style='italic')
    return fig


for nombre, f in (('Fig11_validaciones', fig11), ('Fig06_arquitectura_modeloA', fig6)):
    fig = f(); suf = '_sin_fotos' if (SIN_FOTOS and nombre.startswith('Fig06')) else ''
    fig.savefig(OUT / f'{nombre}{suf}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
    fig.savefig(OUT / f'{nombre}{suf}.svg', bbox_inches='tight', pad_inches=0.04); plt.close(fig)
print('ok')
