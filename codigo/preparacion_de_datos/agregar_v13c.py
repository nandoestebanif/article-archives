"""Suma al dataset las fotos nuevas corregidas (v13c) para poder entrenar.

Toma runs_local/_elem_v13c_nuevas/corregidas/<foto>.png (ignora *_respaldo_*.png), las valida y:
  1. copia la foto (img/<foto>.jpg, lado largo 1600) a runs_local/_elem_v9/ds/img/
  2. copia la máscara corregida a runs_local/_elem_v13_borrador/mask/
  3. las agrega a particion_v10.json con un grupo nuevo por ráfaga/casa (plan_anotar_v13c.json → "grupos"),
     repartiendo los grupos en los 5 folds sin mezclar casas (respaldo: particion_v10_antes_v13c.json)
  4. guarda la lista de las 232 fotos originales (originales_232.json) para que evaluar_v13.py compare
     A / v13b / v13c sobre las MISMAS fotos.
Uso: python agregar_v13c.py probar   → solo revisa y cuenta
     python agregar_v13c.py aplicar  → hace los cambios
Después: entrenar_v13.py entrenar 0 1 2 3 4 --salida elementos_v13c   y luego   evaluar_v13.py
"""
import sys, json, shutil
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent; R = B / 'runs_local'
N = R / '_elem_v13c_nuevas'; V13 = R / '_elem_v13_borrador'; IMG = R / '_elem_v9' / 'ds' / 'img'
modo = sys.argv[1] if len(sys.argv) > 1 else 'probar'
plan = json.load(open(R / 'pruebas_v13b_sin_usar' / 'plan_anotar_v13c.json', encoding='utf8'))
grupo_de = {k: i for i, g in enumerate(plan['grupos']) for k in g}
P = json.load(open(V13 / 'particion_v10.json', encoding='utf8'))
orig = V13 / 'originales_232.json'
if not orig.exists():
    json.dump(sorted(P['fold']), open(orig, 'w', encoding='utf8'), indent=0)

listas, malas, actualizar = [], [], []
for f in sorted((N / 'corregidas').glob('*.png')):
    if '_respaldo_' in f.stem: continue
    k = f.stem; im = cv2.imdecode(np.fromfile(str(N / 'img' / f'{k}.jpg'), np.uint8), 1)
    m = cv2.imread(str(f), 0)
    if im is None or m is None: malas.append((k, 'no abre')); continue
    if m.shape != im.shape[:2]: malas.append((k, f'tamaño {m.shape} vs {im.shape[:2]}')); continue
    v = set(np.unique(m).tolist())
    if not v <= {0, 1, 2, 3, 4, 5, 6, 255}: malas.append((k, f'valores {sorted(v)}')); continue
    if k in P['fold']:
        if str(P['grupo'].get(k, '')).startswith('v13c_'): actualizar.append(k)   # ya sumada antes: solo se actualiza la máscara
        else: malas.append((k, 'es una foto original del dataset'))
        continue
    listas.append(k)
print(f'nuevas para sumar: {len(listas)} | ya sumadas (se actualiza la máscara): {len(actualizar)} | con problema: {len(malas)}', malas[:10])
if modo != 'aplicar':
    sys.exit()
for k in actualizar: shutil.copy(N / 'corregidas' / f'{k}.png', V13 / 'mask' / f'{k}.png')
if not listas:
    print('nada nuevo que sumar'); sys.exit()

shutil.copy(V13 / 'particion_v10.json', V13 / 'particion_v10_antes_v13c.json')
cuenta = [sum(1 for s in P['fold'] if P['fold'][s] == f) for f in range(5)]
gfold = {}
for k in sorted(listas, key=lambda k: grupo_de.get(k, 10**6)):
    g = f'v13c_g{grupo_de.get(k, k)}'
    if g not in gfold:
        gfold[g] = int(np.argmin(cuenta))
    P['fold'][k] = gfold[g]; P['grupo'][k] = g; cuenta[gfold[g]] += 1
    shutil.copy(N / 'img' / f'{k}.jpg', IMG / f'{k}.jpg')
    shutil.copy(N / 'corregidas' / f'{k}.png', V13 / 'mask' / f'{k}.png')
    ph = R / '_elem_v9' / 'ds' / 'mask' / f'{k}.png'          # fase7 necesita un archivo aquí: se pone una máscara vacía (todo 255);
    if not ph.exists(): cv2.imwrite(str(ph), np.full(cv2.imread(str(V13 / 'mask' / f'{k}.png'), 0).shape, 255, np.uint8))   # la de verdad es la de v13
json.dump(P, open(V13 / 'particion_v10.json', 'w', encoding='utf8'), indent=1, ensure_ascii=False)
print('agregadas', len(listas), '| fotos por fold ahora:', cuenta)
