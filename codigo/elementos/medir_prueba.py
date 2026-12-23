"""Mide UNA vez el modelo A y el del piloto en las 34 fotos (REGLA_DE_LA_PRUEBA.md). Todo en esta PC.
  python -X utf8 medir_prueba.py control   -> partición 0 de la BD-1; debe repetir la matriz ya guardada
  python -X utf8 medir_prueba.py casas     -> fotos de la BD-1 más parecidas (solo rasgos de DINOv2 original, sin predicciones)
  python -X utf8 medir_prueba.py MEDIR     -> la medición; se niega si ya existe el resultado"""
import sys, json, hashlib
from pathlib import Path
modo = sys.argv[1]; sys.argv = sys.argv[:1]
A = Path(__file__).resolve().parent; R = A.parents[1]; sys.path.insert(0, str(R / 'Para_Colab'))
import numpy as np, cv2, torch
import entrenar_elementos_variantes as V
from entrenar_elementos_variantes import Ajuste, Fachadas, iou, NC, CLASES
D = R / 'Data/de_5090_18dic/para_laptop_18dic'
SEM = [D / '1b_variantes_elementos/cola_15dic/runs_local/elementos_var' / n for n in ('ajuste_pesos', 'ajuste_pesos_s1', 'ajuste_pesos_s2')]
PIL = D / '1_pesos_servidor/runs_local/elementos_nuevo'
m = Ajuste('facebook/dinov2-base').to(V.dev).eval()

def pesos(d):
    w = torch.load(d / 'modelo.pt', map_location='cpu')
    for a, b in (('attention.attention.query', 'attention.q_proj'), ('attention.attention.key', 'attention.k_proj'), ('attention.attention.value', 'attention.v_proj'), ('attention.output.dense', 'attention.o_proj')):
        w = {k.replace(a, b): v for k, v in w.items()}   # solo nombres (versión de transformers de la 5090)
    f, s = m.load_state_dict(w, strict=False)
    assert not s and all(k.startswith('b.') for k in f)
    aj = [k for k, p in m.named_parameters() if p.requires_grad and k in f]; assert not aj, ('faltan pesos ajustados', aj[:3])
    m.eval()

@torch.no_grad()
def suma(dirs, xs):
    S = [0] * len(xs)
    for d in dirs:
        pesos(d)
        for i, x in enumerate(xs):
            x = x[None].to(V.dev)
            with torch.autocast('cuda'):
                p = m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
            S[i] = S[i] + p.cpu()
        print('  listo', d.parent.name, d.name, flush=True)
    return [s.argmax(1)[0].numpy() for s in S]

def conf(p, y):
    t = np.asarray(y).ravel(); k = t != 255
    return np.bincount(t[k] * NC + p.ravel()[k], minlength=NC * NC).reshape(NC, NC)

if modo == 'control':
    ds = Fachadas(V.particion(0)[1], False); z = [ds[i] for i in range(len(ds))]
    c = sum(conf(p, y) for p, (_, y) in zip(suma([s / 'fold0' for s in SEM], [x for x, _ in z]), z))
    ref = np.load(V.OUT / 'promedio_ajuste_pesos/fold0_promedio.npy')
    print('mIoU', round(iou(c).mean(), 4), 'guardado', round(iou(ref).mean(), 4), 'diferencia de píxeles', np.abs(c - ref).sum() / c.sum())
    sys.exit()

K = [f'P{i:02d}' for i in range(1, 35)]; V.IMG = A / 'anotacion/img'
if modo == 'casas':
    from transformers import Dinov2Model
    b = Dinov2Model.from_pretrained('facebook/dinov2-base').to(V.dev).eval()
    @torch.no_grad()
    def r(f):
        im = cv2.cvtColor(cv2.imdecode(np.fromfile(str(f), np.uint8), 1), cv2.COLOR_BGR2RGB); im = cv2.resize(im, (448, 448), interpolation=cv2.INTER_AREA)
        x = torch.from_numpy(((im.astype(np.float32) / 255 - V.MEAN) / V.STD).transpose(2, 0, 1))[None].to(V.dev)
        h = b(x).last_hidden_state[0]; v = torch.cat([h[0], h[1:].mean(0)]); return (v / v.norm()).cpu().numpy()
    BD = R / 'Para_Colab/runs_local/_elem_v9/ds/img'; M = np.array([r(BD / f'{s}.jpg') for s in V.stems]); Q = np.array([r(V.IMG / f'{k}.jpg') for k in K]); S = Q @ M.T
    for k, s in zip(K, S): o = s.argsort()[::-1][:3]; print(k, ' '.join(f'{V.stems[j]}={s[j]:.2f}' for j in o))
    sys.exit()

assert modo == 'MEDIR'; O = A / 'resultado'; assert not (O / 'resultado.json').exists(), 'YA SE MIDIÓ: no se repite'
MK = A / 'anotacion/borrador'
for l in (A / 'anotacion/huella_referencia.txt').read_text().splitlines():
    h, n = l.split(); assert hashlib.sha256((MK / n.lstrip('*')).read_bytes()).hexdigest() == h, n
V.MSK = MK; V._CACHE.clear(); ds = Fachadas(K, False); z = [ds[i] for i in range(34)]
casas = ['P01 P02', 'P03', 'P04 P05 P06 P10', 'P07 P08 P09', 'P11 P12', 'P13 P14 P17 P34', 'P15', 'P16', 'P18 P19', 'P20 P21 P22 P24', 'P23', 'P25', 'P26', 'P27', 'P28 P31 P32 P33', 'P29', 'P30']
assert sorted(' '.join(casas).split()) == K
VISTAS = [casas[i] for i in (2, 3, 4, 5, 10)]
def miou(c): v = iou(c); e = c.sum(1) > 0; return v[e].mean()
res = {}; O.mkdir(exist_ok=True)
for n, dirs in {'modelo_A': [s / f'fold{f}' for s in SEM for f in range(5)], 'piloto': [PIL / f'fold{f}' for f in range(5)]}.items():
    g_ = O / f'{n}.npz'   # si se cortó, se usan las predicciones ya guardadas
    P = [np.load(g_)['pred_' + k] for k in K] if g_.exists() else suma(dirs, [x for x, _ in z]); C = {k: conf(p, y) for k, p, (_, y) in zip(K, P, z)}
    np.savez_compressed(O / f'{n}.npz', **{'pred_' + k: p.astype(np.uint8) for k, p in zip(K, P)}, **{'cm_' + k: c for k, c in C.items()})
    for g_, cs in {'no_vistas_20': [c for c in casas if c not in VISTAS], 'todas_34': casas, 'repetidas_14': VISTAS}.items():
        ks = ' '.join(cs).split(); assert len(ks) == int(g_[-2:])
        H = np.array([sum(C[k] for k in c.split()) for c in cs]); T = H.sum(0); g = np.random.default_rng(0); B = []
        for _ in range(10000):
            c = H[g.integers(0, len(cs), len(cs))].sum(0); v = iou(c); v[c.sum(1) == 0] = np.nan; B.append([np.nanmean(v), *v])
        q = np.nanpercentile(np.array(B), [2.5, 97.5], 0); v = iou(T); v[T.sum(1) == 0] = np.nan
        res[f'{n}|{g_}'] = {'mIoU': [float(np.nanmean(v)), *map(float, q[:, 0])], 'mIoU_sin_muro_ligero': float(np.nanmean(np.delete(v, 2))),
              **{c: [float(v[i]), *map(float, q[:, i + 1])] for i, c in enumerate(CLASES)},
              'recall': dict(zip(CLASES, map(float, np.diag(T) / np.maximum(T.sum(1), 1)))), 'precision': dict(zip(CLASES, map(float, np.diag(T) / np.maximum(T.sum(0), 1)))),
              'fotos_sin_columna_predicha': [k for k in ks if C[k][:, 3].sum() == 0], 'fotos_con_columna_real': [k for k in ks if C[k][3].sum() > 0], 'confusion': T.tolist(),
              'por_vivienda': {c: float(miou(h)) for c, h in zip(cs, H)}}
json.dump(res, open(O / 'resultado.json', 'w', encoding='utf8'), indent=1, ensure_ascii=False)
for n, r in res.items():
    print('\n' + n); [print(f'  {k:22s}', np.round(x, 3)) for k, x in r.items() if k != 'confusion' and k != 'por_vivienda']
    print(np.round(np.array(r['confusion']) / np.array(r['confusion']).sum(1, keepdims=True) * 100).astype(int))
