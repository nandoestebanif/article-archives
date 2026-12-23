"""Diagramas del artículo en blanco y negro (fotos y máscaras a color). Figs. 1, 3, 5 y 8. Salida: ../finales_bn/.
No toca las versiones en azul (finales_22dic). Todo local."""
import json, sys
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyArrowPatch
from matplotlib.collections import PolyCollection
from matplotlib import colors

B = Path(r'E:\Projects\deep learning\SOCIS')
OUT = B / 'Paper/figuras/finales_bn'; OUT.mkdir(exist_ok=True)
PRED = B / 'Para_Colab/runs_local/elementos_var/predicciones_figuras'
sys.path.insert(0, str(B / 'Paper/figuras/metodos_CEJ'))
import iconos_bn as IC
MM = 1 / 25.4
K, G = 'black', '#595959'
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})


def lienzo(alto, ancho=165):
    fig, ax = plt.subplots(figsize=(ancho * MM, alto * MM)); ax.set_xlim(-0.5, ancho + 0.5); ax.set_ylim(0, alto); ax.axis('off')
    return fig, ax


def caja(ax, x, y, w, h, t, sub=None, fc='white', tam=7.6, ls='-'):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=K, lw=0.8, ls=ls, zorder=1))
    if sub:
        ax.text(x + w / 2, y + h * 0.66, t, ha='center', va='center', fontsize=tam, fontweight='bold', color=K, zorder=3, linespacing=1.05)
        ax.text(x + w / 2, y + h * 0.28, sub, ha='center', va='center', fontsize=6.4, color=K, zorder=3, linespacing=1.1)
    else:
        ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=tam, fontweight='bold', color=K, zorder=3, linespacing=1.1)


def flecha(ax, a, b, ls='-', rad=0.0, lw=0.8):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=7, color=K, lw=lw, ls=ls, zorder=2,
                                 connectionstyle=f'arc3,rad={rad}', shrinkA=0, shrinkB=0))


def guardar(fig, nombre):
    fig.savefig(OUT / f'{nombre}.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
    fig.savefig(OUT / f'{nombre}.svg', bbox_inches='tight', pad_inches=0.04); plt.close(fig)


def pasos(ax, lista, y0, h, sep=5, x0=0, ancho=165, icono=12):
    n = len(lista); w = (ancho - sep * (n - 1)) / n
    for i, (t, sub, ic) in enumerate(lista):
        x = x0 + i * (w + sep)
        caja(ax, x, y0, w, h, t)
        ax.text(x + w / 2, y0 - 2.2, sub, ha='center', va='top', fontsize=6.8, color=K, linespacing=1.15)
        IC.ICONOS[ic](ax, x + w / 2 - icono / 2, y0 + h + 2.5, icono)
        if i < n - 1: flecha(ax, (x + w, y0 + h / 2), (x + w + sep, y0 + h / 2))
    return w


# ---------------------------------------------------------------- Fig. 1: fases
fig, ax = lienzo(52)
w = pasos(ax, [('Planificación', 'área y alcance', 'mapa'), ('Obtención\nde datos', '3 bases de datos', 'dron'),
               ('Modelos', 'elementos y\npatologías', 'red_neuronal'), ('Protocolo', 'índice con\nel experto', 'ficha'),
               ('Validación', '3 partes', 'balanza')], y0=25, h=12)
paso = w + 5
flecha(ax, (3 * paso + w / 2, 13), (2 * paso + w / 2, 13), ls=(0, (4, 2)), rad=-0.3)
ax.text(2.5 * paso + w / 2, 4, 'las correcciones se guardan para reentrenar (trabajo futuro)', ha='center', fontsize=6.6, style='italic', color=K)
guardar(fig, 'Fig01_fases')

# ---------------------------------------------------------------- Fig. 3: bases de datos
foto1 = cv2.cvtColor(cv2.imread(str(PRED / 'E022_DSC00761_foto.jpg')), cv2.COLOR_BGR2RGB)
foto2 = cv2.cvtColor(cv2.imread(str(B / '99_Archivo/Grietas_fase_anterior/prueba_campo_grietas/imagenes/G05_20260910_111713.jpg')), cv2.COLOR_BGR2RGB)


def recorte(a, asp):
    h, w_ = a.shape[:2]
    if w_ / h > asp: nw = int(h * asp); x0 = (w_ - nw) // 2; return a[:, x0:x0 + nw]
    nh = int(w_ / asp); y0 = (h - nh) // 2; return a[y0:y0 + nh]


Gj = json.load(open(B / 'Data/de_5090_18dic/para_laptop_18dic/4_terreno/huellas_candidatas.geojson', encoding='utf-8'))
fig, ax = lienzo(60)
w, IW, IH = 165 / 3, 46, 34
for i, (t, sub) in enumerate((('BD-1: fachadas', '307 fotos anotadas'), ('BD-2: patologías', 'grietas, humedad, acero'),
                              ('BD-3: terreno', 'ortofoto, MDS, MDT y suelo'))):
    x = i * w; xi, yi = x + (w - IW) / 2, 20
    caja(ax, xi, 2, IW, 11, t, sub, tam=7.4)
    flecha(ax, (x + w / 2, yi - (4.5 if i == 2 else 0)), (x + w / 2, 13.2))
    if i < 2:
        ax.imshow(recorte((foto1, foto2)[i], IW / IH), extent=(xi, xi + IW, yi, yi + IH), interpolation='lanczos', zorder=2)
    else:
        polys, vals = [], []
        for f in Gj['features']:
            g = f['geometry']; cs = g['coordinates'][0] if g['type'] == 'Polygon' else g['coordinates'][0][0]
            a = np.array(cs)[:, :2]; p = f['properties'].get('pendiente_terreno_pct')
            polys.append(np.c_[a[:, 1], -a[:, 0]]); vals.append(p if isinstance(p, (int, float)) else np.nan)
        allp = np.vstack(polys); mn, mx = allp.min(0), allp.max(0); esc = min(IW / (mx[0] - mn[0]), IH / (mx[1] - mn[1])) * 0.96
        off = np.array([xi + (IW - (mx[0] - mn[0]) * esc) / 2, yi + (IH - (mx[1] - mn[1]) * esc) / 2])
        cm_ = colors.LinearSegmentedColormap.from_list('g', ['#D9D9D9', '#8C8C8C', '#000000'])
        fc = [cm_(min(v / 60, 1)) if not np.isnan(v) else (1, 1, 1, 1) for v in vals]
        ax.add_collection(PolyCollection([(p - mn) * esc + off for p in polys], facecolors=fc, edgecolors='#404040', linewidths=0.15, zorder=2))
        for k in range(30): ax.add_patch(Rectangle((xi + 14 + k * 0.6, yi - 3), 0.62, 1.4, fc=cm_(k / 30), ec='none', zorder=3))
        ax.text(xi + 13, yi - 2.3, 'pendiente 0 %', fontsize=5.8, ha='right', va='center')
        ax.text(xi + 33, yi - 2.3, '≥ 60 %', fontsize=5.8, ha='left', va='center')
    ax.add_patch(Rectangle((xi, yi), IW, IH, fc='none', ec=K, lw=0.6, zorder=4))
ax.set_ylim(0, 56)
guardar(fig, 'Fig03_fuentes_datos')

# ---------------------------------------------------------------- Fig. 5 (b): modelo A
STEM = 'DJI_20260626103044_0202_V'
PALETA = {1: '#F4A261', 2: '#E9C46A', 3: '#D62828', 4: '#3A86FF', 5: '#2A9D8F', 6: '#8338EC'}
NOMBRES = {1: 'muro', 2: 'muro ligero', 3: 'columna', 4: 'viga o banda', 5: 'ventana', 6: 'puerta'}
foto = cv2.cvtColor(cv2.imread(str(PRED / f'{STEM}_foto.jpg')), cv2.COLOR_BGR2RGB)
pred = cv2.imread(str(PRED / f'{STEM}_pred.png'), 0)
mezcla = (foto * 0.35).astype(np.uint8)
for c, hx in PALETA.items():
    rgb = np.array([int(hx[i:i + 2], 16) for i in (1, 3, 5)]); mezcla[pred == c] = (0.25 * foto[pred == c] + 0.75 * rgb).astype(np.uint8)

fig, ax = lienzo(66)
N, W, sep, Y0, H = 6, 23.5, 4.8, 30, 11


def imagen(a, x, y, w_):
    h = w_ * a.shape[0] / a.shape[1]; ax.imshow(a, extent=(x, x + w_, y, y + h), zorder=2, interpolation='lanczos')
    ax.add_patch(Rectangle((x, y), w_, h, fc='none', ec=K, lw=0.6, zorder=3)); return h


XS = [i * (W + sep) for i in range(N)]
for i, (t, sub) in enumerate((('Foto', 'lado mayor 1024 px;\nrecortes 518 × 518'), ('Parches', '14 × 14 píxeles\n+ posición'),
                              ('Bloques 1–8', 'congelados'), ('Bloques 9–12', 'se ajustan\n(tasa $1×10^{-5}$)'),
                              ('Cabeza', 'conv 3×3 → 256\nconv 1×1 → 7'), ('Máscara', '7 clases\npor píxel'))):
    x = XS[i]
    caja(ax, x, Y0, W, H, t, fc='#D9D9D9' if i == 3 else 'white', tam=7)
    ax.text(x + W / 2, Y0 - 2, sub, ha='center', va='top', fontsize=6.1, linespacing=1.15)
    if i < N - 1: flecha(ax, (x + W, Y0 + H / 2), (x + W + sep, Y0 + H / 2))
YI = Y0 + H + 3
imagen(foto, XS[0] + 1, YI, 21)
h2 = imagen(foto, XS[1] + 1, YI, 21)
for k in range(1, 8):
    ax.plot([XS[1] + 1 + 21 * k / 8] * 2, [YI, YI + h2], color='white', lw=0.5, zorder=4)
    ax.plot([XS[1] + 1, XS[1] + 22], [YI + h2 * k / 8] * 2, color='white', lw=0.5, zorder=4)
for i, fc in ((2, 'white'), (3, '#D9D9D9')):
    for k in range(4): ax.add_patch(Rectangle((XS[i] + 2 + k * 1.6, YI + 1 + k * 1.6), 15, 9, fc=fc, ec=K, lw=0.7, zorder=3 + k))
for k, txt in enumerate(('3×3', '1×1')):
    caja(ax, XS[4] + 2 + k * 11.5, YI + 4, 8, 9, txt, tam=6)
flecha(ax, (XS[4] + 10, YI + 8.5), (XS[4] + 13.5, YI + 8.5))
imagen(mezcla, XS[5] + 1, YI, 21)
for k, (c, hx) in enumerate(PALETA.items()):
    xl = 3 + k * 27
    ax.add_patch(Rectangle((xl, 12.4), 2.4, 2.4, fc=hx, ec=K, lw=0.3)); ax.text(xl + 3.4, 13.6, NOMBRES[c], fontsize=6.2, va='center')
ax.text(82.5, 7.4, 'Tres entrenamientos (semillas); se suman las probabilidades de la foto y de su espejo.', fontsize=6.3, ha='center')
ax.text(82.5, 3.2, 'Pérdida: entropía cruzada ponderada (columna × 2; viga o banda × 2,5) + Dice, sin los píxeles 255.', fontsize=6.3, ha='center')
guardar(fig, '_fig5b')

# ---------------------------------------------------------------- Fig. 8: proceso (a) e índice (b)
fig, ax = lienzo(46)
pasos(ax, [('Foto', 'de la fachada', 'casa'), ('Modelos', 'elementos\ny daños', 'red_neuronal'),
           ('Indicadores', 'pisos, ejes\ny medidas', 'indicador'), ('Experto', 'revisa, corrige\ny completa (b)', 'persona')],
      y0=15, h=12, sep=9, icono=11)
ax.text(-0.5, 45, '(a)', fontsize=8.5, fontweight='bold', va='top')
guardar(fig, '_fig8a')

fig, ax = lienzo(76)
for i, (t, l, ic) in enumerate((('UAV y ortofoto', 'P4 · P6 · P9', 'dron'), ('Modelos (fotos)', 'P1 · P7 · P10 · P11', 'red_neuronal'),
                                ('Inspector', 'P2 · P5 · confirma', 'persona'), ('Croquis tipo y norma', 'P3 · P8', 'ficha'))):
    y = 54.5 - i * 14.4
    IC.ICONOS[ic](ax, 0, y + 1.5, 9)
    caja(ax, 11, y, 34, 12, t, l, tam=6.8)
    flecha(ax, (45, y + 6), (55, 37 + (1.5 - i) * 3))
caja(ax, 55, 26, 32, 22, '11 parámetros\nclase A–D', tam=8)
ax.text(71, 21, 'si falta un dato:\nrango de clases', ha='center', va='center', fontsize=6.6, linespacing=1.1)
flecha(ax, (87, 37), (95, 37))
caja(ax, 95, 26, 30, 22, 'Iv = Σ K·W', tam=8.5)
ax.text(110, 21, 'Iv mín – Iv máx (0 a 100)\ncortes 15 y 35', ha='center', va='center', fontsize=6.6, linespacing=1.1)
for i, (t, l) in enumerate((('Clase', 'baja · media · alta'), ('Parcial', 'rango en una clase'), ('No determinable', 'rango entre clases'))):
    y = 50 - i * 14
    caja(ax, 133, y, 32, 12, t, l, tam=7.2)
    flecha(ax, (125, 37), (133, y + 6))
for x, t in ((22, 'Fuente del dato'), (71, 'Clase por parámetro'), (110, 'Índice'), (149, 'Resultado')):
    ax.text(x, 70, t, ha='center', fontsize=7.5, fontweight='bold')
caja(ax, 0, 1, 165, 9, 'x')
ax.texts[-1].remove()
ax.text(82.5, 5.5, 'Alertas aparte: talud o muro de contención dañado, grietas ≥ 3 mm, desplomes, acero con pérdida de sección',
        ha='center', va='center', fontsize=6.6, zorder=3)
ax.text(-0.5, 75.5, '(b)', fontsize=8.5, fontweight='bold', va='top')
guardar(fig, '_fig8b')

from PIL import Image


def apilar(partes, nombre, sep=50):
    ims = [Image.open(OUT / p).convert('RGB') for p in partes]; W_ = max(i.width for i in ims)
    c = Image.new('RGB', (W_, sum(i.height for i in ims) + sep * (len(ims) - 1)), 'white'); y = 0
    for i in ims: c.paste(i, ((W_ - i.width) // 2, y)); y += i.height + sep
    c.save(OUT / nombre, dpi=(300, 300))


apilar(['_fig8a.png', '_fig8b.png'], 'Fig_proceso_indice.png')
print('ok')
