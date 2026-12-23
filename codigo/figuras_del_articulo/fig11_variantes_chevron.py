"""Figura 11: variantes del estilo chevron (el que eligió el usuario el 22-dic). Sin fotos. 165 mm de ancho."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, FancyArrowPatch, FancyBboxPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

OUT = Path(__file__).parent
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
PASOS = [
    ('Modelos', 'red_neuronal', 'Validación cruzada', ['307 fotos, 114 grupos', '5 particiones × 3 semillas']),
    ('Prueba\nindependiente', 'casas', 'Fotos nuevas', ['36 fotos del 17-dic', 'una sola medición']),
    ('Medidas', 'indicador', 'Foto contra wincha', ['1 pared · 3 medidas', 'línea a 1,10 m']),
    ('Piloto en campo', 'personas', '5 inspectores', ['18 evaluaciones', '17 viviendas']),
    ('Concordancia', 'balanza', '2 expertos a ciegas', ['17 viviendas', 'kappa e IC 95 %']),
]
AZ, VE, GRIS, TXT = '#1F4E79', '#2E7D6B', '#6B7280', '#1F2937'


def icono(ax, nombre, x, y, s, color, relleno=True):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(color); pa.set_zorder(6)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(color + '55' if relleno else 'white')
    for li in ax.lines[nl:]: li.set_color(color); li.set_zorder(6)


def chevron(ax, x, y, w, h, punta, primero, **kw):
    pts = [(x, y), (x + w - punta, y), (x + w, y + h / 2), (x + w - punta, y + h), (x, y + h)]
    if not primero: pts.append((x + punta, y + h / 2))
    ax.add_patch(Polygon(pts, closed=True, **kw))


def base(alto):
    fig, ax = plt.subplots(figsize=(165 * MM, alto * MM)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(0, alto); ax.axis('off')
    return fig, ax


def textos_abajo(ax, y, color_sub=GRIS):
    for i, (_, _, sub, ls) in enumerate(PASOS):
        xc = 0.5 + i * 33 + 16.5
        ax.text(xc, y, sub, ha='center', va='center', fontsize=6.4, color=color_sub, style='italic')
        for k, l in enumerate(ls): ax.text(xc, y - 4.1 * (k + 1), l, ha='center', va='center', fontsize=6.3, color=TXT)


def flecha_eje(ax, y):
    ax.add_patch(FancyArrowPatch((2, y), (163, y), arrowstyle='-|>', mutation_scale=7, color='#9CA3AF', lw=0.7))
    ax.text(2, y + 2.2, 'más controlado', fontsize=6, color=GRIS); ax.text(163, y + 2.2, 'más cercano al uso real', fontsize=6, color=GRIS, ha='right')


def v_a():
    """A: degradado azul claro → oscuro; el texto pasa a blanco en los dos últimos."""
    fig, ax = base(56); tonos = ['#DCE7F2', '#B9CFE5', '#8FB1D3', '#5B87B6', '#1F4E79']
    for i, (t, ic, _, _) in enumerate(PASOS):
        x = 0.5 + i * 33; chevron(ax, x, 24, 33, 13, 4.5, i == 0, fc=tonos[i], ec='white', lw=2.2)
        ax.text(x + 16.5 + (2.2 if i else 0), 30.5, t, ha='center', va='center', fontsize=7.2, fontweight='bold',
                color='white' if i >= 3 else AZ, linespacing=1.0)
        icono(ax, ic, x + 10.5, 40, 12, AZ)
    textos_abajo(ax, 19); flecha_eje(ax, 4)
    return fig


def v_b():
    """B: dos colores: azul (con los datos del estudio) y verde (en campo); número en círculo sobre cada chevron."""
    fig, ax = base(60)
    for i, (t, ic, _, _) in enumerate(PASOS):
        x = 0.5 + i * 33; c = AZ if i < 3 else VE
        chevron(ax, x, 26, 33, 13, 4.5, i == 0, fc=c + '22', ec=c, lw=0.9)
        ax.text(x + 16.5 + (2.2 if i else 0), 32.5, t, ha='center', va='center', fontsize=7.2, fontweight='bold', color=c, linespacing=1.0)
        icono(ax, ic, x + 10.5, 43, 12, c)
        ax.add_patch(Circle((x + 4.5 + (3 if i else 0), 41.5), 2.6, fc=c, ec='white', lw=1, zorder=7))
        ax.text(x + 4.5 + (3 if i else 0), 41.5, str(i + 1), ha='center', va='center', color='white', fontsize=6.5, fontweight='bold', zorder=8)
    textos_abajo(ax, 21)
    for a, b, txt, c in ((1.5, 98, 'Con los datos del estudio', AZ), (100, 164, 'En campo, con ingenieros', VE)):
        ax.plot([a, a, b, b], [7.5, 6, 6, 7.5], color=c, lw=0.8); ax.text((a + b) / 2, 3, txt, ha='center', fontsize=6.4, color=c, fontweight='bold')
    return fig


def v_c():
    """C: chevrons oscuros con texto blanco; íconos dentro de un círculo claro encima."""
    fig, ax = base(60)
    for i, (t, ic, _, _) in enumerate(PASOS):
        x = 0.5 + i * 33; chevron(ax, x, 24, 33, 12, 4.5, i == 0, fc=AZ, ec='white', lw=2.5)
        ax.text(x + 16.5 + (2.2 if i else 0), 30, t, ha='center', va='center', fontsize=7, fontweight='bold', color='white', linespacing=1.0)
        ax.add_patch(Circle((x + 16.5, 46), 8.5, fc='#E8EEF5', ec='none'))
        icono(ax, ic, x + 11, 40.5, 11, AZ)
    textos_abajo(ax, 19, AZ); flecha_eje(ax, 4)
    return fig


def v_d():
    """D: gris neutro con un solo acento: número grande de color y línea de color bajo cada paso."""
    fig, ax = base(58)
    for i, (t, ic, sub, ls) in enumerate(PASOS):
        x = 0.5 + i * 33; chevron(ax, x, 26, 33, 13, 4.5, i == 0, fc='#F0F1F3', ec='white', lw=2.2)
        ax.text(x + 3.5 + (3 if i else 0), 32.5, f'{i + 1:02d}', ha='left', va='center', fontsize=9.5, fontweight='bold', color=AZ)
        t2 = {'Piloto en campo': 'Piloto\nen campo', 'Concordancia': 'Concor-\ndancia'}.get(t, t)
        ax.text(x + 11 + (3 if i else 0), 32.5, t2, ha='left', va='center', fontsize=6.5, fontweight='bold', color=TXT, linespacing=1.0)
        icono(ax, ic, x + 10.5, 43, 11.5, AZ)
        ax.plot([x + 6, x + 27], [22.5, 22.5], color=AZ, lw=1.2)
    textos_abajo(ax, 18.5); flecha_eje(ax, 2.5)
    return fig


hojas = []
for nombre, f in (('A_degradado', v_a), ('B_dos_colores', v_b), ('C_oscuro', v_c), ('D_gris_acento', v_d)):
    fig = f(); fig.savefig(OUT / f'fig11_chevron_{nombre}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
    fig.savefig(OUT / f'fig11_chevron_{nombre}.svg', bbox_inches='tight', pad_inches=0.04); plt.close(fig); hojas.append(nombre)

from PIL import Image, ImageDraw, ImageFont
ims = [Image.open(OUT / f'fig11_chevron_{n}.png') for n in hojas]
W = max(i.width for i in ims); f_ = ImageFont.truetype('arialbd.ttf', 60)
c = Image.new('RGB', (W, sum(i.height for i in ims) + 100 * len(ims)), 'white'); d = ImageDraw.Draw(c); y = 0
for n, im in zip(hojas, ims):
    d.text((10, y + 10), n.replace('_', ' '), fill=(200, 0, 0), font=f_); c.paste(im, (0, y + 90)); y += im.height + 100
c.save(OUT / 'fig11_chevron_4_variantes.png')
print('ok')
