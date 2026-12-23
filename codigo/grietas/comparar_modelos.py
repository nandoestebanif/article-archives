"""Compara los modelos de grietas del Colab con la MISMA prueba (1582) y con la de albañilería (156 con grieta + 154 sanas, por grupo, semilla 42).
Igual para todos: 512 px, 4 simetrías, umbral 0,5. Control: deeplab_mampo debe dar Dice 0,773."""
import json, csv, random, sys, re
from pathlib import Path
import numpy as np, cv2, torch, segmentation_models_pytorch as smp
from concurrent.futures import ThreadPoolExecutor
B = Path(r'E:\Projects\deep learning\SOCIS'); T = Path(sys.argv[1]); O = Path(__file__).parent; V = B / '99_Archivo/Grietas_fase_anterior'
MOD = V / 'Archivos para subir/FASE 5 - Entrenamiento y Optimización Técnica (Modelo Aprende)/Etapa 3/Grietas/Modelos/B_UNET_DEEPLAB'
PESOS = {k: MOD / k / 'best.pt' for k in ('unet_r34_clean', 'unet_effb3_512', 'unet_effb3_cldice', 'deeplabv3p_effb3', 'deeplabv3p_effb3_fix')}; PESOS['deeplab_mampo'] = B / 'descarga/best.pt'
sp = json.load(open(B / 'Data/colab_grietas/revision_fuga/split.json')); fuga = set(json.load(open(B / 'Data/colab_grietas/revision_fuga/fuga.json')))
im = {p.stem: p for p in (T / 'images').iterdir()}; mk = {p.stem: p for p in (T / 'masks').iterdir()}
L = [('prueba', n, im[Path(n).stem], mk[Path(n).stem]) for n, v in sp.items() if v == 'test']; assert len(L) == 1582
nuevos = [(f['filename'], f['group_id'], e) for e in ('mcrack', 'negativos') for f in csv.DictReader(open(V / f'dataset_{e}/manifest.csv', encoding='utf-8'))]
g = sorted({x[1] for x in nuevos}); random.Random(42).shuffle(g); a, b = int(len(g) * .08), int(len(g) * .12); ev = set(g[a:a + b])
for n, gi, e in nuevos:
    if gi in ev: L.append(('alb_grieta' if e == 'mcrack' else 'alb_sana', n, V / f'dataset_{e}/images' / n, next(iter((V / f'dataset_{e}/masks').glob(Path(n).stem + '.*')), None)))
print({k: sum(x[0] == k for x in L) for k in ('prueba', 'alb_grieta', 'alb_sana')})
def leer(p, f): return cv2.imdecode(np.fromfile(str(p), np.uint8), f)
def carga(x):
    i = cv2.resize(cv2.cvtColor(leer(x[2], 1), cv2.COLOR_BGR2RGB), (512, 512), interpolation=cv2.INTER_LINEAR)
    m = np.zeros((512, 512), bool) if x[3] is None else cv2.resize((leer(x[3], 0) > 0).astype(np.uint8), (512, 512), interpolation=cv2.INTER_NEAREST) > 0
    return i, m
with ThreadPoolExecutor(8) as ex: D = list(ex.map(carga, L))
X = torch.from_numpy(np.stack([d[0] for d in D])).permute(0, 3, 1, 2); Y = torch.from_numpy(np.stack([d[1] for d in D]))
me = torch.tensor([.485, .456, .406]).view(1, 3, 1, 1).cuda(); de = torch.tensor([.229, .224, .225]).view(1, 3, 1, 1).cuda()
R = {}
for k, f in PESOS.items():
    if len(sys.argv) > 2 and k not in sys.argv[2:]: continue
    ck = torch.load(f, map_location='cpu', weights_only=False); A = ck['args']; C = smp.DeepLabV3Plus if 'deeplab' in A.get('arch', 'unet') else smp.Unet
    net = C(encoder_name=A['encoder'], encoder_weights=None, in_channels=3, classes=1); net.load_state_dict(ck['model']); net = net.cuda().eval(); F = []
    with torch.no_grad(), torch.autocast('cuda', dtype=torch.float16):
        for i in range(0, len(X), 12):
            x = (X[i:i + 12].cuda().float() / 255 - me) / de; y = Y[i:i + 12].cuda()
            p = sum(torch.sigmoid(net(x.flip(s) if s else x).float()).flip(s) if s else torch.sigmoid(net(x).float()) for s in ([], [3], [2], [2, 3])) / 4
            h = p[:, 0] > .5; F += torch.stack([(h & y).sum((1, 2)), (h & ~y).sum((1, 2)), (~h & y).sum((1, 2))], 1).tolist()
    F = np.array(F, float); R[k] = F.tolist(); s = np.array([x[0] for x in L]); fu = np.array([x[1] in fuga for x in L])
    for q, m in (('prueba', s == 'prueba'), ('sin compartidas', (s == 'prueba') & ~fu), ('alb_grieta', s == 'alb_grieta')):
        tp, fp, fn = F[m].sum(0); print(f'{k:22s} {q:16s} Dice {2*tp/(2*tp+fp+fn):.3f} IoU {tp/(tp+fp+fn):.3f} P {tp/(tp+fp):.3f} R {tp/(tp+fn):.3f}')
    n = F[s == 'alb_sana'][:, 1] / 512 ** 2; print(f'{k:22s} sanas: píxeles falsos {n.mean()*100:.3f}% | fotos con ≥0.05%: {(n >= .0005).sum()}/{len(n)}', flush=True)
    del net; torch.cuda.empty_cache()
json.dump({'lista': [[x[0], x[1]] for x in L], 'tp_fp_fn': R}, open(O / ('por_imagen.json' if len(R) == 6 else 'control.json'), 'w'))
