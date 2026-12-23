"""Promedio de las 3 semillas de «ajuste_pesos» (sin entrenar nada). 21-dic-2026, laptop.

  python -X utf8 promedio_semillas_elementos.py [0 1 2 3 4]

Por cada partición: carga los 3 modelos (semillas 0, 1, 2) entrenados SIN esas fotos, evalúa cada uno solo
(debe dar la misma matriz que dejó la 5090: control de que los datos locales son los mismos) y el promedio de
probabilidades de los 3. Misma evaluación que entrenar_elementos_variantes.evaluar (con espejo).
Regla fijada antes de ver el resultado: el promedio se usa si su mIoU conjunto supera al de la mejor semilla sola
y la banda/viga no baja. Fotos de casas: no salen de esta PC.
"""
import sys, json
from pathlib import Path
import numpy as np, torch
sys.argv = [sys.argv[0]] + sys.argv[1:]
import entrenar_elementos_variantes as V
from entrenar_elementos_variantes import Ajuste, Fachadas, iou, NC, CLASES

RUNS = Path(r'E:\Projects\deep learning\SOCIS\Data\de_5090_18dic\para_laptop_18dic\1b_variantes_elementos\cola_15dic\runs_local\elementos_var')
SEM = {0: 'ajuste_pesos', 1: 'ajuste_pesos_s1', 2: 'ajuste_pesos_s2'}
OUT = V.B / 'runs_local' / 'elementos_var' / 'promedio_ajuste_pesos'; OUT.mkdir(parents=True, exist_ok=True)


def cargar_modelo(d):
    m = Ajuste('facebook/dinov2-base')
    sd = torch.load(d / 'modelo.pt', map_location='cpu')
    falta, sobra = m.load_state_dict(sd, strict=False)
    assert not sobra, sobra
    assert all(k.startswith('b.') for k in falta), [k for k in falta if not k.startswith('b.')][:5]
    return m.to(V.dev).eval()


@torch.no_grad()
def prob(m, x):
    with torch.autocast('cuda'):
        return m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)


def acumula(cm, p, y):
    p = p.argmax(1)[0].cpu().numpy().ravel(); t = y.numpy().ravel(); k = t != 255
    cm += np.bincount(t[k] * NC + p[k], minlength=NC * NC).reshape(NC, NC)


folds = [int(a) for a in V.args] or range(5)
for f in folds:
    tr, va = V.particion(f); ds = Fachadas(va, False)
    cms = {s: np.zeros((NC, NC), np.int64) for s in SEM}; cmp_ = np.zeros((NC, NC), np.int64)
    modelos = {s: cargar_modelo(RUNS / n / f'fold{f}') for s, n in SEM.items()}
    for i in range(len(va)):
        x, y = ds[i]; x = x[None].to(V.dev); suma = 0
        for s, m in modelos.items():
            p = prob(m, x); acumula(cms[s], p, y); suma = suma + p
        acumula(cmp_, suma, y)
    del modelos; torch.cuda.empty_cache()
    control = {s: bool(np.array_equal(cms[s], np.load(RUNS / n / f'fold{f}' / 'confusion_todo.npy'))) for s, n in SEM.items()}
    dif = {s: float(np.abs(cms[s] - np.load(RUNS / n / f'fold{f}' / 'confusion_todo.npy')).sum() / cms[s].sum()) for s, n in SEM.items()}
    np.save(OUT / f'fold{f}_promedio.npy', cmp_)
    for s in SEM: np.save(OUT / f'fold{f}_semilla{s}_local.npy', cms[s])
    v = iou(cmp_)
    print(f'partición {f}: promedio mIoU {v.mean():.3f} col {v[3]:.3f} banda {v[4]:.3f} | '
          + ' '.join(f's{s} {iou(cms[s]).mean():.3f}' for s in SEM) + f' | igual a la 5090: {control} dif {dif}', flush=True)

if len(list(OUT.glob('fold*_promedio.npy'))) == 5:
    tot = {'promedio': sum(np.load(OUT / f'fold{f}_promedio.npy') for f in range(5))}
    for s in SEM: tot[f'semilla {s}'] = sum(np.load(OUT / f'fold{f}_semilla{s}_local.npy') for f in range(5))
    res = {k: {c: float(x) for c, x in zip(CLASES, iou(cm))} | {'miou': float(iou(cm).mean())} for k, cm in tot.items()}
    json.dump(res, open(OUT / 'resultado.json', 'w'), indent=1)
    for k, r in res.items(): print(f'{k:10s} mIoU {r["miou"]:.3f}  columna {r["columna"]:.3f}  banda {r["banda_concreto"]:.3f}')
