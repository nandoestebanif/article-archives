"""Figura 2: ubicación del área de estudio, armada con recortes del plano U-01 (entrega BCH, 14-dic-2026).
Se usan el panel principal (ortofoto con el ámbito del estudio, escala gráfica y norte) SIN los números de coordenadas
del marco, y tres recuadros (nacional, departamento, distrito). No se usan el cuadro de datos técnicos (centroide UTM),
ni el rótulo con nombres. 22-dic-2026. Todo local."""
from pathlib import Path
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt

Image.MAX_IMAGE_PIXELS = None
B = Path(r'E:\Projects\deep learning\SOCIS')
im = Image.open(B / r'Data/Ubicacion_BCH_entrega/MAPAS - PNG/U-01 UBICACION LOCALIZACION A2 BCH.png').convert('RGB')
F = 6   # coordenadas medidas sobre una miniatura a 1/6
CAJAS = {'main': (49, 62, 786, 631), 'p1': (810, 46, 1138, 181), 'p2': (810, 201, 1138, 346), 'p3': (810, 367, 1138, 498), 'p4': (810, 514, 1138, 646)}
ROT = {'p1': 'Perú', 'p2': 'Departamento de Lima', 'p3': 'Provincia de Lima', 'p4': 'Distrito de Lurigancho'}
rec = {k: np.array(im.crop(tuple(v * F for v in c))) for k, c in CAJAS.items()}
OUT = B / 'Paper/figuras/finales_22dic'
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
am = rec['main'].shape[0] / rec['main'].shape[1]
asp = np.mean([rec[k].shape[1] / rec[k].shape[0] for k in ROT]); g = 1.5
Wm = (165 - 2.5 + asp * 3 * g / 4) / (1 + asp * am / 4); Hm = Wm * am; hp = (Hm - 3 * g) / 4; wp = 165 - Wm - 2.5
fig, ax = plt.subplots(figsize=(165 / 25.4, Hm / 25.4)); ax.set_xlim(0, 165); ax.set_ylim(0, Hm); ax.axis('off')
ax.imshow(rec['main'], extent=(0, Wm, 0, Hm), interpolation='lanczos')
y = Hm
for k in ROT:
    y -= hp; a = rec[k]; h, w = a.shape[:2]; r = wp / hp
    if w / h > r: nw = int(h * r); a = a[:, (w - nw) // 2:(w - nw) // 2 + nw]
    else: nh = int(w / r); a = a[(h - nh) // 2:(h - nh) // 2 + nh]
    ax.imshow(a, extent=(Wm + 2.5, 165, y, y + hp), interpolation='lanczos')
    ax.text(Wm + 3.3, y + hp - 1.6, ROT[k], fontsize=6.5, fontweight='bold', color='#1F2937', va='center',
            bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='none', alpha=0.9))
    y -= g
fig.savefig(OUT / 'Fig02_ubicacion.png', dpi=300, bbox_inches='tight', pad_inches=0.02)
print('ok', round(Hm, 1), 'mm de alto')
