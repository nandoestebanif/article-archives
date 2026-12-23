"""Promedio de varias semillas/variantes de la familia «ajuste» sobre las MISMAS fotos de validación por casa (cada foto la ve un modelo que no la vio).
  python -X utf8 ensamble_semillas.py ajuste ajuste_s1 ajuste_s2 --datos datos [--particiones 0 1 2 3 4]
Los nombres son carpetas de runs_local/elementos_var/ (ajuste = semilla 0, ajuste_s1, ajuste_s2, ajuste_pesos, ajuste_pesos_s1 ...). Todas deben ser de la familia «ajuste» (mismo modelo base).
Imprime cada modelo solo y el promedio: mIoU, columna, banda/viga y (columna+banda)/2 por partición. Es inferencia: ~1 h para 5 particiones y 3 modelos. No entrena ni instala nada."""
import sys, json, numpy as np, torch
args = sys.argv[1:]
PART = [0, 1, 2, 3, 4]
if '--particiones' in args:
    i = args.index('--particiones'); PART = [int(a) for a in args[i + 1:]]; args = args[:i]
import entrenar_elementos_variantes as V             # lee --datos de sys.argv (ya lo quitó de V.args)
nombres = [a for a in V.args if not a.startswith('-') and a not in ('probar', 'entrenar')] if False else [a for a in args if not a.startswith('-') and not a.isdigit() and not a.endswith(('datos',))]
nombres = [a for a in nombres if (V.OUT / a).exists()]
print('modelos:', nombres, '· particiones', PART, flush=True)
NC = V.NC


def cargar(n, f):
    m = V.Ajuste('facebook/dinov2-base').to(V.dev).eval()
    sd = torch.load(V.OUT / n / f'fold{f}' / 'modelo.pt', map_location=V.dev, weights_only=True)
    falt = m.load_state_dict(sd, strict=False); assert not [k for k in falt.unexpected_keys], falt.unexpected_keys
    return m


@torch.no_grad()
def probas(m, x):
    with torch.autocast('cuda'):
        return (m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)) / 2


cms = {n: np.zeros((NC, NC), np.int64) for n in nombres}; cms['PROMEDIO'] = np.zeros((NC, NC), np.int64); por_fold = {n: [] for n in list(cms)}
for f in PART:
    tr, va = V.particion(f); ds = V.Fachadas(va, False); ms = {n: cargar(n, f) for n in nombres}; fc = {n: np.zeros((NC, NC), np.int64) for n in cms}
    for i in range(len(va)):
        x, y = ds[i]; x = x[None].to(V.dev); t = y.numpy().ravel(); k = t != 255; ps = {n: probas(m, x) for n, m in ms.items()}
        ps['PROMEDIO'] = sum(ps[n] for n in nombres) / len(nombres)
        for n, p in ps.items():
            pr = p.argmax(1)[0].cpu().numpy().ravel(); c = np.bincount(t[k] * NC + pr[k], minlength=NC * NC).reshape(NC, NC); cms[n] += c; fc[n] += c
    for n in cms: v = V.iou(fc[n]); por_fold[n].append(float((v[3] + v[4]) / 2))
    del ms; torch.cuda.empty_cache(); print(f'partición {f} lista ({len(va)} fotos)', flush=True)
print(f'\n{"modelo":18s} mIoU   muro  ligero columna banda  ventana puerta | (col+banda)/2 por partición')
for n in cms:
    v = V.iou(cms[n]); print(f'{n:18s} {v.mean():.3f}  ' + '  '.join(f'{x:.3f}' for x in v[1:]) + ' | ' + ' '.join(f'{x:.3f}' for x in por_fold[n]))
json.dump({n: dict(miou=float(V.iou(c).mean()), iou=[float(x) for x in V.iou(c)], col_banda_por_particion=por_fold[n]) for n, c in cms.items()},
          open(V.OUT / 'ensamble_semillas_resultado.json', 'w'), indent=1)
print('guardado en runs_local/elementos_var/ensamble_semillas_resultado.json')
