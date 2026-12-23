"""Íconos de línea en blanco y negro para las figuras del artículo (dibujados aquí, sin archivos externos).

Cada función dibuja su ícono dentro del cuadrado (x, y)-(x+s, y+s), en mm del lienzo de matplotlib.
Uso:  from iconos_bn import ICONOS;  ICONOS['casa'](ax, x, y, s)
"""
import numpy as np
from matplotlib.patches import Rectangle, Circle, Ellipse, Polygon, Arc, Wedge, FancyBboxPatch

LWI = 0.55               # pt: trazo de los íconos
K = 'black'
G1, G2, G3 = '#EDEDED', '#BFBFBF', '#7F7F7F'   # grises claro, medio y oscuro
Z = 2.5                  # encima de las cajas (zorder 1) y debajo del texto (3)


def _p(x, y, s, u, v):
    return (x + u * s, y + v * s)


def _rect(ax, x, y, s, u0, v0, u1, v1, fc='white', lw=LWI, ec=K, z=Z):
    ax.add_patch(Rectangle(_p(x, y, s, u0, v0), (u1 - u0) * s, (v1 - v0) * s, fc=fc, ec=ec, lw=lw, zorder=z,
                           joinstyle='miter'))


def _linea(ax, x, y, s, pts, lw=LWI, color=K, z=Z, ls='-'):
    xs, ys = zip(*[_p(x, y, s, u, v) for u, v in pts])
    ax.plot(xs, ys, color=color, lw=lw, zorder=z, solid_joinstyle='round', solid_capstyle='round', ls=ls)


def _poli(ax, x, y, s, pts, fc='white', lw=LWI, z=Z):
    ax.add_patch(Polygon([_p(x, y, s, u, v) for u, v in pts], closed=True, fc=fc, ec=K, lw=lw, zorder=z,
                         joinstyle='round'))


def _circ(ax, x, y, s, u, v, r, fc='white', lw=LWI, z=Z):
    ax.add_patch(Circle(_p(x, y, s, u, v), r * s, fc=fc, ec=K, lw=lw, zorder=z))


# ------------------------------------------------------------------------------------------------ íconos
def casa(ax, x, y, s):
    """Vivienda de albañilería confinada de dos pisos, techo plano y acero de espera."""
    _rect(ax, x, y, s, 0.12, 0.06, 0.88, 0.84)
    for u0 in (0.12, 0.46, 0.80):                       # columnas
        _rect(ax, x, y, s, u0, 0.06, u0 + 0.08, 0.84, fc=G2)
    for v0 in (0.43, 0.78):                             # vigas / losas
        _rect(ax, x, y, s, 0.12, v0, 0.88, v0 + 0.06, fc=G2)
    for u0, v0, u1, v1 in ((0.25, 0.56, 0.41, 0.70), (0.59, 0.56, 0.75, 0.70), (0.59, 0.17, 0.75, 0.31),
                           (0.26, 0.06, 0.39, 0.32)):  # ventanas y puerta
        _rect(ax, x, y, s, u0, v0, u1, v1)
    for u in (0.16, 0.50, 0.84):                        # acero de espera
        _linea(ax, x, y, s, [(u, 0.84), (u, 0.96)])
    _linea(ax, x, y, s, [(0.02, 0.06), (0.98, 0.06)], lw=LWI * 1.3)


def casas(ax, x, y, s):
    casa(ax, x - 0.02 * s, y + 0.18 * s, 0.62 * s)
    casa(ax, x + 0.40 * s, y, 0.62 * s)


def dron(ax, x, y, s):
    """UAV visto desde arriba: cuatro brazos y cuatro hélices."""
    for u, v in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.8), (0.8, 0.8)):
        _linea(ax, x, y, s, [(0.5, 0.5), (u, v)], lw=LWI * 1.6)
    for u, v in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.8), (0.8, 0.8)):
        _circ(ax, x, y, s, u, v, 0.16, fc=G1)
        _circ(ax, x, y, s, u, v, 0.03, fc=K, lw=0)
    ax.add_patch(FancyBboxPatch(_p(x, y, s, 0.38, 0.38), 0.24 * s, 0.24 * s, boxstyle=f'round,pad=0,rounding_size={0.05 * s}',
                                fc=G2, ec=K, lw=LWI, zorder=Z))
    _circ(ax, x, y, s, 0.5, 0.5, 0.05, fc=K, lw=0)


def computadora(ax, x, y, s):
    """Estación de trabajo: monitor y torre."""
    _rect(ax, x, y, s, 0.03, 0.36, 0.66, 0.88)
    _rect(ax, x, y, s, 0.08, 0.42, 0.61, 0.83, fc=G1, lw=LWI * 0.6)
    _poli(ax, x, y, s, [(0.30, 0.36), (0.39, 0.36), (0.42, 0.22), (0.27, 0.22)])
    _rect(ax, x, y, s, 0.18, 0.17, 0.51, 0.22)
    _rect(ax, x, y, s, 0.72, 0.17, 0.97, 0.88, fc=G2)
    for v in (0.78, 0.71):
        _linea(ax, x, y, s, [(0.77, v), (0.92, v)])
    _circ(ax, x, y, s, 0.845, 0.30, 0.045)


def base_datos(ax, x, y, s):
    """Cilindro de base de datos con tres discos."""
    u0, u1, rv = 0.18, 0.82, 0.09
    w = (u1 - u0) * s
    ax.add_patch(Ellipse(_p(x, y, s, 0.5, 0.14), w, 2 * rv * s, fc='white', ec=K, lw=LWI, zorder=Z))
    ax.add_patch(Rectangle(_p(x, y, s, u0, 0.14), w, 0.72 * s, fc='white', ec='none', zorder=Z))
    _linea(ax, x, y, s, [(u0, 0.14), (u0, 0.86)]); _linea(ax, x, y, s, [(u1, 0.14), (u1, 0.86)])
    for v in (0.38, 0.62):
        ax.add_patch(Arc(_p(x, y, s, 0.5, v), w, 2 * rv * s, theta1=180, theta2=360, ec=K, lw=LWI, zorder=Z))
    ax.add_patch(Ellipse(_p(x, y, s, 0.5, 0.86), w, 2 * rv * s, fc=G2, ec=K, lw=LWI, zorder=Z))


def red_neuronal(ax, x, y, s):
    capas = [(0.12, (0.25, 0.5, 0.75)), (0.5, (0.14, 0.38, 0.62, 0.86)), (0.88, (0.35, 0.65))]
    for (ua, va), (ub, vb) in zip(capas[:-1], capas[1:]):
        for v1 in va:
            for v2 in vb:
                _linea(ax, x, y, s, [(ua, v1), (ub, v2)], lw=LWI * 0.5, color='#555555')
    for u, vs in capas:
        for v in vs:
            _circ(ax, x, y, s, u, v, 0.075, fc=G2 if u == 0.5 else 'white')


def _persona(ax, x, y, s, u, fc='white', esc=1.0):
    _circ(ax, x, y, s, u, 0.70 * esc + 0.02, 0.15 * esc, fc=fc)
    t = np.linspace(0, np.pi, 30)
    pts = [(u + 0.32 * esc * np.cos(a), 0.06 + 0.45 * esc * np.sin(a)) for a in t]
    _poli(ax, x, y, s, pts, fc=fc)


def persona(ax, x, y, s):
    _persona(ax, x, y, s, 0.5)


def personas(ax, x, y, s):
    _persona(ax, x, y, s, 0.33, fc=G2, esc=0.92)
    _persona(ax, x, y, s, 0.64)


def cuantico(ax, x, y, s):
    """Esfera de Bloch: estado de un cúbit."""
    _circ(ax, x, y, s, 0.5, 0.5, 0.42)
    ax.add_patch(Ellipse(_p(x, y, s, 0.5, 0.5), 0.84 * s, 0.24 * s, fc='none', ec=K, lw=LWI * 0.7, zorder=Z))
    _linea(ax, x, y, s, [(0.5, 0.08), (0.5, 0.92)], lw=LWI * 0.6, ls=(0, (2, 1.5)))
    _linea(ax, x, y, s, [(0.5, 0.5), (0.74, 0.80)], lw=LWI * 1.4)
    _circ(ax, x, y, s, 0.74, 0.80, 0.045, fc=K, lw=0)
    _circ(ax, x, y, s, 0.5, 0.5, 0.03, fc=K, lw=0)


def grieta(ax, x, y, s):
    """Muro de ladrillo con una grieta."""
    _rect(ax, x, y, s, 0.06, 0.06, 0.94, 0.94)
    for i, v in enumerate(np.arange(0.06, 0.94, 0.176)):
        if v > 0.07:
            _linea(ax, x, y, s, [(0.06, v), (0.94, v)], lw=LWI * 0.5, color='#8C8C8C')
        off = 0.0 if i % 2 == 0 else 0.14
        for u in np.arange(0.20 + off, 0.94, 0.28):
            _linea(ax, x, y, s, [(u, v), (u, min(v + 0.176, 0.94))], lw=LWI * 0.5, color='#8C8C8C')
    _linea(ax, x, y, s, [(0.32, 0.94), (0.40, 0.76), (0.35, 0.62), (0.50, 0.48), (0.45, 0.33), (0.60, 0.20), (0.64, 0.06)],
           lw=LWI * 2.0)


def ficha(ax, x, y, s):
    """Ficha de inspección (portapapeles con lista de chequeo)."""
    _rect(ax, x, y, s, 0.18, 0.04, 0.82, 0.88)
    _rect(ax, x, y, s, 0.38, 0.83, 0.62, 0.95, fc=G2)
    for k, v in enumerate((0.64, 0.44, 0.24)):
        _rect(ax, x, y, s, 0.27, v - 0.05, 0.37, v + 0.05, lw=LWI * 0.8)
        _linea(ax, x, y, s, [(0.44, v), (0.73, v)], lw=LWI * 0.9)
        if k < 2:
            _linea(ax, x, y, s, [(0.285, v), (0.315, v - 0.035), (0.37, v + 0.06)], lw=LWI * 1.3)


def indicador(ax, x, y, s):
    """Medidor semicircular con tres zonas (baja, media y alta)."""
    c = _p(x, y, s, 0.5, 0.22)
    for t0, t1, fc in ((120, 180, G1), (60, 120, G2), (0, 60, G3)):
        ax.add_patch(Wedge(c, 0.44 * s, t0, t1, width=0.14 * s, fc=fc, ec=K, lw=LWI, zorder=Z))
    a = np.deg2rad(55)
    _linea(ax, x, y, s, [(0.5, 0.22), (0.5 + 0.36 * np.cos(a), 0.22 + 0.36 * np.sin(a))], lw=LWI * 1.6)
    _circ(ax, x, y, s, 0.5, 0.22, 0.05, fc=K, lw=0)
    _linea(ax, x, y, s, [(0.04, 0.22), (0.96, 0.22)])


def niveles(ax, x, y, s):
    """Tres barras: baja, media y alta."""
    for (u0, h, fc) in ((0.14, 0.30, G1), (0.40, 0.55, G2), (0.66, 0.82, G3)):
        _rect(ax, x, y, s, u0, 0.08, u0 + 0.20, 0.08 + h, fc=fc)
    _linea(ax, x, y, s, [(0.06, 0.08), (0.94, 0.08)], lw=LWI * 1.3)


def balanza(ax, x, y, s):
    """Comparación entre dos evaluaciones."""
    _poli(ax, x, y, s, [(0.34, 0.05), (0.66, 0.05), (0.56, 0.14), (0.44, 0.14)], fc=G2)
    _linea(ax, x, y, s, [(0.5, 0.14), (0.5, 0.82)], lw=LWI * 1.3)
    _linea(ax, x, y, s, [(0.12, 0.80), (0.88, 0.80)], lw=LWI * 1.3)
    _circ(ax, x, y, s, 0.5, 0.84, 0.045, fc=K, lw=0)
    for u in (0.18, 0.82):
        _linea(ax, x, y, s, [(u, 0.80), (u - 0.13, 0.44)]); _linea(ax, x, y, s, [(u, 0.80), (u + 0.13, 0.44)])
        ax.add_patch(Wedge(_p(x, y, s, u, 0.44), 0.15 * s, 180, 360, fc=G1, ec=K, lw=LWI, zorder=Z))


def check(ax, x, y, s):
    _circ(ax, x, y, s, 0.5, 0.5, 0.42)
    _linea(ax, x, y, s, [(0.29, 0.51), (0.44, 0.34), (0.72, 0.68)], lw=LWI * 2.2)


def mapa(ax, x, y, s):
    """Plano plegado con un marcador de ubicación."""
    _poli(ax, x, y, s, [(0.04, 0.14), (0.35, 0.24), (0.65, 0.14), (0.96, 0.24), (0.96, 0.82), (0.65, 0.72),
                        (0.35, 0.82), (0.04, 0.72)])
    _poli(ax, x, y, s, [(0.35, 0.24), (0.65, 0.14), (0.65, 0.72), (0.35, 0.82)], fc=G1)
    t = np.linspace(np.deg2rad(-35), np.deg2rad(215), 30)
    pts = [(0.62 + 0.15 * np.cos(a), 0.66 + 0.15 * np.sin(a)) for a in t] + [(0.62, 0.36)]
    _poli(ax, x, y, s, pts, fc=G3)
    _circ(ax, x, y, s, 0.62, 0.66, 0.055)


ICONOS = dict(casa=casa, casas=casas, dron=dron, computadora=computadora, base_datos=base_datos,
              red_neuronal=red_neuronal, persona=persona, personas=personas, cuantico=cuantico, grieta=grieta,
              ficha=ficha, indicador=indicador, niveles=niveles, balanza=balanza, check=check, mapa=mapa)


if __name__ == '__main__':   # muestrario
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    n = len(ICONOS); fig = plt.figure(figsize=(n * 14 / 25.4, 22 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, n * 14); ax.set_ylim(0, 22); ax.axis('off')
    for i, (nom, f) in enumerate(ICONOS.items()):
        f(ax, i * 14 + 2, 8, 10)
        ax.text(i * 14 + 7, 3, nom, ha='center', fontsize=5)
    fig.savefig('bn/_muestrario_iconos.png', dpi=600)
    print('ok muestrario')
