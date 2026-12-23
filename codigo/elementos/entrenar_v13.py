"""Entrena el segmentador de ELEMENTOS con las máscaras revisadas v13, en ESTA laptop (RTX 5060, 8 GB).

Qué hace:
  - Reusa fase7_local.py (las mismas celdas del notebook Fase7 que ya funcionaban) para fotos, modelos y métricas.
  - Cambia SOLO las máscaras: lee runs_local/_elem_v13_borrador/mask/*.png (232 fotos, revisión v13 terminada 10-dic).
  - Usa la partición sin fuga por casa de v10 (particion_v10.json): 5 folds, misma casa nunca en train y validación.
  - Aumentación fotométrica extra (brillo, contraste, gamma, desenfoque/nitidez) para que el modelo no confunda sombra con banda.
    Solo cambia los píxeles de la foto, nunca la máscara.

Uso (desde E:/Projects/deep learning/SOCIS/Para_Colab, con el Python de .venv_gpu):
  python entrenar_v13.py probar                    # comprueba fotos, máscaras y particiones (1 minuto, no entrena)
  python entrenar_v13.py entrenar 0                # entrena el fold 0 (prueba rápida)
  python entrenar_v13.py entrenar 0 1 2 3 4        # los 5 folds (resultado final)
  python entrenar_v13.py entrenar 0 --modelo dinov2 --sin-aug
Resultados: runs_local/elementos_v13/<modelo>/... (modelo.pt y métricas por fold, como en Fase7).
"""
import sys, json, random, traceback, argparse
import numpy as np, cv2
from pathlib import Path

B = Path(__file__).resolve().parent
F = B / 'fase7_local.py'
V13 = B / 'runs_local' / '_elem_v13_borrador'
ap = argparse.ArgumentParser()
ap.add_argument('modo', choices=['probar', 'entrenar'])
ap.add_argument('folds', nargs='*', type=int, default=[])
ap.add_argument('--modelo', default='dinov2', help='nombre de modelo de la celda 5 del notebook (dinov2, mask2former, ...)')
ap.add_argument('--sin-aug', action='store_true', help='desactiva la aumentación fotométrica extra')
ap.add_argument('--salida', default='elementos_v13', help='carpeta de resultados dentro de runs_local')
ap.add_argument('--escala', default='1', help='1 = 40 épocas (final), 0.5 = 20 épocas (prueba)')
a = ap.parse_args()

OUT = B / 'runs_local' / a.salida; OUT.mkdir(parents=True, exist_ok=True)
sys.argv = [str(F), '--runs', str(OUT / a.modelo), '--escala', a.escala]
g = {'__file__': str(F), '__name__': '__main__'}
exec(compile(F.read_text(encoding='utf-8'), str(F), 'exec'), g)          # carga fotos, modelos y funciones del notebook
torch = g['torch']

J = json.load(open(V13 / 'particion_v10.json'))
FD, GR = J['fold'], J['grupo']
st = [s for s in g['stems'] if s in FD]


def particion(f):
    tr = [s for s in st if FD[s] != f and f not in J.get('excluir', {}).get(s, [])]; va = [s for s in st if FD[s] == f]
    assert not {GR[s] for s in tr} & {GR[s] for s in va}, 'fuga: una casa en train y validación'
    return tr, va


g['particion'] = particion


def mascaras_v13():
    d = {}
    for s in st:
        im, _ = g['cargar'](s)
        m = cv2.imdecode(np.fromfile(str(V13 / 'mask' / f'{s}.png'), np.uint8), 0)
        assert m is not None, f'falta máscara v13 de {s}'
        d[s] = (im, cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST))
    return d


def aug_foto(im):
    """Brillo/contraste/gamma y desenfoque o nitidez al azar. im: uint8 HxWx3. La máscara no se toca."""
    x = im.astype(np.float32)
    if random.random() < 0.8:
        x = x * random.uniform(0.7, 1.3) + random.uniform(-25, 25)              # contraste y brillo
    if random.random() < 0.5:
        x = 255 * (np.clip(x, 0, 255) / 255) ** random.uniform(0.7, 1.5)        # gamma (sombras más o menos duras)
    x = np.clip(x, 0, 255).astype(np.uint8)
    r = random.random()
    if r < 0.25:
        x = cv2.GaussianBlur(x, (0, 0), random.uniform(0.6, 1.6))              # foto movida / de lejos
    elif r < 0.45:
        b = cv2.GaussianBlur(x, (0, 0), 1.2); x = cv2.addWeighted(x, 1.6, b, -0.6, 0)   # nitidez exagerada (celular)
    return x


if not a.sin_aug and hasattr(g.get('Dataset'), '__init__'):
    # se envuelve __getitem__ de los Dataset del notebook: solo en entrenamiento (cuando el dataset tiene aug activada)
    for nombre, obj in list(g.items()):
        if isinstance(obj, type) and issubclass(obj, g['Dataset']) and obj is not g['Dataset'] and '__getitem__' in obj.__dict__:
            orig = obj.__getitem__
            def nuevo(self, i, _o=orig):
                if getattr(self, 'aug', False) or getattr(self, 'train', False):
                    s = self.stems[i % len(self.stems)] if hasattr(self, "stems") else None
                    if s is not None and s in g['_CACHE']:
                        im, m = g['_CACHE'][s]
                        g['_CACHE'][s] = (aug_foto(im), m)
                        try: return _o(self, i)
                        finally: g['_CACHE'][s] = (im, m)
                return _o(self, i)
            obj.__getitem__ = nuevo
            print('aumentación fotométrica activada en', nombre)

D = mascaras_v13()
# fotos nuevas (v13c): están en la partición y en ds/img, pero no en el zip de v9 → se cargan aquí a la misma escala
IMGD = B / 'runs_local' / '_elem_v9' / 'ds' / 'img'
for s in [s for s in FD if s not in st and (IMGD / f'{s}.jpg').exists() and (V13 / 'mask' / f'{s}.png').exists()]:
    bgr = cv2.imdecode(np.fromfile(str(IMGD / f'{s}.jpg'), np.uint8), 1); e = g['LADO'] / max(bgr.shape[:2])
    im = cv2.cvtColor(cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    m = cv2.imdecode(np.fromfile(str(V13 / 'mask' / f'{s}.png'), np.uint8), 0)
    D[s] = (im, cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)); st.append(s)
print('fotos nuevas v13c sumadas:', sum(1 for s in D if s not in g['stems']))
cambian = sum(bool((D[s][1] != g['cargar'](s)[1]).any()) for s in st if s in g['stems'])
print(f'v13: {len(D)} fotos | distintas de v9: {cambian} | particiones (train, val):', [tuple(map(len, particion(f))) for f in range(5)])
for s, (im, m) in list(D.items())[:3]:
    assert im.shape[:2] == m.shape, s
print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO HAY GPU')

if a.modo == 'probar':
    print('PRUEBA OK'); sys.exit()

g['_CACHE'].update(D)
random.seed(0); np.random.seed(0); torch.manual_seed(0)
for f in a.folds:
    print(f'=== {a.modelo} fold {f}', flush=True)
    try:
        g['correr'](a.modelo, f)
    except Exception:
        traceback.print_exc(); print('FALLÓ fold', f, flush=True); torch.cuda.empty_cache()
print('LISTO. Resultados en', OUT / a.modelo, flush=True)
