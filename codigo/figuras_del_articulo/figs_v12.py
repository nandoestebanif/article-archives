"""Figuras nuevas de la v12 (23-dic-2026), según el tribunal de figuras (Paper/tribunal_figuras_23dic/VEREDICTO_figuras.md):
- Fig_proceso_indice: (a) proceso con el experto (4 pasos) + (b) cálculo del índice (Fig_indice.png). Reemplaza las Figs. 10 y 11 de la v11.
- Fig_piloto_pendiente: (a) mapa del piloto (Fig12_piloto_huellas.png) + (b) histograma de la pendiente de las 352 viviendas.
- Fig_intervalos_indice: Iv mín–máx de las 18 evaluaciones con cortes 15/35 y 20/40 (reemplaza la Tabla 12 en el texto).
Estilo «A degradado», Arial, poco texto. Todo local, sin fotos."""
import sys, json, csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
from PIL import Image
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Paper\figuras\metodos_CEJ')
import iconos_bn as IC

B = Path(r'E:\Projects\deep learning\SOCIS')
OUT = B / 'Paper/figuras/finales_22dic'
MM = 1 / 25.4
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
DEG4 = ['#DCE7F2', '#A9C3DE', '#5B87B6', '#1F4E79']


def icono(ax, nombre, x, y, s):
    np_, nl = len(ax.patches), len(ax.lines)
    IC.ICONOS[nombre](ax, x, y, s)
    for pa in ax.patches[np_:]:
        pa.set_edgecolor(AZ)
        if pa.get_facecolor()[:3] != (1.0, 1.0, 1.0): pa.set_facecolor(AZ + '55')
    for li in ax.lines[nl:]: li.set_color(AZ)


def apilar(partes, salida, sep=60):
    """Apila PNG verticalmente con su letra (a), (b) arriba a la izquierda."""
    ims = [Image.open(p).convert('RGB') for p in partes]
    W = max(i.width for i in ims)
    lienzo = Image.new('RGB', (W, sum(i.height for i in ims) + sep * (len(ims) - 1)), 'white'); y = 0
    for i in ims:
        lienzo.paste(i, ((W - i.width) // 2, y)); y += i.height + sep
    lienzo.save(salida, dpi=(300, 300))


def letra(fig, l):
    fig.text(0.003, 0.995, l, ha='left', va='top', fontsize=8.5, fontweight='bold', color=TXT)


# ---------------------------------------------------------------- (1) proceso + índice
pasos = [('Foto', 'de la fachada', 'casa'), ('Modelos', 'elementos\ny daños', 'red_neuronal'),
         ('Indicadores', 'pisos, ejes\ny medidas', 'indicador'), ('Experto', 'revisa, corrige\ny completa (b)', 'persona')]
alto, y0, h = 44, 15, 12
fig, ax = plt.subplots(figsize=(165 * MM, alto * MM)); ax.set_xlim(-0.5, 166.5); ax.set_ylim(0, alto); ax.axis('off')
w, punta = 166 / 4, 4.5
for i, (t, linea, ic) in enumerate(pasos):
    x = i * w
    pts = [(x, y0), (x + w - punta, y0), (x + w, y0 + h / 2), (x + w - punta, y0 + h), (x, y0 + h)]
    if i: pts.append((x + punta, y0 + h / 2))
    ax.add_patch(Polygon(pts, closed=True, fc=DEG4[i], ec='white', lw=2.4, zorder=1))
    ax.text(x + w / 2 + (punta / 2 if i else 0) - 1.5, y0 + h / 2, t, ha='center', va='center', fontsize=8, fontweight='bold',
            color='white' if i >= 2 else AZ)
    ax.text(x + w / 2, y0 - 2.5, linea, ha='center', va='top', fontsize=7.2, color=TXT, linespacing=1.15)
    icono(ax, ic, x + w / 2 - 5.5, y0 + h + 3, 11)
ax.text(-0.5, alto - 1, '(a)', ha='left', va='top', fontsize=8.5, fontweight='bold', color=TXT)
fig.savefig(OUT / '_v12_proceso_a.png', dpi=300, bbox_inches='tight', pad_inches=0.04); plt.close(fig)
im = Image.open(OUT / 'Fig_indice.png'); fig = plt.figure(figsize=(im.width / 300, im.height / 300), dpi=300)
fig.figimage(np.asarray(im), 0, 0); letra(fig, '(b)')
fig.savefig(OUT / '_v12_proceso_b.png', dpi=300); plt.close(fig)
apilar([OUT / '_v12_proceso_a.png', OUT / '_v12_proceso_b.png'], OUT / 'Fig_proceso_indice.png')

# ---------------------------------------------------------------- (2) mapa del piloto + histograma de pendiente
G = json.load(open(B / 'Data/de_5090_18dic/para_laptop_18dic/4_terreno/huellas_candidatas.geojson', encoding='utf-8'))
P = [f['properties'] for f in G['features'] if isinstance(f['properties'].get('pendiente_terreno_pct'), (int, float))]
v = np.array([p['pendiente_terreno_pct'] for p in P]); dud = np.array([bool(p['incierto']) for p in P])
assert len(v) == 352, len(v)
bins = np.arange(0, max(100, v.max()) + 5, 5)
fig, ax = plt.subplots(figsize=(165 * MM, 46 * MM))
h1, _ = np.histogram(v[~dud], bins); h2, _ = np.histogram(v[dud], bins)
ax.bar(bins[:-1], h1, width=5, align='edge', color='#5B87B6', ec='white', lw=0.5, label='vivienda')
ax.bar(bins[:-1], h2, width=5, bottom=h1, align='edge', color='#DCE7F2', ec='#8FB1D3', lw=0.5, label='marcada para revisión')
for c, txt in ((30, f'> 30 %: {np.mean(v > 30) * 100:.0f} %'), (50, f'> 50 %: {np.mean(v > 50) * 100:.0f} %')):
    ax.axvline(c, color=TXT, lw=0.8, ls='--'); ax.text(c + 1, ax.get_ylim()[1] * 0.93, txt, fontsize=7, color=TXT, va='top')
ax.set_xlabel('Pendiente del terreno alrededor de la vivienda (%)', fontsize=7.5, color=TXT)
ax.set_ylabel('Viviendas', fontsize=7.5, color=TXT)
ax.tick_params(labelsize=7, colors=TXT); ax.set_xlim(0, bins[-1])
for s in ('top', 'right'): ax.spines[s].set_visible(False)
ax.legend(fontsize=7, frameon=False, loc='upper right')
ax.text(0.99, 0.62, f'n = {len(v)}; mediana {np.median(v):.0f} %', transform=ax.transAxes, ha='right', fontsize=7, color=GRIS)
letra(fig, '(b)')
fig.savefig(OUT / '_v12_pendiente_b.png', dpi=300, bbox_inches='tight', pad_inches=0.04); plt.close(fig)
im = Image.open(OUT / 'Fig12_piloto_huellas.png'); fig = plt.figure(figsize=(im.width / 300, im.height / 300), dpi=300)
fig.figimage(np.asarray(im), 0, 0); letra(fig, '(a)')
fig.savefig(OUT / '_v12_pendiente_a.png', dpi=300); plt.close(fig)
apilar([OUT / '_v12_pendiente_a.png', OUT / '_v12_pendiente_b.png'], OUT / 'Fig_piloto_pendiente.png')

# ---------------------------------------------------------------- (3) intervalos del índice de las 18 evaluaciones
R = [r for r in csv.DictReader(open(B / 'Data/Campo_17dic/evaluaciones_campo_17dic.csv', encoding='utf-8-sig')) if r['es_prueba'] == 'no']
E = [(f'E{k:02d}', float(r['ivn_min']), float(r['ivn_max']), r['clase'] == 'INCOMPLETA') for k, r in enumerate(R, 1)]
E.sort(key=lambda e: ((e[1] + e[2]) / 2, e[3]))
fig, ax = plt.subplots(figsize=(165 * MM, 78 * MM))
ax.axvspan(0, 15, color='#F3F7FB', zorder=0); ax.axvspan(15, 35, color='#E3ECF6', zorder=0); ax.axvspan(35, 100, color='#CCDCEC', zorder=0)
for x, t in ((7.5, 'baja'), (25, 'media'), (67.5, 'alta')):
    ax.text(x, len(E) + 0.35, t, ha='center', va='bottom', fontsize=7.2, color=AZ, fontweight='bold')
for c in (15, 35): ax.axvline(c, color=AZ, lw=0.9, zorder=1)
for c in (20, 40): ax.axvline(c, color=GRIS, lw=0.8, ls='--', zorder=1)
for i, (n, a, b, inc) in enumerate(E):
    col = GRIS if inc else AZ
    if b - a < 0.5:
        ax.plot(a, i, 'o', ms=4, color=col, zorder=3)
    else:
        ax.plot([a, b], [i, i], color=col, lw=2.2 if not inc else 1.4, ls='-' if not inc else (0, (2, 1.2)), solid_capstyle='butt', zorder=2)
        ax.plot([a, b], [i, i], '|', ms=6, color=col, zorder=3)
ax.set_yticks(range(len(E))); ax.set_yticklabels([e[0] for e in E], fontsize=6.8, color=TXT)
ax.set_xlim(0, 100); ax.set_ylim(-0.7, len(E) + 1.2)
ax.set_xlabel('Índice de vulnerabilidad Iv (0 a 100)', fontsize=7.5, color=TXT); ax.tick_params(axis='x', labelsize=7, colors=TXT)
ax.tick_params(axis='y', length=0)
for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
from matplotlib.lines import Line2D
ley = [Line2D([], [], color=AZ, lw=0.9, label='cortes 15 y 35'), Line2D([], [], color=GRIS, lw=0.8, ls='--', label='cortes 20 y 40'),
       Line2D([], [], color=AZ, marker='o', ls='', ms=4, label='índice único'), Line2D([], [], color=AZ, lw=2.2, label='rango (dato faltante)'),
       Line2D([], [], color=GRIS, lw=1.4, ls=(0, (2, 1.2)), label='ficha incompleta')]
if not any(e[3] for e in E): ley = ley[:-1]          # sin fichas incompletas
ax.legend(handles=ley, fontsize=6.6, frameon=True, framealpha=0.95, edgecolor='none', loc='lower right', ncol=1)
fig.savefig(OUT / 'Fig_intervalos_indice.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig_intervalos_indice.svg', bbox_inches='tight', pad_inches=0.04)
print('ok', [e[0] for e in E])
