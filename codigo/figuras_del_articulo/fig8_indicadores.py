"""Figura 8: del modelo a los indicadores. 22-dic-2026. Todo local.
(a)-(c) foto 0202 del UAV (predicha por el modelo A de la partición que NO la vio): máscara, pisos y ejes de columna,
paños de muro confinados, calculados con el mismo código del servidor (conteo_elementos.py).
(d) medidas en cm de la pared medida con wincha (foto 20261101_083029; resultados de PRUEBA DIMENSIONES/final_083029.json)."""
import sys, json
from pathlib import Path
import numpy as np, cv2
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
sys.path.insert(0, r'E:\Projects\deep learning\SOCIS\Data\de_5090_18dic\para_laptop_18dic\1_pesos_servidor\py')
import conteo_elementos as ce

B = Path(r'E:\Projects\deep learning\SOCIS')
P = B / 'Para_Colab/runs_local/elementos_var/predicciones_figuras'
OUT = B / 'Paper/figuras/finales_22dic'
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT, ROJO = '#1F4E79', '#6B7280', '#1F2937', '#D62828'
PAL = {1: '#F4A261', 2: '#E9C46A', 3: '#D62828', 4: '#3A86FF', 5: '#2A9D8F', 6: '#8338EC'}
S = 'DJI_20260626103044_0202_V'
foto = cv2.cvtColor(cv2.imread(str(P / f'{S}_foto.jpg')), cv2.COLOR_BGR2RGB)
pred = cv2.imread(str(P / f'{S}_pred.png'), 0)
m = ce.fachada_principal(pred); ind = ce.indicadores(pred)
print({k: ind[k] for k in ('pisos', 'ejes_columna', 'x_ejes', 'confinado_frac', 'panos')})


def tinte(base, mk, hx, a=0.75):
    rgb = np.array([int(hx[k:k + 2], 16) for k in (1, 3, 5)]); o = base.copy(); o[mk] = ((1 - a) * base[mk] + a * rgb).astype(np.uint8); return o


oscuro = (foto * 0.35).astype(np.uint8)
mask_img = oscuro.copy()
for c, hx in PAL.items(): mask_img = tinte(mask_img, pred == c, hx)
pisos_img = tinte(oscuro, m == ce.BANDA, PAL[4]); pisos_img = tinte(pisos_img, m == ce.COLUMNA, PAL[3])
# paños: confinado (azul) / no confinado (gris)
H, W = m.shape; franja = max(5, W // 100)
n, cc, st, _ = cv2.connectedComponentsWithStats((m == ce.MURO).astype(np.uint8))
panos_img = oscuro.copy()
for k in range(1, n):
    x, y, w, h, a = st[k]
    if a < 0.005 * H * W: continue
    izq = m[y:y + h, max(0, x - franja):x]; der = m[y:y + h, x + w:min(W, x + w + franja)]; arr = m[max(0, y - franja):y, x:x + w]
    ok = all(z.size and (z == v).mean() > 0.3 for z, v in ((izq, ce.COLUMNA), (der, ce.COLUMNA), (arr, ce.BANDA)))
    panos_img = tinte(panos_img, cc == k, '#1F4E79' if ok else '#9CA3AF', 0.7)
panos_img = tinte(panos_img, m == ce.COLUMNA, PAL[3], 0.6); panos_img = tinte(panos_img, m == ce.BANDA, PAL[4], 0.6)

# pared medida con wincha (coordenadas leídas de FINAL_1_medidas.jpg, a 2000 px de ancho → ×2 en el original de 4000)
pared = cv2.cvtColor(cv2.imread(str(B / 'PRUEBA DIMENSIONES/fotos/20261101_083029.jpg')), cv2.COLOR_BGR2RGB)
R = json.load(open(B / 'PRUEBA DIMENSIONES/resultados/final_083029.json'))['res']
MED = [(45, 243, 420, R['col_izq'], 45), (242, 1528, 300, R['muro'], 290), (1548, 1678, 420, R['col_der'], 27)]

Hp, G = 30, 1.67
pared = pared[:int(0.86 * pared.shape[0]), :3650]
W4 = Hp * pared.shape[1] / pared.shape[0]; W3 = (165 - W4 - 3 * G) / 3
ANCHOS = [W3, W3, W3, W4]; XS = [0, W3 + G, 2 * (W3 + G), 3 * (W3 + G)]
fig, ax = plt.subplots(figsize=(165 / 25.4, 48 / 25.4)); ax.set_xlim(0, 165); ax.set_ylim(0, 48); ax.axis('off')
TIT = [('Máscara', 'modelo A'), ('Pisos y ejes', f"{ind['pisos']} pisos · {ind['ejes_columna']} ejes"),
       ('Paños confinados', f"{round(100 * ind['confinado_frac'])} % del muro"), ('Medidas en cm', 'error de 1 a 5 % (wincha)')]


def panel(j, img, recorte_y=None):
    x = XS[j]; y = 9; Wp = ANCHOS[j]
    a = img; h, w = a.shape[:2]; asp = Wp / Hp
    if w / h > asp + 1e-3: nw = int(h * asp); x0 = (w - nw) // 2; a = a[:, x0:x0 + nw]; off = (x0, 0)
    elif w / h < asp - 1e-3: nh = int(w / asp); y0 = (h - nh) // 2; a = a[y0:y0 + nh]; off = (0, y0)
    else: off = (0, 0)
    ax.imshow(a, extent=(x, x + Wp, y, y + Hp), interpolation='lanczos', zorder=1)
    ax.add_patch(Rectangle((x, y), Wp, Hp, fc='none', ec='#9CA3AF', lw=0.4, zorder=3))
    t, l = TIT[j]
    ax.text(x + Wp / 2, 44.5, t, ha='center', va='center', fontsize=8, fontweight='bold', color=AZ)
    ax.text(x + Wp / 2, 4.5, l, ha='center', va='center', fontsize=7.2, color=TXT)
    return x, y, a.shape, off


panel(0, mask_img)
x1, y1, shp, off = panel(1, pisos_img)
sx = ANCHOS[1] / shp[1]
for k, xe in enumerate(ind['x_ejes']):
    xx = x1 + (xe - off[0]) * sx
    if x1 < xx < x1 + ANCHOS[1]:
        ax.plot([xx, xx], [y1 + 0.5, y1 + Hp - 0.5], color='white', lw=0.9, ls=(0, (3, 2)), zorder=4)
        ax.text(xx, y1 + Hp - 2.6, str(k + 1), ha='center', va='center', fontsize=6.5, color='white', fontweight='bold', zorder=5,
                bbox=dict(boxstyle='circle,pad=0.15', fc=AZ, ec='none'))
panel(2, panos_img)
x3, y3, shp3, off3 = panel(3, pared)
s3 = ANCHOS[3] / shp3[1]
for xa, xb, yy, cm, wincha in MED:
    X0, X1, Y = x3 + (2 * xa - off3[0]) * s3, x3 + (2 * xb - off3[0]) * s3, y3 + Hp - (2 * yy - off3[1]) * s3
    ax.plot([X0, X1], [Y, Y], color='white', lw=0.9, zorder=4, solid_capstyle='butt')
    for xx in (X0, X1): ax.plot([xx, xx], [Y - 1.1, Y + 1.1], color='white', lw=0.9, zorder=4)
    ax.text((X0 + X1) / 2, Y + 2.2, f'{cm:.0f}' if cm > 100 else f'{cm:.1f}'.replace('.', ','), ha='center', va='center', fontsize=6,
            color=TXT, fontweight='bold', zorder=5, bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.9))
fig.savefig(OUT / 'Fig08_indicadores.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig08_indicadores.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
