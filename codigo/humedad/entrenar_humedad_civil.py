"""Afina el modelo de humedad con las fotos anotadas por Civil (Roboflow COCO), partiendo del modelo BFDD.
5 particiones agrupando fotos de la misma serie (misma casa); métricas fuera de partición:
- Dice/IoU por píxel contra la anotación de Civil
- detección por foto: humedad (47 de Civil) vs fotos sanas de campo (65) → AUC

Notas de los datos: Roboflow exportó algunas fotos SIN girar mientras las coordenadas son de la foto derecha →
si el tamaño no coincide con el JSON se gira 90° horario. Hay segmentaciones en polígono y en RLE. 'Omitir' = ignorar.
Uso (.venv_gpu, desde Para_Colab):  python entrenar_humedad_civil.py <carpeta export roboflow>
"""
import sys, json, re, random, csv
from pathlib import Path
import numpy as np, cv2, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp
from pycocotools import mask as mu

R = Path(sys.argv[1])
_op = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
BASE = _op('--base')                       # p. ej. runs_local/humedad_dacl/best.pt (1 clase, preentrenado con dacl10k)
OUT = Path(__file__).parent / 'runs_local' / _op('--salida', 'humedad_civil_v2'); OUT.mkdir(parents=True, exist_ok=True)
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda'; random.seed(0); np.random.seed(0); torch.manual_seed(0)
LADO, CROP, EPOCAS, K = 1024, 512, 40, 5

d = json.load(open(R / 'train' / '_annotations.coco.json', encoding='utf-8'))
cats = {c['id']: c['name'] for c in d['categories']}
por = {}
for a in d['annotations']: por.setdefault(a['image_id'], []).append(a)

def cargar(im):
    bgr = cv2.imread(str(R / 'train' / im['file_name']), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if (bgr.shape[1], bgr.shape[0]) != (im['width'], im['height']): bgr = cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE)
    H, W = bgr.shape[:2]; gt = np.zeros((H, W), np.uint8); ign = np.zeros((H, W), np.uint8)
    for a in por.get(im['id'], []):
        dst = ign if cats[a['category_id']] == 'Omitir' else gt; sg = a['segmentation']
        if isinstance(sg, dict):
            dst[mu.decode(mu.frPyObjects(sg, H, W) if isinstance(sg['counts'], list) else sg) > 0] = 1
        else:
            for s in sg: cv2.fillPoly(dst, [np.array(s, np.float32).reshape(-1, 2).astype(np.int32)], 1)
    m = gt.astype(np.int64); m[ign > 0] = -1
    e = LADO / max(H, W)
    bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    m = cv2.resize(m.astype(np.int16), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), m

def nombre(im): return re.sub(r'_(jpe?g|JPG|png)\.rf\..*', '', im['file_name'])
def _seg(n):
    """segundos del día para fotos con fecha-hora en el nombre (DJI_YYYYMMDDHHMMSS, IMG_YYYYMMDD_HHMMSS...)"""
    m = re.search(r'(2026\d{4})_?(\d{2})(\d{2})(\d{2})', n)
    return (m.group(1), int(m.group(2)) * 3600 + int(m.group(3)) * 60 + int(m.group(4))) if m else None
def grupo(n):
    m = re.search(r'IMG_(\d{4})', n)
    if m and _seg(n) is None: return 'IMG' + str(int(m.group(1)) // 8)               # serie de fotos seguidas (IMG_33xx)
    t = _seg(n)
    return GRUPO_T.get(n, n) if t else n
datos = [(nombre(im),) + cargar(im) for im in d['images']]
# fotos con hora: se agrupan si hay menos de 5 minutos entre una y la siguiente (tomas casi iguales van juntas)
GRUPO_T = {}
con_t = sorted((_seg(n), n) for n, _, _ in datos if _seg(n))
g_id, prev = 0, None
for (dia, t), n in con_t:
    if prev and (dia != prev[0] or t - prev[1] > 300): g_id += 1
    GRUPO_T[n] = f'T{g_id}'; prev = (dia, t)
grupos = sorted(set(grupo(n) for n, _, _ in datos)); random.shuffle(grupos)
fold_de = {g: i % K for i, g in enumerate(grupos)}
print(len(datos), 'fotos,', len(grupos), 'grupos', flush=True)

def norm(rgb): return torch.from_numpy(((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))
def lote(items, n=8):
    xs, ms = [], []
    for _ in range(n):
        _, rgb, m = random.choice(items); H, W = m.shape
        e = random.uniform(0.6, 1.2); r2 = cv2.resize(rgb, None, fx=e, fy=e); m2 = cv2.resize(m.astype(np.int16), (r2.shape[1], r2.shape[0]), interpolation=cv2.INTER_NEAREST).astype(np.int64)
        if r2.shape[0] < CROP or r2.shape[1] < CROP:
            ph, pw = max(0, CROP - r2.shape[0]), max(0, CROP - r2.shape[1])
            r2 = cv2.copyMakeBorder(r2, 0, ph, 0, pw, cv2.BORDER_REFLECT); m2 = np.pad(m2, ((0, ph), (0, pw)), constant_values=-1)
        # recorte que contenga humedad la mitad de las veces
        ys, xs_ = np.where(m2 == 1)
        if len(ys) and random.random() < 0.5:
            k = random.randrange(len(ys)); y = int(np.clip(ys[k] - CROP // 2, 0, m2.shape[0] - CROP)); x = int(np.clip(xs_[k] - CROP // 2, 0, m2.shape[1] - CROP))
        else:
            y = random.randint(0, m2.shape[0] - CROP); x = random.randint(0, m2.shape[1] - CROP)
        r2, m2 = r2[y:y + CROP, x:x + CROP], m2[y:y + CROP, x:x + CROP]
        if random.random() < 0.5: r2, m2 = r2[:, ::-1], m2[:, ::-1]
        r2 = np.clip(r2.astype(np.float32) * random.uniform(0.75, 1.25) + random.uniform(-15, 15), 0, 255).astype(np.uint8)
        xs.append(norm(np.ascontiguousarray(r2))); ms.append(torch.from_numpy(np.ascontiguousarray(m2)))
    return torch.stack(xs).to(dev), torch.stack(ms).to(dev)

def modelo():
    if BASE:                                   # base ya de 1 clase (humedad de dacl10k)
        m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
        m.load_state_dict(torch.load(Path(__file__).parent / BASE, map_location='cpu')['model'])
        return m.to(dev)
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=6)
    m.load_state_dict(torch.load(Path(__file__).parent / 'runs_local' / 'bfdd' / 'best.pt', map_location='cpu')['model'])
    m.segmentation_head[0] = torch.nn.Conv2d(m.segmentation_head[0].in_channels, 1, kernel_size=1)   # 1 salida: humedad
    return m.to(dev)

def perdida(o, m):
    t = (m == 1).float()[:, None]; v = (m >= 0).float()[:, None]
    bce = F.binary_cross_entropy_with_logits(o, t, weight=v, pos_weight=torch.tensor(3.0, device=dev))
    p = torch.sigmoid(o) * v; dice = 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
    return bce + dice

@torch.no_grad()
def predecir(m, rgb):
    H, W = rgb.shape[:2]; x = cv2.copyMakeBorder(rgb, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT); x = norm(x)[None].to(dev)
    with torch.autocast('cuda'):
        o = torch.sigmoid(m(x).float()) + torch.sigmoid(m(torch.flip(x, (3,))).float()).flip(3)
    return (o / 2)[0, 0, :H, :W].cpu().numpy()

# fotos sanas de campo para la detección por foto
sanas = []
for p in sorted(Path(__file__).parents[1].joinpath('Data', 'Etapa3_Patologias', 'sanos_y_confusores').rglob('*.jpg')):
    b = cv2.imdecode(np.fromfile(str(p), np.uint8), 1); e = LADO / max(b.shape[:2]); sanas.append((p.stem, cv2.cvtColor(cv2.resize(b, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)))

I = U = P = T = 0; puntajes = []; pr_sanas = {}
for f in range(K):
    tr = [x for x in datos if fold_de[grupo(x[0])] != f]; te = [x for x in datos if fold_de[grupo(x[0])] == f]
    m = modelo(); opt = torch.optim.AdamW(m.parameters(), lr=2e-4, weight_decay=1e-4); scaler = torch.amp.GradScaler()
    pasos = EPOCAS * 12; sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-4, total_steps=pasos, pct_start=0.1)
    m.train()
    for it in range(pasos):
        x, y = lote(tr)
        with torch.autocast('cuda'): o = m(x)
        l = perdida(o.float(), y); opt.zero_grad(); scaler.scale(l).backward(); scaler.step(opt); scaler.update(); sch.step()
    m.eval()
    for n, rgb, msk in te:
        p = predecir(m, rgb) > 0.5; v = msk >= 0; g = msk == 1
        I += (p & g & v).sum(); U += ((p | g) & v).sum(); P += (p & v).sum(); T += (g & v).sum()
        puntajes.append(('humedad', n, float((p & v).mean())))
        cv2.imwrite(str(OUT / f'oof_{n}.jpg'), cv2.cvtColor(np.hstack([rgb, np.where(p[..., None], (0.5 * rgb + [0, 60, 127]).astype(np.uint8), rgb)]), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 75])
    for n, rgb in sanas:   # cada foto sana la ve el modelo de cada partición: se promedia
        pr_sanas.setdefault(n, []).append(float((predecir(m, rgb) > 0.5).mean()))
    torch.save({'model': m.state_dict(), 'nc': 1}, OUT / f'fold{f}.pt')
    print(f'partición {f}: {len(te)} fotos de prueba', flush=True)
for n, v in pr_sanas.items(): puntajes.append(('sana', n, float(np.mean(v))))
pos = np.array([s for g, _, s in puntajes if g == 'humedad']); neg = np.array([s for g, _, s in puntajes if g == 'sana'])
auc = float(((pos[:, None] > neg[None]) + 0.5 * (pos[:, None] == neg[None])).mean()); u = np.percentile(neg, 90)
res = dict(dice=round(float(2 * I / max(P + T, 1)), 3), iou=round(float(I / max(U, 1)), 3), precision=round(float(I / max(P, 1)), 3), recall=round(float(I / max(T, 1)), 3),
           auc_foto=round(auc, 3), detecta=f'{int((pos > u).sum())}/{len(pos)}', falsas=f'{int((neg > u).sum())}/{len(neg)}')
json.dump(res, open(OUT / 'resultados.json', 'w'), indent=1)
with open(OUT / 'puntajes.csv', 'w', newline='', encoding='utf-8-sig') as fh: csv.writer(fh).writerows([('grupo', 'foto', 'area_humedad')] + puntajes)
print('RESULTADO fuera de partición:', json.dumps(res), flush=True)
