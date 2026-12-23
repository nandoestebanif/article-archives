"""Ajuste fino del modelo de GRIETAS (DeepLabV3+ efficientnet-b3, 1 clase) con Roboflow revisado (runs_local/grietas_externos).

Parte del modelo actual de la app (../descarga/best.pt, entrenado con ~15 mil de CrackSeg9k + CUBIT + Dais) y lo afina con
muros tarrajeados y ladrillo. Tasa de aprendizaje baja y pocas épocas para que no olvide lo anterior (línea fina).
OJO: estas máscaras son más gruesas que la grieta real -> el modelo sirve para DETECTAR y ubicar; el ancho se mide aparte.

Datos: lista.csv  uso = entrenar (90 % entrenamiento / 10 % validación, por nombre) · debil (solo con --debil, nunca en validación)
Evaluación (el modelo base y el nuevo, igual que en la app: mosaico 512, umbral 0,7, grieta mínima 0,05 % de la foto):
  1. IoU de grieta en el 10 % retenido de Roboflow
  2. Fotos reales de Lima: Data/Etapa3_Patologias/grietas (todas tienen grieta -> % detectadas)
                           Data/Etapa3_Patologias/sanos_y_confusores (sin grieta -> % falsas alarmas)
     + imágenes base | nuevo en runs_local/<salida>/reales/ para mirarlas
Uso:  python entrenar_grietas.py probar                 (revisa lectura, no entrena)
      python entrenar_grietas.py entrenar [--debil] [--epocas 8] [--salida grietas_v2] [--negativos runs_local/grietas_negativos] [--lr 5e-5]
--negativos: muros SIN grieta (lista.csv: nombre,repetir · img/ · mask/ opcional con 2 = donde el modelo actual daba falsa alarma,
para centrar ahí los recortes; en la pérdida cuenta como fondo). Nunca deben incluir las fotos de prueba.
Salida: runs_local/<salida>/best.pt (mismo formato que descarga/best.pt), resultado.json, log.json
"""
import sys, csv, json, random, time, zlib
from pathlib import Path
import numpy as np, cv2, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp


def _op(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


B = Path(__file__).resolve().parent; X = B / 'runs_local' / 'grietas_externos'
BASE = B.parent / 'descarga' / 'best.pt'; REALES = B.parent / 'Data' / 'Etapa3_Patologias'
modo = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'probar'
EP = int(_op('--epocas', 8)); DEBIL = '--debil' in sys.argv
OUT = B / 'runs_local' / _op('--salida', 'grietas_v2'); OUT.mkdir(parents=True, exist_ok=True)
CROP, LOTE, LR = 512, 8, float(_op('--lr', 5e-5))
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
random.seed(0); np.random.seed(0); torch.manual_seed(0)


def leer(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


tr, va = [], []
for f in csv.DictReader(open(X / 'lista.csv', encoding='utf-8')):
    n = f['nombre']
    if not (X / 'mask' / f'{n}.png').exists(): continue          # 5 nombres repetidos entre zips quedaron con una sola copia
    if f['uso'] == 'debil':
        if DEBIL: tr.append(n)
    elif zlib.crc32(n.encode()) % 10 == 0: va.append(n)
    else: tr.append(n)
print(f'{len(tr)} entrenamiento · {len(va)} validación (Roboflow retenido) · débiles {"sí" if DEBIL else "no"}', flush=True)


NEG = B / _op('--negativos') if _op('--negativos') else None
negativos = set()
if NEG:
    for f in csv.DictReader(open(NEG / 'lista.csv', encoding='utf-8')):
        negativos.add(f['nombre']); tr += [f['nombre']] * int(f['repetir'])
    print(f'+ {len(negativos)} muros sin grieta ({sum(n in negativos for n in tr)} recortes por época)', flush=True)


def cargar(n):
    d = NEG if n in negativos else X
    im = leer(d / 'img' / f'{n}.jpg')
    m = leer(d / 'mask' / f'{n}.png', cv2.IMREAD_GRAYSCALE) if (d / 'mask' / f'{n}.png').exists() else np.zeros(im.shape[:2], np.uint8)
    if m.shape != im.shape[:2]: m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB), m


def norm(x): return torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())


def recorte(n):
    im, m = cargar(n); H, W = m.shape
    if min(H, W) < CROP:
        e = CROP / min(H, W); im = cv2.resize(im, None, fx=e, fy=e); m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST); H, W = m.shape
    ys, xs = np.nonzero(m > 0)                                  # grieta, o falsa alarma del modelo actual en los negativos
    if len(ys) and random.random() < 0.7:                       # 70 % de recortes centrados cerca
        k = random.randrange(len(ys)); y = int(np.clip(ys[k] - random.randint(0, CROP - 1), 0, H - CROP)); x = int(np.clip(xs[k] - random.randint(0, CROP - 1), 0, W - CROP))
    else:
        y = random.randint(0, H - CROP); x = random.randint(0, W - CROP)
    im, m = im[y:y + CROP, x:x + CROP], m[y:y + CROP, x:x + CROP]
    if random.random() < 0.5: im, m = im[:, ::-1], m[:, ::-1]
    if random.random() < 0.5: im, m = im[::-1], m[::-1]
    im = np.clip(im.astype(np.float32) * random.uniform(0.75, 1.25) + random.uniform(-20, 20), 0, 255).astype(np.uint8)
    return norm(im), torch.from_numpy(np.ascontiguousarray(m == 1)).long()


def modelo(base=True):
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
    if base: m.load_state_dict(torch.load(BASE, map_location='cpu')['model'])
    return m.to(dev)


@torch.no_grad()
def mapa(m, rgb, T=512, S=384, umbral=0.7, area_min=0.0005):
    """Igual que grietas_por_elemento.grietas (lo que usa la app): mosaico 512/384 con volteos, umbral 0,7, quita manchas chicas."""
    H, W = rgb.shape[:2]
    if H < T or W < T: rgb = cv2.copyMakeBorder(rgb, 0, max(0, T - H), 0, max(0, T - W), cv2.BORDER_REFLECT_101)
    h2, w2 = rgb.shape[:2]; x = ((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)
    acc = np.zeros((h2, w2), np.float32); cnt = np.zeros((h2, w2), np.float32)
    ys = list(range(0, h2 - T + 1, S)) + ([h2 - T] if (h2 - T) % S else []); xs = list(range(0, w2 - T + 1, S)) + ([w2 - T] if (w2 - T) % S else [])
    for y in ys:
        for x0 in xs:
            t = torch.from_numpy(x[:, y:y + T, x0:x0 + T].copy())[None].to(dev); p = 0
            for fl in ((), (3,), (2,), (2, 3)):
                tt = torch.flip(t, fl) if fl else t
                with torch.autocast(dev, enabled=dev == 'cuda'): o = torch.sigmoid(m(tt).float())
                p = p + (torch.flip(o, fl) if fl else o)
            acc[y:y + T, x0:x0 + T] += (p / 4)[0, 0].cpu().numpy(); cnt[y:y + T, x0:x0 + T] += 1
    mk = (acc / np.maximum(cnt, 1) > umbral).astype(np.uint8)[:H, :W]
    k, cc, st, _ = cv2.connectedComponentsWithStats(mk)
    for i in range(1, k):
        if st[i, cv2.CC_STAT_AREA] < area_min * H * W: mk[cc == i] = 0
    return mk


def reducir(rgb, lado=768):                                     # la app analiza a 768 px
    e = lado / max(rgb.shape[:2]); return cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else rgb


def evaluar(m, nombre, guardar=None):
    m.eval(); I = U = 0
    for n in va:
        im, g = cargar(n); p = mapa(m, reducir(im)); g = cv2.resize(g, (p.shape[1], p.shape[0]), interpolation=cv2.INTER_NEAREST)
        I += int(((p == 1) & (g == 1)).sum()); U += int(((p == 1) | (g == 1)).sum())
    r = {'iou_roboflow_retenido': round(I / max(U, 1), 3)}
    for clave, carpeta in (('reales_con_grieta', REALES / 'grietas'), ('sanos_y_confusores', REALES / 'sanos_y_confusores')):
        fs = sorted(p for p in carpeta.rglob('*') if p.suffix.lower() in ('.jpg', '.jpeg', '.png')); det = 0
        for f in fs:
            rgb = reducir(cv2.cvtColor(leer(f), cv2.COLOR_BGR2RGB)); p = mapa(m, rgb); det += int(p.any())
            if guardar is not None:
                o = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR); o[cv2.dilate(p, np.ones((3, 3), np.uint8)) > 0] = (0, 0, 255)
                guardar.setdefault(f'{clave}/{f.stem}', []).append(o)
        r[clave] = f'{det}/{len(fs)}'
    print(nombre, r, flush=True); return r


if modo == 'probar':
    for n in random.sample(tr, 30) + va[:5]:
        im, g = cargar(n); assert im.shape[:2] == g.shape and set(np.unique(g)) <= ({0, 2} if n in negativos else {0, 1}), n
        x, y = recorte(n); assert x.shape == (3, CROP, CROP) and y.shape == (CROP, CROP)
    print('lectura OK · modelo base existe:', BASE.exists(), '· GPU:', torch.cuda.is_available()); sys.exit()

vis = {}
res = {'base (descarga/best.pt)': evaluar(modelo(), 'BASE', vis)}
m = modelo(); m.train()
opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=1e-4); pasos = len(tr) // LOTE
sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=LR, total_steps=EP * pasos, pct_start=0.1)
esc = torch.amp.GradScaler()


def perdida(o, t):
    t = t.float()[:, None]
    bce = F.binary_cross_entropy_with_logits(o, t, pos_weight=torch.tensor(3.0, device=dev))
    p = torch.sigmoid(o); dice = 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
    return bce + dice


mejor, log, t0 = -1, [], time.time()
for ep in range(EP):
    random.shuffle(tr); tot = 0; m.train()
    for i in range(pasos):
        xs, ys = zip(*[recorte(n) for n in tr[i * LOTE:(i + 1) * LOTE]])
        x = torch.stack(xs).to(dev); y = torch.stack(ys).to(dev)
        with torch.autocast('cuda'): l = perdida(m(x).float(), y)
        opt.zero_grad(); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step(); tot += l.item()
    r = evaluar(m, f'época {ep + 1}/{EP} · pérdida {tot / pasos:.3f} · {(time.time() - t0) / 60:.0f} min'); log.append(dict(epoca=ep + 1, perdida=tot / pasos, **r))
    if r['iou_roboflow_retenido'] > mejor:
        mejor = r['iou_roboflow_retenido']; torch.save({'model': m.state_dict(), 'epoca': ep + 1, **r}, OUT / 'best.pt')
json.dump(log, open(OUT / 'log.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

m = modelo(False); m.load_state_dict(torch.load(OUT / 'best.pt', map_location='cpu')['model'])
res['nuevo (mejor época)'] = evaluar(m, 'NUEVO', vis); res['minutos'] = round((time.time() - t0) / 60, 1)
(OUT / 'reales').mkdir(exist_ok=True)
for k, (a, b) in vis.items():                                 # izquierda: base · derecha: nuevo
    cv2.imencode('.jpg', np.hstack([a, b]))[1].tofile(str(OUT / 'reales' / (k.replace('/', '__') + '.jpg')))
json.dump(res, open(OUT / 'resultado.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('LISTO', res)
print('OJO: no reemplazar descarga/best.pt si empeora en fotos reales (detectadas baja o falsas alarmas sube).')
