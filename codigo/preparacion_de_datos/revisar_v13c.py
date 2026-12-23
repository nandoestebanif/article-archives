"""Hojas para revisar rápido las correcciones v13c: por foto, [foto | corrección | qué cambió respecto del borrador].
Uso: python revisar_v13c.py   → runs_local/_elem_v13c_nuevas/revision/hoja_XX.jpg + resumen.csv
En 'qué cambió': color = clase nueva donde el usuario cambió algo; gris = sin cambios.
"""
import csv
from pathlib import Path
import numpy as np, cv2

N = Path(__file__).resolve().parent / 'runs_local' / '_elem_v13c_nuevas'; OUT = N / 'revision'; OUT.mkdir(exist_ok=True)
COL = {0: (200, 200, 200), 1: (60, 80, 230), 2: (0, 230, 255), 3: (200, 60, 160), 4: (0, 140, 255), 5: (60, 200, 60), 6: (230, 120, 30), 255: (20, 20, 20)}
NOM = {0: 'fondo', 1: 'muro', 2: 'ligero', 3: 'columna', 4: 'banda', 5: 'ventana', 6: 'puerta', 255: 'ignorar'}
fs = sorted(f for f in (N / 'corregidas').glob('*.png') if '_respaldo_' not in f.stem)
filas, tiles = [], []
for f in fs:
    k = f.stem; im = cv2.imdecode(np.fromfile(str(N / 'img' / f'{k}.jpg'), np.uint8), 1)
    c = cv2.imread(str(f), 0); b = cv2.imread(str(N / 'mask' / f'{k}.png'), 0)
    if im is None or c is None or b is None or c.shape != im.shape[:2]:
        filas.append([k, 'ERROR tamaño/archivo']); continue
    o = im.copy()
    for v, cc in COL.items(): o[c == v] = cc
    o = cv2.addWeighted(im, .5, o, .5, 0)
    d = (cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR) * 0.35).astype(np.uint8); ch = c != b
    for v, cc in COL.items(): d[ch & (c == v)] = cc
    cambios = {NOM[v]: int((ch & (c == v)).sum()) for v in COL if (ch & (c == v)).any()}
    filas.append([k, round(100 * ch.mean(), 1), cambios])
    t = np.hstack([cv2.resize(x, (400, int(400 * im.shape[0] / im.shape[1]))) for x in (im, o, d)])
    cv2.rectangle(t, (0, 0), (1200, 22), (0, 0, 0), -1); cv2.putText(t, f'{k}  cambio {100 * ch.mean():.1f}%', (4, 16), 0, .5, (0, 255, 255), 1)
    tiles.append(t)
for i in range(0, len(tiles), 6):
    g = tiles[i:i + 6]; W = 1200; g = [cv2.copyMakeBorder(x, 0, 6, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for x in g]
    cv2.imwrite(str(OUT / f'hoja_{i // 6 + 1:02d}.jpg'), np.vstack(g), [cv2.IMWRITE_JPEG_QUALITY, 75])
with open(OUT / 'resumen.csv', 'w', newline='', encoding='utf-8') as h:
    w = csv.writer(h); w.writerow(['foto', '% cambiado', 'cambios (px por clase nueva)']); w.writerows(filas)
print(len(fs), 'corregidas;', (len(tiles) + 5) // 6, 'hojas en', OUT)
