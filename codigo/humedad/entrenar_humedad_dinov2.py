"""Humedad con DINOv2-Base CONGELADO + cabeza pequeña (la misma idea que v13d de elementos).

  python entrenar_humedad_dinov2.py probar                              revisa que todo se lea
  python entrenar_humedad_dinov2.py pre   [--epocas 6] [--semilla 0]    preentrena la cabeza (dacl10k + Roboflow limpios = "h2")
  python entrenar_humedad_dinov2.py fino  --particion <csv> [--semilla 0]   afina en 5 particiones y mide

Se mide igual que entrenar_humedad_civil.py: píxel a 0,5 con volteo, foto a 1024 de lado mayor, umbral por foto = p90 del área
en las 65 sanas. La partición (foto, ..., particion) debe ser la misma que usen los otros modelos para poder comparar.
Salida: runs_local/humedad_dinov2/ (cabeza_pre_s*.pt, s*/fold*.pt, s*/resultados.json)
"""
import sys, csv, json, re, random, time
from pathlib import Path
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F


def _op(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


B = Path(__file__).resolve().parent
OUT = B / 'runs_local' / 'humedad_dinov2'; OUT.mkdir(parents=True, exist_ok=True)
ANOT = B.parent / 'PARA_OTRA_PC_patologias' / 'humedad_anotaciones_v3' / '_annotations.coco.json'
FOTOS = B / 'runs_local' / 'humedad_datos' / 'export' / 'train'
SANAS = B.parent / 'Data' / 'Etapa3_Patologias' / 'sanos_y_confusores'
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
LADO, CROP, LOTE, K = 1024, 518, 8, 5
QUE = _op('--anot', 'v3')                  # v3 = revisadas (IA) · original = las que hizo Civil
if QUE == 'original': ANOT = FOTOS / '_annotations.coco.json'
EXT = _op('--externos', 'limpios')          # limpios = como h2 · todos = como h3
SUF = '' if EXT == 'limpios' else '_' + EXT
MODO = sys.argv[1] if len(sys.argv) > 1 else 'probar'
SEM = int(_op('--semilla', 0)); EPOCAS = int(_op('--epocas', 6))
random.seed(SEM); np.random.seed(SEM); torch.manual_seed(SEM)
dev = 'cuda'


def leer_img(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


# ------------------------------------------------------------ datos de preentrenamiento
def lista_pre():
    tr, va = [], []
    d = B / 'runs_local' / 'humedad_dacl'
    for f in csv.DictReader(open(d / 'lista.csv', encoding='utf-8')):
        (tr if f['split'] == 'train' else va).append((d, f['nombre']))
    e = B / 'runs_local' / 'humedad_externos'
    tr += [(e, f['nombre']) for f in csv.DictReader(open(e / 'lista.csv', encoding='utf-8')) if f['uso'] in ({'preentrenar'} if EXT == 'limpios' else {'preentrenar', 'entrenar'})]
    return tr, va


def par(k):
    d, n = k
    p = d / 'img' / f'{n}.jpg'
    im = leer_img(p if p.exists() else next((d / 'img').glob(f'{n}.*')))
    m = leer_img(d / 'mask' / f'{n}.png', cv2.IMREAD_GRAYSCALE)
    if m.shape != im.shape[:2]: m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB), m.astype(np.int64)


def norm(x): return torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())


def recorte(rgb, m, escala=False):
    if escala:
        e = random.uniform(0.6, 1.2); rgb = cv2.resize(rgb, None, fx=e, fy=e); m = cv2.resize(m.astype(np.int16), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
    if min(m.shape) < CROP:
        ph, pw = max(0, CROP - m.shape[0]), max(0, CROP - m.shape[1])
        rgb = cv2.copyMakeBorder(rgb, 0, ph, 0, pw, cv2.BORDER_REFLECT); m = np.pad(m, ((0, ph), (0, pw)), constant_values=-1)
    ys, xs = np.where(m == 1)
    if len(ys) and random.random() < 0.5:                      # la mitad de las veces, recorte con humedad
        k = random.randrange(len(ys)); y = int(np.clip(ys[k] - CROP // 2, 0, m.shape[0] - CROP)); x = int(np.clip(xs[k] - CROP // 2, 0, m.shape[1] - CROP))
    else:
        y = random.randint(0, m.shape[0] - CROP); x = random.randint(0, m.shape[1] - CROP)
    rgb, m = rgb[y:y + CROP, x:x + CROP], m[y:y + CROP, x:x + CROP]
    if random.random() < 0.5: rgb, m = rgb[:, ::-1], m[:, ::-1]
    rgb = np.clip(rgb.astype(np.float32) * random.uniform(0.75, 1.25) + random.uniform(-18, 18), 0, 255).astype(np.uint8)
    return norm(np.ascontiguousarray(rgb)), torch.from_numpy(np.ascontiguousarray(m))


# ------------------------------------------------------------ modelo
def base():
    from transformers import Dinov2Model
    return Dinov2Model.from_pretrained('facebook/dinov2-base').to(dev).eval().requires_grad_(False)


def cabeza():
    return nn.Sequential(nn.Conv2d(768, 256, 3, padding=1), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.Conv2d(256, 1, 1)).to(dev)


@torch.no_grad()
def rasgos(b, x):
    H, W = x.shape[-2:]; hh, ww = -(-H // 14) * 14, -(-W // 14) * 14
    if (hh, ww) != (H, W): x = F.interpolate(x, size=(hh, ww), mode='bilinear', align_corners=False)
    with torch.autocast('cuda'):
        t = b(pixel_values=x).last_hidden_state[:, 1:]
    return t.transpose(1, 2).reshape(x.shape[0], -1, hh // 14, ww // 14).float()


def logits(b, h, x):
    return F.interpolate(h(rasgos(b, x)), size=x.shape[-2:], mode='bilinear', align_corners=False)


def perdida(o, m, peso):
    t = (m == 1).float()[:, None]; v = (m >= 0).float()[:, None]
    bce = F.binary_cross_entropy_with_logits(o, t, weight=v, pos_weight=torch.tensor(peso, device=dev))
    p = torch.sigmoid(o) * v; dice = 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
    return bce + dice


@torch.no_grad()
def predecir(b, h, rgb):
    H, W = rgb.shape[:2]; x = cv2.copyMakeBorder(rgb, 0, (-H) % 14, 0, (-W) % 14, cv2.BORDER_REFLECT); x = norm(x)[None].to(dev)
    p = torch.sigmoid(logits(b, h, x)) + torch.sigmoid(logits(b, h, torch.flip(x, (3,)))).flip(3)
    return (p / 2)[0, 0, :H, :W].cpu().numpy()


# ------------------------------------------------------------ fotos de Civil (v3)
def civil():
    d = json.load(open(ANOT, encoding='utf-8')); cats = {c['id']: c['name'] for c in d['categories']}
    por = {}
    for a in d['annotations']: por.setdefault(a['image_id'], []).append(a)
    datos = []
    for im in d['images']:
        bgr = cv2.imdecode(np.fromfile(str(FOTOS / im['file_name']), np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if (bgr.shape[1], bgr.shape[0]) != (im['width'], im['height']): bgr = cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE)
        H, W = bgr.shape[:2]; gt = np.zeros((H, W), np.uint8); ign = np.zeros((H, W), np.uint8)
        for a in por.get(im['id'], []):
            dst = ign if cats[a['category_id']] == 'Omitir' else gt; sg = a['segmentation']
            if isinstance(sg, dict):
                from pycocotools import mask as mu
                dst[mu.decode(mu.frPyObjects(sg, H, W) if isinstance(sg['counts'], list) else sg) > 0] = 1
            else:
                for s in sg: cv2.fillPoly(dst, [np.array(s, np.float32).reshape(-1, 2).astype(np.int32)], 1)
        m = gt.astype(np.int16); m[ign > 0] = -1
        e = LADO / max(H, W)
        bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
        m = cv2.resize(m, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
        datos.append((re.sub(r'_(jpe?g|JPG|png)\.rf\..*', '', im['file_name']), cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), m))
    return datos


def sanas():
    out = []
    for p in sorted(SANAS.rglob('*.jpg')):
        b = leer_img(p); e = LADO / max(b.shape[:2])
        out.append((p.stem, cv2.cvtColor(cv2.resize(b, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)))
    return out


if MODO == 'probar':
    tr, va = lista_pre(); print(len(tr), 'preentrenamiento ·', len(va), 'validación dacl10k')
    for k in random.sample(tr, 40) + va[:5]:
        im, m = par(k); assert im.shape[:2] == m.shape and set(np.unique(m)) <= {0, 1}, k
    d = civil(); print('civil', len(d), 'fotos ·', sum((m == 1).any() for _, _, m in d), 'con humedad ·', len(sanas()), 'sanas')
    print('lectura OK'); sys.exit()

b = base()

if MODO == 'pre':
    from torch.utils.data import Dataset, DataLoader

    class D(Dataset):
        def __init__(s, l): s.l = l
        def __len__(s): return len(s.l)
        def __getitem__(s, i): return recorte(*par(s.l[i]))

    def _semilla(i):
        random.seed(SEM * 1000 + i + torch.initial_seed() % 100000); cv2.setNumThreads(0)

    if __name__ == '__main__':
        tr, va = lista_pre(); h = cabeza()
        dl = DataLoader(D(tr), batch_size=LOTE, shuffle=True, num_workers=0, drop_last=True)
        opt = torch.optim.AdamW(h.parameters(), lr=1e-3, weight_decay=1e-4)
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=EPOCAS * len(dl))
        esc = torch.amp.GradScaler(); mejor = -1; log = []
        for ep in range(EPOCAS):
            h.train(); tot = 0; t0 = time.time()
            for x, y in dl:
                l = perdida(logits(b, h, x.to(dev)).float(), y.to(dev), 2.0)
                opt.zero_grad(); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step(); tot += l.item()
            h.eval(); I = U = 0
            with torch.no_grad():
                for k in va:
                    im, m = par(k); H, W = m.shape
                    x = norm(cv2.copyMakeBorder(im, 0, (-H) % 14, 0, (-W) % 14, cv2.BORDER_REFLECT))[None].to(dev)
                    p = (torch.sigmoid(logits(b, h, x))[0, 0, :H, :W] > 0.5).cpu().numpy()
                    I += (p & (m == 1)).sum(); U += (p | (m == 1)).sum()
            iou = float(I / max(U, 1)); log.append(dict(epoca=ep + 1, perdida=tot / len(dl), iou_val=iou))
            print(f'época {ep + 1}/{EPOCAS} · pérdida {tot / len(dl):.3f} · IoU validación dacl10k {iou:.3f} · {time.time() - t0:.0f} s', flush=True)
            if iou > mejor: mejor = iou; torch.save(h.state_dict(), OUT / f'cabeza_pre_s{SEM}{SUF}.pt')
        json.dump(log, open(OUT / f'log_pre_s{SEM}{SUF}.json', 'w'), indent=1)
        print('mejor IoU en validación', round(mejor, 3))

if MODO == 'fino':
    part = {r['foto']: int(r['particion']) for r in csv.DictReader(open(_op('--particion'), encoding='utf-8-sig'))}
    datos = civil(); faltan = [n for n, _, _ in datos if n not in part]
    assert not faltan, f'fotos sin partición: {faltan}'
    S = OUT / f's{SEM}_{QUE}{SUF}'; S.mkdir(exist_ok=True)
    sn = sanas(); I = U = P = T = 0; puntajes = []; pr = {}
    for f in range(K):
        tr = [x for x in datos if part[x[0]] != f]; te = [x for x in datos if part[x[0]] == f]
        h = cabeza(); h.load_state_dict(torch.load(OUT / f'cabeza_pre_s{SEM}{SUF}.pt', weights_only=True)); h.train()
        pasos = 40 * 12; opt = torch.optim.AdamW(h.parameters(), lr=3e-4, weight_decay=1e-4); esc = torch.amp.GradScaler()
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-4, total_steps=pasos, pct_start=0.1)
        for it in range(pasos):
            xs, ys = zip(*[recorte(*random.choice(tr)[1:], escala=True) for _ in range(LOTE)])
            l = perdida(logits(b, h, torch.stack(xs).to(dev)).float(), torch.stack(ys).to(dev), 3.0)
            opt.zero_grad(); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step()
        h.eval()
        for n, rgb, msk in te:
            p = predecir(b, h, rgb) > 0.5; v = msk >= 0; g = msk == 1
            I += (p & g & v).sum(); U += ((p | g) & v).sum(); P += (p & v).sum(); T += (g & v).sum()
            puntajes.append(('humedad' if g.any() else 'civil_sin_humedad', n, float((p & v).mean())))
            cv2.imencode('.jpg', cv2.cvtColor(np.where(p[..., None], (0.5 * rgb + [0, 60, 127]).astype(np.uint8), rgb), cv2.COLOR_RGB2BGR))[1].tofile(str(S / f'oof_{n}.jpg'))
        for n, rgb in sn: pr.setdefault(n, []).append(float((predecir(b, h, rgb) > 0.5).mean()))
        torch.save(h.state_dict(), S / f'fold{f}.pt')
        print(f'partición {f}: {len(te)} fotos de prueba', flush=True)
    for n, v in pr.items(): puntajes.append(('sana', n, float(np.mean(v))))
    pos = np.array([s for g, _, s in puntajes if g == 'humedad']); neg = np.array([s for g, _, s in puntajes if g == 'sana'])
    u = np.percentile(neg, 90)
    res = dict(anotacion=QUE, semilla=SEM, particion=str(_op('--particion')), dice=round(float(2 * I / max(P + T, 1)), 3), iou=round(float(I / max(U, 1)), 3),
               precision=round(float(I / max(P, 1)), 3), recall=round(float(I / max(T, 1)), 3),
               auc_foto=round(float(((pos[:, None] > neg[None]) + 0.5 * (pos[:, None] == neg[None])).mean()), 3),
               detecta=f'{int((pos > u).sum())}/{len(pos)}', falsas=f'{int((neg > u).sum())}/{len(neg)}')
    json.dump(res, open(S / 'resultados.json', 'w'), indent=1)
    with open(S / 'puntajes.csv', 'w', newline='', encoding='utf-8-sig') as fh: csv.writer(fh).writerows([('grupo', 'foto', 'area_humedad')] + puntajes)
    print('RESULTADO fuera de partición:', json.dumps(res), flush=True)
