"""Arma un set de humedad desde dacl10k (copia local Voxel51 en Data/Externos/Acero/dacl10k/voxel51_hf).
Humedad = Wetspot (mancha húmeda) + Efflorescence (salitre). Imágenes de PUENTES de concreto: sirven para preentrenar, no para medir.
Licencia: el dacl10k original es CC BY-NC 4.0 (la copia de Voxel51 dice CC BY 4.0): usar como no comercial y citar Flotzinger et al., WACV 2024.
Salida: runs_local/humedad_dacl/{img,mask}/<nombre>  (máscara: 0 sano, 1 humedad), lado mayor 1024, y lista.csv con split y fuente.
También agrega negativos (fotos de dacl10k sin humedad) en igual número, para que no marque todo como mancha.
Uso: python preparar_humedad_dacl.py [--max N]
"""
import json, csv, random, sys
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent
D = B.parent / 'Data' / 'Externos' / 'Acero' / 'dacl10k' / 'voxel51_hf'
O = B / 'runs_local' / 'humedad_dacl'
for s in ('img', 'mask'): (O / s).mkdir(parents=True, exist_ok=True)
HUM = {'Wetspot', 'Efflorescence'}
LADO = 1024
maxn = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 10 ** 9
random.seed(0)

muestras = json.load(open(D / 'samples.json', encoding='utf-8'))['samples']
con, sin = [], []
for s in muestras:
    split = next((t for t in s.get('tags', []) if t in ('train', 'validation')), None)
    if split is None: continue                        # testdev no trae anotación
    ps = (s.get('semseg_ground_truth_filled') or {}).get('polylines', [])
    (con if any(p.get('label') in HUM for p in ps) else sin).append((s, ps, split))
random.shuffle(sin)
sin = sin[:len(con)]
filas = []
for s, ps, split in (con + sin)[:maxn * 2 if maxn < 10 ** 9 else None]:
    ruta = D / s['filepath']
    im = cv2.imdecode(np.fromfile(str(ruta), np.uint8), 1)
    if im is None: continue
    H, W = im.shape[:2]
    m = np.zeros((H, W), np.uint8)
    for p in ps:
        if p.get('label') not in HUM: continue
        for anillo in p['points']:
            pts = (np.array(anillo, np.float32) * [W, H]).astype(np.int32)
            if len(pts) >= 3: cv2.fillPoly(m, [pts], 1)
    e = LADO / max(H, W)
    if e < 1:
        im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
        m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)
    k = s['name']
    cv2.imwrite(str(O / 'img' / f'{k}.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(O / 'mask' / f'{k}.png'), m)
    filas.append([k, split, 'humedad' if m.any() else 'negativo', round(float(m.mean()), 4)])
with open(O / 'lista.csv', 'w', newline='', encoding='utf-8') as h:
    w = csv.writer(h); w.writerow(['nombre', 'split', 'tipo', 'fraccion_humedad']); w.writerows(filas)
print(len(filas), 'imágenes ·', sum(f[2] == 'humedad' for f in filas), 'con humedad ·', sum(f[1] == 'validation' for f in filas), 'de validación')
