"""Entrenamiento local de segmentación (DeepLabV3+ EfficientNet-B3) para dos datasets externos:

  juntas : TopoMortar (ladrillo rojo, máscara 255 = mortero). Binario. train 50 / val 20 / test 350.
  bfdd   : BFDD (fachadas tarrajeadas desde dron). 6 clases: 0 fondo, 1 grieta, 2 mancha/escurrimiento,
           3 ampolla/pintura desprendida, 4 tarrajeo desprendido, 5 mancha oscura (humedad/suciedad).
           (nombres de 2–5 inferidos mirando las máscaras: el dataset no trae el mapeo). train 686 / test 152;
           la validación se saca del train por SECUENCIA de vuelo (fotos consecutivas se parecen).

Uso (en .venv_gpu, desde Para_Colab):  python entrenar_seg.py juntas   |   python entrenar_seg.py bfdd
Guarda en runs_local/<nombre>/: best.pt, log.csv, metricas_test.json
"""
import sys, json, random, time, csv, re
from pathlib import Path
import numpy as np, cv2, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp

NOMBRE = sys.argv[1]
EXT = Path(__file__).resolve().parents[1] / 'Data' / 'Externos'
OUT = Path(__file__).parent / 'runs_local' / NOMBRE; OUT.mkdir(parents=True, exist_ok=True)
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda'; random.seed(0); np.random.seed(0); torch.manual_seed(0)

def leer(p, gris=False):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), 0 if gris else 1)

if NOMBRE == 'juntas':
    R = EXT / 'ladrillo_mortero' / 'TopoMortar' / 'dataset'
    import yaml
    sp = yaml.safe_load(open(R / 'splits.yaml')); sp = sp[next(iter(sp))]           # {1: {train, val, test}}
    def pares(split, rutas):
        out = []
        for r in rutas:
            im = R.parent / r                                                          # 'dataset/test/images/071.png'
            out.append((im, im.parent.parent / 'accurate' / im.name))
        return out
    TR, VA, TE = pares('train', sp['train']), pares('val', sp['val']), pares('test', sp['test'])
    NC, EPOCAS, LADO, LOTE = 1, 150, 512, 8
    def mascara(p): return (leer(p, True) > 127).astype(np.int64)
else:
    R = EXT / 'BFDD' / 'Dataset_1x'
    def p(st): return (next((R / 'RGB').glob(st + '.*')), R / 'Label' / f'{st}.png')
    tr = [l.strip() for l in open(R / 'train.txt') if l.strip()]; te = [l.strip() for l in open(R / 'test.txt') if l.strip()]
    # validación por secuencia: agrupar por (fecha, hora) del nombre DJI_YYYYMMDDHHMMSS_xxxx → bloques de 10 min
    grupo = lambda s: (re.search(r'DJI_(\d{8})(\d{2})(\d)', s) or re.search(r'(.)(.)(.)', s)).groups()
    gs = sorted(set(grupo(s) for s in tr)); random.shuffle(gs); gv = set(gs[:max(1, len(gs) // 7)])
    VA = [p(s) for s in tr if grupo(s) in gv]; TR = [p(s) for s in tr if grupo(s) not in gv]; TE = [p(s) for s in te]
    NC, EPOCAS, LADO, LOTE = 6, 60, 512, 8
    def mascara(q): return leer(q, True).astype(np.int64)
print(NOMBRE, 'train', len(TR), 'val', len(VA), 'test', len(TE), flush=True)

class DS(torch.utils.data.Dataset):
    def __init__(s, pares, aug): s.p, s.aug = pares, aug
    def __len__(s): return len(s.p) * (4 if NOMBRE == 'juntas' and s.aug else 1)
    def __getitem__(s, i):
        a, b = s.p[i % len(s.p)]
        im = cv2.cvtColor(leer(a), cv2.COLOR_BGR2RGB); m = mascara(b)
        if m.shape != im.shape[:2]: m = cv2.resize(m.astype(np.uint8), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
        if s.aug:
            e = random.uniform(0.6, 1.4)                                   # escala: juntas de distinto grosor en px
            im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_LINEAR)
            m = cv2.resize(m.astype(np.uint8), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
            if random.random() < 0.5: im, m = im[:, ::-1], m[:, ::-1]
            if random.random() < 0.3: ang = random.uniform(-8, 8); M = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), ang, 1)
            else: M = None
            if M is not None:
                im = cv2.warpAffine(np.ascontiguousarray(im), M, (im.shape[1], im.shape[0]), borderMode=cv2.BORDER_REFLECT)
                m = cv2.warpAffine(np.ascontiguousarray(m.astype(np.uint8)), M, (m.shape[1], m.shape[0]), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REFLECT).astype(np.int64)
            # fotométrico (sombra, brillo, gamma)
            imf = im.astype(np.float32) * random.uniform(0.7, 1.3) + random.uniform(-20, 20)
            imf = 255 * (np.clip(imf, 0, 255) / 255) ** random.uniform(0.8, 1.25); im = np.clip(imf, 0, 255).astype(np.uint8)
            H, W = m.shape
            if H < LADO or W < LADO:
                ph, pw = max(0, LADO - H), max(0, LADO - W)
                im = cv2.copyMakeBorder(np.ascontiguousarray(im), 0, ph, 0, pw, cv2.BORDER_REFLECT); m = np.pad(m, ((0, ph), (0, pw)), mode='reflect')
            y = random.randint(0, m.shape[0] - LADO); x = random.randint(0, m.shape[1] - LADO)
            im, m = im[y:y + LADO, x:x + LADO], m[y:y + LADO, x:x + LADO]
        else:
            H, W = m.shape; ph, pw = (-H) % 32, (-W) % 32
            im = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT); m = np.pad(m, ((0, ph), (0, pw)), constant_values=-1)
        x = ((np.ascontiguousarray(im).astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)
        return torch.from_numpy(x), torch.from_numpy(np.ascontiguousarray(m))

model = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights='imagenet', classes=NC).to(dev)
dl = torch.utils.data.DataLoader(DS(TR, True), batch_size=LOTE, shuffle=True, num_workers=0, drop_last=True)
opt = torch.optim.AdamW(model.parameters(), lr=4e-4, weight_decay=1e-4)
pasos = EPOCAS * len(dl); sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=4e-4, total_steps=pasos, pct_start=0.05)
scaler = torch.amp.GradScaler()
if NC > 1:
    fr = np.zeros(NC)
    for _, b in TR[::3]: fr += np.bincount(mascara(b).ravel(), minlength=NC)[:NC]
    peso = torch.tensor((fr.sum() / np.maximum(fr, 1)) ** 0.3, dtype=torch.float32, device=dev); peso /= peso.mean()
    print('pesos de clase', peso.cpu().numpy().round(2), flush=True)

def perdida(o, m):
    if NC == 1:
        t = (m == 1).float()[:, None]; v = (m >= 0).float()[:, None]
        bce = F.binary_cross_entropy_with_logits(o, t, weight=v)
        p = torch.sigmoid(o) * v; dice = 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
        return bce + dice
    ce = F.cross_entropy(o, m, weight=peso, ignore_index=-1)
    p = o.softmax(1); oh = F.one_hot(m.clamp(min=0), NC).permute(0, 3, 1, 2).float() * (m >= 0)[:, None]
    inter = (p * oh).sum((0, 2, 3)); den = p.sum((0, 2, 3)) + oh.sum((0, 2, 3))
    return ce + (1 - (2 * inter[1:] + 1) / (den[1:] + 1)).mean()

@torch.no_grad()
def evaluar(pares, tta=False):
    model.eval(); I = np.zeros(NC if NC > 1 else 2); U = np.zeros_like(I); P = np.zeros_like(I); T = np.zeros_like(I)
    for a, b in pares:
        x, m = DS([(a, b)], False)[0]; x = x[None].to(dev)
        with torch.autocast('cuda'):
            o = model(x).float()
            if tta: o = o + torch.flip(model(torch.flip(x, (3,))).float(), (3,))
        pr = (o[0, 0] > 0).long().cpu() if NC == 1 else o[0].argmax(0).cpu()
        v = m >= 0; pr, m = pr[v].numpy(), m[v].numpy()
        for c in range(len(I)):
            pc, tc = pr == c, m == c
            I[c] += (pc & tc).sum(); U[c] += (pc | tc).sum(); P[c] += pc.sum(); T[c] += tc.sum()
    model.train()
    iou = I / np.maximum(U, 1); dice = 2 * I / np.maximum(P + T, 1)
    return iou, dice

log = csv.writer(open(OUT / 'log.csv', 'w', newline='')); log.writerow(['epoca', 'perdida', 'iou_val', 'seg'])
mejor, t0 = -1, time.time()
for ep in range(EPOCAS):
    tot = 0
    for x, m in dl:
        x, m = x.to(dev), m.to(dev)
        with torch.autocast('cuda'):
            o = model(x)
        l = perdida(o.float(), m)
        opt.zero_grad(); scaler.scale(l).backward(); scaler.step(opt); scaler.update(); sch.step(); tot += l.item()
    if ep % 5 == 4 or ep == EPOCAS - 1:
        iou, dice = evaluar(VA)
        clave = iou[1] if NC == 1 else iou[1:].mean()
        if clave > mejor: mejor = clave; torch.save({'model': model.state_dict(), 'nc': NC, 'nombre': NOMBRE}, OUT / 'best.pt')
        log.writerow([ep + 1, round(tot / len(dl), 4), round(float(clave), 4), int(time.time() - t0)])
        print(f'ep {ep + 1}/{EPOCAS} pérdida {tot / len(dl):.3f} IoU val {clave:.3f} (mejor {mejor:.3f}) {int(time.time() - t0)} s', flush=True)
model.load_state_dict(torch.load(OUT / 'best.pt')['model'])
iou, dice = evaluar(TE, tta=True)
res = dict(iou=[round(float(v), 4) for v in iou], dice=[round(float(v), 4) for v in dice], n_test=len(TE))
if NOMBRE == 'juntas':   # TopoMortar: separar test "como el train" (071–120) de los casos difíciles
    tipos = {}
    for l in list(open(R / 'dataset_types.txt'))[1:]:
        partes = l.strip().split(',')
        if len(partes) == 2: tipos.setdefault(partes[1], set()).add(partes[0])
    for t, ids in tipos.items():
        sel = [pp for pp in TE if pp[0].stem in ids]
        if sel: res['iou_' + t] = round(float(evaluar(sel, tta=True)[0][1]), 4)
json.dump(res, open(OUT / 'metricas_test.json', 'w'), indent=1)
print('TEST', json.dumps(res), flush=True)
