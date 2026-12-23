"""Figura 11 (cinco validaciones) en tres estilos para elegir. 21-dic-2026. Solo texto y formas: no usa fotos."""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch, Rectangle

OUT = Path(__file__).parent
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
PASOS = [
    ('Modelos', 'validación cruzada', ['307 fotos', '114 grupos', '5 particiones']),
    ('Prueba independiente', 'fotos nuevas', ['36 fotos', '17-dic', 'congeladas']),
    ('Medidas', 'contra la wincha', ['1 pared', '3 medidas', 'línea a 1,10 m']),
    ('Piloto', 'en campo', ['5 inspectores', '18 evaluaciones', '17 viviendas']),
    ('Concordancia', 'con expertos', ['2 expertos', '17 viviendas', 'kappa, IC 95 %']),
]


def estilo_a():
    """Moderno de revista: sans, un color de acento, números en círculo, sin cajas."""
    AZ, GR = '#1F3A5F', '#6B7280'
    fig, ax = plt.subplots(figsize=(165 * MM, 52 * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, 52); ax.axis('off')
    xs = [16 + i * 33.25 for i in range(5)]
    ax.plot([xs[0], xs[-1]], [38, 38], color='#D1D5DB', lw=1.2, zorder=0)
    for i, (x, (t, s, ls)) in enumerate(zip(xs, PASOS)):
        ax.add_patch(Circle((x, 38), 4.2, fc=AZ, ec='white', lw=1.5, zorder=2))
        ax.text(x, 38, str(i + 1), ha='center', va='center', color='white', fontsize=9, fontweight='bold', zorder=3)
        ax.text(x, 29.5, t, ha='center', va='center', fontsize=7.5, fontweight='bold', color='#111827')
        ax.text(x, 25.5, s, ha='center', va='center', fontsize=6.5, color=GR, style='italic')
        for k, l in enumerate(ls): ax.text(x, 19 - k * 4.2, l, ha='center', va='center', fontsize=6.8, color='#111827')
    ax.add_patch(FancyArrowPatch((8, 4), (157, 4), arrowstyle='-|>', mutation_scale=8, color=GR, lw=0.8))
    ax.text(8, 6.3, 'más controlado', fontsize=6.2, color=GR, ha='left'); ax.text(157, 6.3, 'más cercano al uso real', fontsize=6.2, color=GR, ha='right')
    return fig


def estilo_b():
    """Tarjetas con tinte suave y cabecera oscura, flechas finas; sobrio pero con jerarquía."""
    OSC, TIN, GR = '#263238', '#F1F4F6', '#607D8B'
    fig, ax = plt.subplots(figsize=(165 * MM, 50 * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, 50); ax.axis('off')
    w, gap = 29, 4
    for i, (t, s, ls) in enumerate(PASOS):
        x = 2.5 + i * (w + gap)
        ax.add_patch(FancyBboxPatch((x, 8), w, 38, boxstyle='round,pad=0,rounding_size=1.5', fc=TIN, ec='none'))
        ax.add_patch(FancyBboxPatch((x, 36), w, 10, boxstyle='round,pad=0,rounding_size=1.5', fc=OSC, ec='none'))
        ax.add_patch(Rectangle((x, 36), w, 3, fc=OSC, ec='none'))
        ax.text(x + 2, 41, f'{i + 1}', fontsize=10, fontweight='bold', color='#90A4AE', va='center')
        ax.text(x + 7, 42.6, t, fontsize=6.8, fontweight='bold', color='white', va='center')
        ax.text(x + 7, 38.9, s, fontsize=5.8, color='#CFD8DC', va='center')
        for k, l in enumerate(ls): ax.text(x + w / 2, 29 - k * 6.5, l, ha='center', va='center', fontsize=7, color=OSC)
        if i < 4: ax.add_patch(FancyArrowPatch((x + w + 0.4, 27), (x + w + gap - 0.4, 27), arrowstyle='-|>', mutation_scale=7, color=GR, lw=0.8))
    ax.text(2.5, 3.5, 'más controlado', fontsize=6.2, color=GR); ax.text(162.5, 3.5, 'más cercano al uso real', fontsize=6.2, color=GR, ha='right')
    ax.add_patch(FancyArrowPatch((25, 4.3), (130, 4.3), arrowstyle='-|>', mutation_scale=7, color='#B0BEC5', lw=0.7))
    return fig


def estilo_c():
    """Blanco y negro minimalista (tipo IEEE/Elsevier): sans, líneas de 0,5 pt, sin rellenos, cifras destacadas."""
    fig, ax = plt.subplots(figsize=(165 * MM, 44 * MM)); ax.set_xlim(0, 165); ax.set_ylim(0, 44); ax.axis('off')
    w, gap = 29.6, 3.25
    for i, (t, s, ls) in enumerate(PASOS):
        x = 1 + i * (w + gap)
        ax.add_patch(Rectangle((x, 6), w, 34, fc='white', ec='black', lw=0.6))
        ax.plot([x, x + w], [31, 31], color='black', lw=0.4)
        ax.text(x + w / 2, 36.5, f'({chr(97 + i)}) {t}', ha='center', va='center', fontsize=7, fontweight='bold')
        ax.text(x + w / 2, 33.2, s, ha='center', va='center', fontsize=6, style='italic', color='#333333')
        ax.text(x + w / 2, 23, ls[0], ha='center', va='center', fontsize=10, fontweight='bold')
        ax.text(x + w / 2, 16, ls[1], ha='center', va='center', fontsize=6.6)
        ax.text(x + w / 2, 11, ls[2], ha='center', va='center', fontsize=6.6)
        if i < 4: ax.add_patch(FancyArrowPatch((x + w, 23), (x + w + gap, 23), arrowstyle='-|>', mutation_scale=6, color='black', lw=0.6))
    ax.text(1, 1.8, 'más controlado  ⟶  más cercano al uso real', fontsize=6.2, color='#333333')
    return fig


for nombre, f in (('A_moderno_acento', estilo_a), ('B_tarjetas', estilo_b), ('C_bn_minimalista', estilo_c)):
    fig = f(); fig.savefig(OUT / f'fig11_{nombre}.png', dpi=300, bbox_inches='tight', pad_inches=0.03)
    fig.savefig(OUT / f'fig11_{nombre}.svg', bbox_inches='tight', pad_inches=0.03); plt.close(fig)
print('ok')
