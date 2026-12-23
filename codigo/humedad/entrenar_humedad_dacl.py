"""Paso 1 de humedad: preentrena DeepLabV3+ (efficientnet-b3, base BFDD) con humedad de dacl10k (preparar_humedad_dacl.py).
Paso 2: afinar con las 47 fotos de Civil:  python entrenar_humedad_civil.py <export> --base runs_local/humedad_dacl/best.pt --salida humedad_civil_v3
Uso: python entrenar_humedad_dacl.py [epocas=12] [--externos no|limpios|todos] [--salida carpeta] [--probar]
     (GPU; no correr mientras entrena otro modelo). --externos suma Roboflow revisado al entrenamiento; la validación sigue siendo dacl10k.
Salida: runs_local/<salida, por defecto humedad_dacl>/best.pt (mejor IoU en validation de dacl10k) y log.json
"""
import sys, csv, json, random, time
from pathlib import Path
import numpy as np, cv2, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp

def _op(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d

B = Path(__file__).resolve().parent; O = B / 'runs_local' / 'humedad_dacl'
EPOCAS = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 12
# --externos no | limpios | todos   (Roboflow revisado, runs_local/humedad_externos; ver su DECISIONES.md)
#   limpios = solo las fuentes 'preentrenar' (PECC-UnB, CODEBRIM, PPF 2: máscaras más finas)
#   todos   = además las de 'entrenar' (Mixed Defects, All, heritage, ...)
EXT = _op('--externos', 'no')
S = B / 'runs_local' / _op('--salida', 'humedad_dacl'); S.mkdir(parents=True, exist_ok=True)   # best.pt y log.json van aquí
CROP, LOTE = 512, 8
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda'; random.seed(0); np.random.seed(0); torch.manual_seed(0)

filas = list(csv.DictReader(open(O / 'lista.csv', encoding='utf-8')))
tr = [(O, f['nombre']) for f in filas if f['split'] == 'train']; va = [(O, f['nombre']) for f in filas if f['split'] == 'validation']
if EXT != 'no':
    E = B / 'runs_local' / 'humedad_externos'
    usos = {'limpios': {'preentrenar'}, 'todos': {'preentrenar', 'entrenar'}}[EXT]
    ext = [(E, f['nombre']) for f in csv.DictReader(open(E / 'lista.csv', encoding='utf-8')) if f['uso'] in usos]
    print('externos', EXT, len(ext), flush=True); tr += ext
print(len(tr), 'entrenamiento ·', len(va), 'validación (dacl10k)', flush=True)

def leer(k):
    d, n = k
    im = cv2.imdecode(np.fromfile(str(d / 'img' / f'{n}.jpg'), np.uint8), cv2.IMREAD_COLOR)
    if im is None: im = cv2.imdecode(np.fromfile(str(next((d / 'img').glob(f'{n}.*'))), np.uint8), cv2.IMREAD_COLOR)
    m = cv2.imdecode(np.fromfile(str(d / 'mask' / f'{n}.png'), np.uint8), 0)
    if m.shape != im.shape[:2]: m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB), m

def norm(x): return torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))

def recorte(k):
    im, m = leer(k); H, W = m.shape
    if min(H, W) < CROP:
        e = CROP / min(H, W); im = cv2.resize(im, None, fx=e, fy=e); m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST); H, W = m.shape
    y = random.randint(0, H - CROP); x = random.randint(0, W - CROP)
    im, m = im[y:y + CROP, x:x + CROP], m[y:y + CROP, x:x + CROP]
    if random.random() < 0.5: im, m = im[:, ::-1], m[:, ::-1]
    im = np.clip(im.astype(np.float32) * random.uniform(0.75, 1.25) + random.uniform(-20, 20), 0, 255).astype(np.uint8)
    return norm(np.ascontiguousarray(im)), torch.from_numpy(np.ascontiguousarray(m)).long()

if '--probar' in sys.argv:          # revisa que todo se lea, sin entrenar
    for k in random.sample(tr, 30) + va[:5]:
        im, g = leer(k); assert im.shape[:2] == g.shape and set(np.unique(g)) <= {0, 1}, k
    print('lectura OK'); sys.exit()

m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=6)
m.load_state_dict(torch.load(B / 'runs_local' / 'bfdd' / 'best.pt', map_location='cpu')['model'])
m.segmentation_head[0] = torch.nn.Conv2d(m.segmentation_head[0].in_channels, 1, kernel_size=1)
m = m.to(dev)
opt = torch.optim.AdamW(m.parameters(), lr=2e-4, weight_decay=1e-4)
pasos = len(tr) // LOTE
sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-4, total_steps=EPOCAS * pasos)
esc = torch.amp.GradScaler()

def perdida(o, t):
    t = t.float()[:, None]
    bce = F.binary_cross_entropy_with_logits(o, t, pos_weight=torch.tensor(2.0, device=dev))
    p = torch.sigmoid(o); dice = 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
    return bce + dice

@torch.no_grad()
def validar():
    m.eval(); I = U = 0
    for k in va:
        im, g = leer(k); H, W = g.shape
        x = norm(cv2.copyMakeBorder(im, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT))[None].to(dev)
        with torch.autocast('cuda'): p = (torch.sigmoid(m(x).float())[0, 0, :H, :W] > 0.5).cpu().numpy()
        I += (p & (g == 1)).sum(); U += (p | (g == 1)).sum()
    m.train(); return float(I / max(U, 1))

mejor, log = -1, []
for ep in range(EPOCAS):
    random.shuffle(tr); t0 = time.time(); tot = 0
    for i in range(pasos):
        xs, ys = zip(*[recorte(k) for k in tr[i * LOTE:(i + 1) * LOTE]])
        x = torch.stack(xs).to(dev); y = torch.stack(ys).to(dev)
        with torch.autocast('cuda'): l = perdida(m(x).float(), y)
        opt.zero_grad(); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step(); tot += l.item()
    iou = validar(); log.append(dict(epoca=ep + 1, perdida=tot / pasos, iou_val=iou))
    print(f'época {ep + 1}/{EPOCAS} · pérdida {tot / pasos:.3f} · IoU humedad (validación dacl10k) {iou:.3f} · {time.time() - t0:.0f} s', flush=True)
    if iou > mejor: mejor = iou; torch.save({'model': m.state_dict(), 'iou_val': iou, 'clases': 1, 'externos': EXT}, S / 'best.pt')
json.dump(log, open(S / 'log.json', 'w'), indent=1)
print('mejor IoU en validación', round(mejor, 3))
