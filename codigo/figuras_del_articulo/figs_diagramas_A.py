"""Figuras 1, 4, 9 y 10 rehechas en el estilo «A degradado» (22-dic): título + una línea por paso, sin muros de texto.
El detalle va en el texto del artículo. Sin fotos."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
DEG = {4: ['#DCE7F2', '#A9C3DE', '#5B87B6', '#1F4E79'],
       5: ['#DCE7F2', '#B9CFE5', '#8FB1D3', '#5B87B6', '#1F4E79'],
       6: ['#DCE7F2', '#C6D8EA', '#A9C3DE', '#7FA3CA', '#4F79A8', '#1F4E79']}


def icono(ax, nombre, x, y, s):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(AZ)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(AZ + '55')
    for li in ax.lines[nl:]: li.set_color(AZ)


def diagrama(pasos, alto=46, y0=17, h=13, nota=None, bucle=None):
    """pasos: (título, línea, ícono). bucle: (i_desde, i_hasta, texto) flecha de retorno por debajo."""
    n = len(pasos); w = 166 / n; punta = 4.5
    fig, ax = plt.subplots(figsize=(165 * MM, alto * MM)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(0, alto); ax.axis('off')
    for i, (t, linea, ic) in enumerate(pasos):
        x = i * w
        pts = [(x, y0), (x + w - punta, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)]
        if i: pts.append((x + punta, y0 + h / 2))
        ax.add_patch(Polygon(pts, closed=True, fc=DEG[n][i], ec='white', lw=2.4, zorder=1))
        largo = max(len(s) for s in t.split('\n'))
        ax.text(x + w / 2 + (punta / 2 if i else 0) - 1.5, y0 + h / 2, t, ha='center', va='center',
                fontsize=8 if largo <= 10 else 7, fontweight='bold', color='white' if i >= n - 2 else AZ, linespacing=1.05)
        ax.text(x + w / 2, y0 - 2.5, linea, ha='center', va='top', fontsize=7.2, color=TXT, linespacing=1.15)
        icono(ax, ic, x + w / 2 - 6, y0 + h + 3.5, 12)
    if bucle:
        a, b, txt = bucle; xa, xb = a * w + w / 2, b * w + w / 2; yb = y0 - 15
        ax.add_patch(FancyArrowPatch((xa, yb + 1.5), (xb, yb + 1.5), connectionstyle='arc3,rad=0.25', arrowstyle='-|>',
                                     mutation_scale=7, color=GRIS, lw=0.8, ls='--'))
        ax.text((xa + xb) / 2, yb - 4.2, txt, ha='center', va='center', fontsize=6.6, color=GRIS, style='italic')
    if nota: ax.text(83, 1.8, nota, ha='center', va='center', fontsize=6.8, color=GRIS, style='italic')
    return fig


FIGS = {
    'Fig01_fases': dict(pasos=[('Planificación', 'área y alcance', 'mapa'), ('Obtención\nde datos', '3 bases de datos', 'dron'),
                               ('Modelos', 'elementos y\npatologías', 'red_neuronal'), ('Protocolo', 'índice con\nel experto', 'ficha'),
                               ('Validación', '4 partes', 'balanza')],
                        alto=56, y0=27, bucle=(3, 2, 'las correcciones se guardan para reentrenar (trabajo futuro)')),
    'Fig04_fase3_modelos': dict(pasos=[('Preparación', 'máscaras y\nparticiones', 'base_datos'), ('Modelado', 'DINOv2 y\nDeepLabV3+', 'red_neuronal'),
                                       ('Evaluación', 'regla fijada antes', 'indicador'), ('Despliegue', 'servidor y\naplicación', 'computadora')],
                                alto=56, y0=27, bucle=(2, 1, 'si no cumple la regla, se vuelve a modelar')),
    'Fig09_protocolo_etapas': dict(pasos=[('Versión\ninicial', 'Mosqueira y Tarque', 'ficha'), ('Benedetti–\nPetrini', 'pesos y reglas', 'niveles'),
                                          ('Fuente de\ncada dato', 'UAV, modelo\no inspector', 'dron'), ('Protocolo\nfinal', 'GNDT adaptado', 'check')],
                                   alto=50, y0=21,
                                   nota='Cada etapa se revisó con ingenieros expertos y se corrigió antes de pasar a la siguiente.'),
    'Fig10_proceso_final': dict(pasos=[('Foto', 'de la fachada', 'casa'), ('Modelos', 'elementos\ny daños', 'red_neuronal'),
                                       ('Indicadores', 'pisos, ejes\ny medidas', 'indicador'), ('Experto', 'revisa y\ncorrige', 'persona'),
                                       ('Índice', '11 parámetros', 'ficha'), ('Resultado', 'baja, media\no alta', 'niveles')],
                                alto=50, y0=21,
                                nota='El índice usa también la ortofoto, el MDT y el perfil de suelo (BD-3).'),
}
for nombre, kw in FIGS.items():
    fig = diagrama(**kw)
    fig.savefig(OUT / f'{nombre}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
    fig.savefig(OUT / f'{nombre}.svg', bbox_inches='tight', pad_inches=0.04); plt.close(fig)

from PIL import Image
ims = [Image.open(OUT / f'{n}.png') for n in FIGS]
W = max(i.width for i in ims); c = Image.new('RGB', (W, sum(i.height + 80 for i in ims)), 'white'); y = 0
for i in ims: c.paste(i, (0, y)); y += i.height + 80
c.save(OUT / '_revision_1_4_9_10.png'); print('ok')
