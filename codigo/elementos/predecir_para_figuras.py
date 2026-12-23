"""Predice fotos de la BD-1 con el modelo A (promedio de las 3 semillas de «ajuste_pesos») usando SIEMPRE el modelo de la
partición que NO vio esa foto. Guarda la máscara (png de índices 0-6) y la foto reducida a 1024 px, para armar figuras.
  python -X utf8 predecir_para_figuras.py STEM [STEM ...]
22-dic-2026. Fotos de casas: no salen de esta PC.
"""
import sys
from pathlib import Path
import numpy as np, cv2, torch
stems_pedidos = sys.argv[1:]; sys.argv = [sys.argv[0]]
import entrenar_elementos_variantes as V
from entrenar_elementos_variantes import Ajuste
RUNS = Path(r'E:\Projects\deep learning\SOCIS\Data\de_5090_18dic\para_laptop_18dic\1b_variantes_elementos\cola_15dic\runs_local\elementos_var')
SEM = {0: 'ajuste_pesos', 1: 'ajuste_pesos_s1', 2: 'ajuste_pesos_s2'}


def cargar_modelo(d):
    m = Ajuste('facebook/dinov2-base'); m.load_state_dict(torch.load(d / 'modelo.pt', map_location='cpu'), strict=False)
    return m.to(V.dev).eval()


@torch.no_grad()
def prob(m, x):
    with torch.autocast('cuda'):
        return m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)

OUT = V.B / 'runs_local' / 'elementos_var' / 'predicciones_figuras'; OUT.mkdir(parents=True, exist_ok=True)
if stems_pedidos == ['--todas']:
    stems_pedidos = sorted(V.stems, key=lambda s: V.FD[s])
CACHE_M = {}
FILAS = []
for s in stems_pedidos:
    f = V.FD[s]; ds = V.Fachadas([s], False); x, y = ds[0]
    im, m = V.cargar(s); h, w = m.shape
    if f not in CACHE_M:
        CACHE_M.clear(); torch.cuda.empty_cache(); CACHE_M[f] = [cargar_modelo(RUNS / n / f'fold{f}') for n in SEM.values()]
    modelos = CACHE_M[f]
    with torch.no_grad():
        p = sum(prob(mo, x[None].to(V.dev)) for mo in modelos)
    pred = p.argmax(1)[0].cpu().numpy()[:h, :w].astype(np.uint8)
    cv2.imwrite(str(OUT / f'{s}_pred.png'), pred)
    cv2.imwrite(str(OUT / f'{s}_ref.png'), m)
    cv2.imwrite(str(OUT / f'{s}_foto.jpg'), cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    v = (m != 255); acc = (pred[v] == m[v]).mean()
    def iou(c):
        a, b = (m == c) & v, (pred == c) & v
        return (a & b).sum() / max((a | b).sum(), 1) if a.sum() > 200 else float('nan')
    FILAS.append((s, f, acc, iou(3), iou(4), int(((m == 3) & v).sum()), int(((m == 4) & v).sum())))
    print(s, 'partición', f, 'acierto %.3f col %.3f viga %.3f' % (acc, iou(3), iou(4)), flush=True)
import csv
with open(OUT / 'por_foto.csv', 'w', newline='', encoding='utf-8') as fh:
    wr = csv.writer(fh); wr.writerow(['stem', 'particion', 'acierto', 'iou_columna', 'iou_viga', 'px_columna', 'px_viga']); wr.writerows(FILAS)
