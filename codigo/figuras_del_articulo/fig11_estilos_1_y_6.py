"""Figura 11 (cinco validaciones) en el estilo 1 (tarjetas con cabecera, Bektemyssova 2026) y el 6 (chevrons con
íconos de línea, Sanchez 2025). 22-dic-2026. Solo formas y texto, sin fotos. Lienzo en mm, 165 mm de ancho."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, Polygon, FancyArrowPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(__file__).parent
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
PASOS = [  # título, ícono, líneas
    ('Modelos', 'red_neuronal', ['Validación cruzada', '307 fotos, 114 grupos', '5 particiones × 3 semillas']),
    ('Prueba\nindependiente', 'casas', ['Fotos nuevas', '36 fotos del 17-dic', 'una sola medición']),
    ('Medidas', 'indicador', ['Foto contra wincha', '1 pared · 3 medidas', 'línea a 1,10 m']),
    ('Piloto en campo', 'personas', ['5 inspectores', '18 evaluaciones', '17 viviendas']),
    ('Concordancia', 'balanza', ['2 expertos a ciegas', '17 viviendas', 'kappa e IC 95 %']),
]
LAB, CAMPO, GRIS, TXT = '#1F4E79', '#2E7D6B', '#6B7280', '#1F2937'


def icono(ax, nombre, x, y, s, color):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(color)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(color + '55')
    for li in ax.lines[nl:]: li.set_color(color)


def estilo_1():
    fig, ax = plt.subplots(figsize=(165 * MM, 62 * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, 62); ax.axis('off')
    w, gap, y0, h = 29, 4.75, 12, 42
    for i, (t, ic, ls) in enumerate(PASOS):
        c = LAB if i < 3 else CAMPO; x = 0.5 + i * (w + gap)
        ax.add_patch(FancyBboxPatch((x, y0), w, h, boxstyle='round,pad=0,rounding_size=1.6', fc='white', ec=c, lw=1.1, zorder=1))
        ax.add_patch(FancyBboxPatch((x, y0 + h - 9.5), w, 9.5, boxstyle='round,pad=0,rounding_size=1.6', fc=c, ec=c, lw=1.1, zorder=1))
        ax.add_patch(plt.Rectangle((x, y0 + h - 9.5), w, 3, fc=c, ec='none', zorder=1.1))
        ax.text(x + w / 2, y0 + h - 4.75, t, ha='center', va='center', color='white', fontsize=7, fontweight='bold', linespacing=1.0, zorder=3)
        ax.add_patch(Circle((x + w / 2, y0 + h + 1.2), 2.8, fc=TXT, ec='white', lw=1.2, zorder=4))
        ax.text(x + w / 2, y0 + h + 1.2, str(i + 1), ha='center', va='center', color='white', fontsize=7, fontweight='bold', zorder=5)
        icono(ax, ic, x + w / 2 - 5.5, y0 + 17.5, 11, c)
        for k, l in enumerate(ls):
            ax.text(x + w / 2, y0 + 12.6 - k * 4.4, l, ha='center', va='center', fontsize=(5.6 if len(l) > 22 else 6.0) if k else 6.3,
                    fontweight='bold' if k == 0 else 'normal', color=TXT if k else c, zorder=3)
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.6, y0 + h / 2), (x + w + gap - 0.6, y0 + h / 2), arrowstyle='-|>',
                                         mutation_scale=7, color=GRIS, lw=0.8, zorder=2))
    # llaves de laboratorio / campo
    for (a, b, txt, c) in ((0.5, 0.5 + 3 * w + 2 * gap, 'Con los datos del estudio', LAB), (0.5 + 3 * (w + gap), 164.5, 'En campo, con ingenieros', CAMPO)):
        ax.plot([a, a, b, b], [8.5, 7, 7, 8.5], color=c, lw=0.8)
        ax.text((a + b) / 2, 4.4, txt, ha='center', va='center', fontsize=6.5, color=c, fontweight='bold')
    ax.text(82.5, 0.8, 'de lo más controlado a lo más cercano al uso real  →', ha='center', va='center', fontsize=6, color=GRIS, style='italic')
    return fig


def estilo_6():
    fig, ax = plt.subplots(figsize=(165 * MM, 56 * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, 56); ax.axis('off')
    n, w, punta, y0, h = 5, 33, 4.5, 24, 13
    tonos = ['#E3ECF5', '#D3E1EF', '#C3D6E9', '#B3CBE3', '#A3C0DD']
    for i, (t, ic, ls) in enumerate(PASOS):
        x = 0.5 + i * w
        izq = [] if i == 0 else [(x + punta, y0 + h / 2)]
        pts = [(x, y0), (x + w - punta + 0.0, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)] + izq
        if i == 0: pts = [(x, y0), (x + w - punta, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)]
        ax.add_patch(Polygon(pts, closed=True, fc=tonos[i], ec='white', lw=2.2, zorder=1))
        ax.text(x + w / 2 + (punta / 2 if i else 0) - 1, y0 + h / 2, t, ha='center', va='center', fontsize=7.2,
                fontweight='bold', color=LAB, linespacing=1.0, zorder=3)
        icono(ax, ic, x + w / 2 - 6, y0 + h + 3, 12, LAB)
        for k, l in enumerate(ls):
            ax.text(x + w / 2, y0 - 4.5 - k * 4.1, l, ha='center', va='center', fontsize=6.3,
                    color=TXT if k else GRIS, style='italic' if k == 0 else 'normal')
    ax.add_patch(FancyArrowPatch((2, 3), (163, 3), arrowstyle='-|>', mutation_scale=7, color='#9CA3AF', lw=0.7))
    ax.text(2, 6.2, 'más controlado', fontsize=6, color=GRIS); ax.text(163, 6.2, 'más cercano al uso real', fontsize=6, color=GRIS, ha='right')
    return fig


for nombre, f in (('estilo1_tarjetas', estilo_1), ('estilo6_chevrons', estilo_6)):
    fig = f()
    fig.savefig(OUT / f'fig11_{nombre}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
    fig.savefig(OUT / f'fig11_{nombre}.svg', bbox_inches='tight', pad_inches=0.04); plt.close(fig)
print('ok')
