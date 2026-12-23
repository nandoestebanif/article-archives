"""Evaluación justa: modelo v9 (A) contra modelo v13, los dos medidos contra las MISMAS máscaras v13.

Cada foto se predice con el fold que NO la vio (validación cruzada de cada modelo con su propia partición),
y todo se compara contra las máscaras v13. Además mide cuánto "pinta" cada modelo sobre los muros de contención
(zonas en _elem_v13_borrador/contencion/*.png; ahí lo correcto es fondo, así que menos % = mejor).

Uso: python evaluar_v13.py      → imprime la tabla y guarda runs_local/elementos_v13/evaluacion_justa.json
"""
import sys, json
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent; R = B / 'runs_local'
F = B / 'fase7_local.py'
sys.argv = [str(F), '--runs', str(R / 'elementos_v13' / '_eval')]
g = {'__file__': str(F), '__name__': '__main__'}
exec(compile(F.read_text(encoding='utf-8'), str(F), 'exec'), g)
torch, dev, NC, CL = g['torch'], g['dev'], g['NC'], g['CLASES']
V13 = R / '_elem_v13_borrador'

# máscaras v13 en la caché (misma escala que el entrenamiento)
st = [s for s in g['stems'] if (V13 / 'mask' / f'{s}.png').exists()]
for s in st:
    im, _ = g['cargar'](s)
    m = cv2.imdecode(np.fromfile(str(V13 / 'mask' / f'{s}.png'), np.uint8), 0)
    if m is None: continue
    g['_CACHE'][s] = (im, cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST))
st = [s for s in st if (V13 / 'mask' / f'{s}.png').exists()]
if (V13 / 'originales_232.json').exists():
    _o = set(json.load(open(V13 / 'originales_232.json'))); st = [s for s in st if s in _o]   # comparar siempre sobre las mismas 232
CONT = {}
for f in (V13 / 'contencion').glob('*.png'):
    if f.stem in g['_CACHE']:
        im = g['_CACHE'][f.stem][0]
        z = cv2.imdecode(np.fromfile(str(f), np.uint8), 0)
        CONT[f.stem] = cv2.resize(z, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST) > 0

# particiones: v9 (grupo → fold) y v13 (particion_v10)
p9 = json.load(open(R / 'elementos_modelos_v9' / 'particiones.json'))
fold9 = {s: p9['fold_de'][p9['grupo'][s]] for s in st if s in p9['grupo']}
p13 = json.load(open(V13 / 'particion_v10.json')); fold13 = {s: p13['fold'][s] for s in st if s in p13['fold']}
MODELOS = {'A (v9)': (R / 'elementos_modelos_v9' / 'dinov2' / 'ep40', fold9),
           'v13': (R / 'elementos_v13' / 'dinov2' / 'dinov2' / 'ep40', fold13)}
V13B = R / 'elementos_v13b' / 'dinov2' / 'dinov2' / 'ep40'
if all((V13B / f'fold{f}' / 'modelo.pt').exists() for f in range(5)): MODELOS['v13b (contención=fondo)'] = (V13B, fold13)
V13C = R / 'elementos_v13c' / 'dinov2' / 'dinov2' / 'ep40'
if all((V13C / f'fold{f}' / 'modelo.pt').exists() for f in range(5)): MODELOS['v13c (fotos nuevas)'] = (V13C, fold13)
V13D = R / 'elementos_v13d' / 'dinov2' / 'dinov2' / 'ep40'
if all((V13D / f'fold{f}' / 'modelo.pt').exists() for f in range(5)): MODELOS['v13d (sin fuga)'] = (V13D, fold13)
_c = sorted((R / 'elementos_v13b_m2f' / 'mask2former' / 'mask2former').glob('ep*')); V13M = _c[-1] if _c else R / '_no_hay'
if all((V13M / f'fold{f}' / 'modelo.pt').exists() for f in range(5)): MODELOS['v13b Mask2Former'] = (V13M, fold13)
Clase = g['MODELOS']['dinov2'][0]


def predecir(model, s):
    ds = g['Fachadas']([s], False); x, y = ds[0]; x = x[None].to(dev)
    with torch.no_grad(), torch.autocast(dev.type, enabled=dev.type == 'cuda'):
        p = model.logits(x).float().softmax(1) + model.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
    h, w = g['_CACHE'][s][1].shape
    return p.argmax(1)[0].cpu().numpy()[:h, :w]


res = {}
for nombre, (ruta, fold) in MODELOS.items():
    cm = {k: np.zeros((NC, NC), np.int64) for k in ('todo', 'dron', 'suelo')}; pint, tot = 0, 0
    for f in range(5):
        m = (g['MODELOS']['mask2former'][0] if 'Mask2Former' in nombre else Clase)().to(dev); ck = torch.load(ruta / f'fold{f}' / 'modelo.pt', map_location=dev, weights_only=False)
        m.load_state_dict(ck['model'] if isinstance(ck, dict) and 'model' in ck else ck); m.eval()
        for s in [s for s in st if fold.get(s) == f]:
            pr = predecir(m, s); t = g['_CACHE'][s][1]; k = t != 255
            c = np.bincount(t[k].astype(np.int64) * NC + pr[k], minlength=NC * NC).reshape(NC, NC)
            cm['todo'] += c; cm[g['fuente'](s)] += c
            if s in CONT:
                z = CONT[s] & (t == 0); tot += int(z.sum()); pint += int(((pr >= 1) & (pr <= 6) & z).sum())   # solo donde la verdad es fondo
        del m; torch.cuda.empty_cache()
    r = {}
    for k, c in cm.items():
        iou, miou = g['iou_de'](c); r[k] = {'miou': miou, 'iou': iou}
    r['contencion_pintada_%'] = round(100 * pint / max(tot, 1), 1)
    res[nombre] = r; print(nombre, 'listo', flush=True)

json.dump(res, open(R / 'elementos_v13' / 'evaluacion_justa.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('\n                 ' + '   '.join(f'{n:>8s}' for n in res))
for k in ('todo', 'dron', 'suelo'): print(f'mIoU {k:12s}' + '   '.join(f'{res[n][k]["miou"]:8.3f}' for n in res))
for c in CL: print(f'  {c:15s}' + '   '.join(f'{(res[n]["todo"]["iou"][c] or 0):8.3f}' for n in res))
print('contención pintada %' + '   '.join(f'{res[n]["contencion_pintada_%"]:8.1f}' for n in res))
