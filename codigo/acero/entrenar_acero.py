"""Modelo de ACERO EXPUESTO (segmentación binaria acero / no acero) en esta laptop.

Datos (Modelos_pendientes/acero/):
  - acero_hrcds.zip: HRCDS, imágenes + máscaras PNG (train 1000 / test 100). Valores: 0 fondo, 1 grieta, 2 desprendimiento, 3 corrosión (se ignora), 4 acero expuesto (= acero).
  - acero_dacl10k_rebar.zip: dacl10k (CC BY-NC, solo uso no comercial), 877 fotos con polígonos 'ExposedRebars' (train 773 / val 104).
  - acero_propias_14.zip: 14 fotos propias con acero expuesto (sin máscara): solo para PROBAR (¿detecta acero en la foto?).
Modelo: U-Net efficientnet-b3 (segmentation_models_pytorch), CE+Dice, recortes 512, 30 épocas.
Uso:  python entrenar_acero.py probar     (extrae y cuenta, no entrena)
      python entrenar_acero.py entrenar   (entrena, evalúa y prueba las 14 propias)
Salida: runs_local/acero_v1/ (modelo.pt, resultado.json, propias/*.jpg)
"""
import sys, json, zipfile, random, glob, time
from pathlib import Path
import numpy as np, cv2, torch
import segmentation_models_pytorch as smp
from torch.utils.data import Dataset, DataLoader

def _op(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d

# Externos (Roboflow revisado, runs_local/acero_externos; ver su DECISIONES.md). Por defecto SÍ se usan:
#   entrenar + negativo_oxido -> 90 % entrenamiento / 10 % validación ('ext'); debil -> solo con --debil; prueba (dron) -> solo se evalúa ('uav')
#   --sin-externos  repite acero_v1 tal cual.   --salida carpeta (por defecto acero_v2 con externos, acero_v1 sin)
EXT = '--sin-externos' not in sys.argv; DEBIL = '--debil' in sys.argv
B = Path(__file__).resolve().parent; SRC = B.parent / 'Modelos_pendientes' / 'acero'
D = B / 'runs_local' / 'acero_datos'; OUT = B / 'runs_local' / _op('--salida', 'acero_v2' if EXT else 'acero_v1'); OUT.mkdir(parents=True, exist_ok=True)
modo = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'probar'
LADO, CROP, EP, BS = 1024, 512, 30, 4
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
random.seed(0); np.random.seed(0); torch.manual_seed(0)

for z in ('acero_hrcds.zip', 'acero_dacl10k_rebar.zip', 'acero_propias_14.zip'):
    marca = D / (z + '.ok')
    if not marca.exists():
        D.mkdir(parents=True, exist_ok=True); zipfile.ZipFile(SRC / z).extractall(D); marca.write_text('ok'); print('extraído', z)


def leer(p, flag=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), flag)


# --- lista de (imagen, función que da la máscara, partición)
items = []
H = D / 'HRCDS'
for p in sorted((H / 'train_image').glob('*.*')):
    items.append(('hrcds', p, H / 'train_mask' / f'{p.stem}_mask.png', 'train'))
for p in sorted((H / 'test_image').glob('*.*')):
    items.append(('hrcds', p, H / 'test_mask' / f'{p.stem}_mask.png', 'val'))
DA = D / 'dacl10k_rebar'; sj = DA / 'samples.json'
dacl = {}
if sj.exists():
    S = json.load(open(sj, encoding='utf-8')); S = S.get('samples', S)
    for s in S:
        fp = DA / s['filepath'] if not Path(s['filepath']).is_absolute() else Path(s['filepath'])
        if not fp.exists():
            c = list(DA.glob('data/*/' + Path(s['filepath']).name)); fp = c[0] if c else fp
        polys = [pl['points'] for pl in (s.get('semseg_ground_truth_filled') or {}).get('polylines', []) if pl.get('label') == 'ExposedRebars']
        tags = s.get('tags', [])
        dacl[str(fp)] = polys
        items.append(('dacl', fp, None, 'val' if 'validation' in tags else 'train'))
if EXT:
    import csv, zlib
    X = B / 'runs_local' / 'acero_externos'
    for f in csv.DictReader(open(X / 'lista.csv', encoding='utf-8')):
        n, uso = f['nombre'], f['uso']
        if uso == 'prueba': sp = 'uav'
        elif uso == 'debil' and not DEBIL: continue
        else: sp = 'val' if uso != 'debil' and zlib.crc32(n.encode()) % 10 == 0 else 'train'
        items.append(('ext', X / 'img' / f'{n}.jpg', X / 'mask' / f'{n}.png', sp))
print('imágenes:', {k: sum(1 for i in items if i[3] == k) for k in ('train', 'val')}, '| hrcds', sum(i[0] == 'hrcds' for i in items), '| dacl', sum(i[0] == 'dacl' for i in items))


def cargar(it):
    src, p, mp, _ = it
    im = cv2.cvtColor(leer(p), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    if src == 'hrcds':
        m0 = cv2.resize(leer(mp, cv2.IMREAD_GRAYSCALE), (w, h), interpolation=cv2.INTER_NEAREST)
        m = (m0 == 4).astype(np.uint8); m[m0 == 3] = 255   # HRCDS: 4 = acero expuesto; 3 = corrosión (dudosa) -> ignorar
    elif src == 'ext':                                   # ya viene 0 resto · 1 varilla · 255 mancha de óxido
        m = cv2.resize(leer(mp, cv2.IMREAD_GRAYSCALE), (w, h), interpolation=cv2.INTER_NEAREST)
    else:
        m = np.zeros((h, w), np.uint8)
        for anillos in dacl[str(p)]:
            for r in anillos:
                cv2.fillPoly(m, [np.round(np.array(r) * [w, h]).astype(np.int32)], 1)
    e = LADO / max(h, w)
    if e < 1:
        im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA); m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST)
    return im, m


class DS(Dataset):
    def __init__(s, its, train): s.its, s.train = its, train
    def __len__(s): return len(s.its)
    def __getitem__(s, i):
        im, m = cargar(s.its[i])
        if s.train:
            h, w = m.shape; ph, pw = max(0, CROP - h), max(0, CROP - w)
            if ph or pw: im = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT_101); m = cv2.copyMakeBorder(m, 0, ph, 0, pw, cv2.BORDER_CONSTANT, value=0)
            y = random.randint(0, m.shape[0] - CROP); x = random.randint(0, m.shape[1] - CROP)
            im, m = im[y:y + CROP, x:x + CROP], m[y:y + CROP, x:x + CROP]
            if random.random() < .5: im, m = im[:, ::-1], m[:, ::-1]
            im = np.clip(im.astype(np.float32) * random.uniform(.75, 1.25) + random.uniform(-20, 20), 0, 255)
        else:
            h, w = m.shape; ph, pw = (-h) % 32, (-w) % 32
            im = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT_101); m = cv2.copyMakeBorder(m, 0, ph, 0, pw, cv2.BORDER_CONSTANT, value=0)
        x = (np.asarray(im, np.float32) / 255 - MEAN) / STD
        return torch.from_numpy(x.transpose(2, 0, 1).copy()), torch.from_numpy(np.ascontiguousarray(m).astype(np.int64))


tr = [i for i in items if i[3] == 'train']; va = [i for i in items if i[3] == 'val']
if modo == 'probar':
    im, m = cargar(tr[0]); print('ejemplo', tr[0][1].name, im.shape, 'acero %', round(100 * (m == 1).mean(), 2))
    im, m = cargar([i for i in items if i[0] == 'dacl'][0]) if dacl else (im, m); print('ejemplo dacl acero %', round(100 * m.mean(), 2))
    ex = [i for i in items if i[0] == 'ext']
    print('externos por partición:', {k: sum(i[3] == k for i in ex) for k in ('train', 'val', 'uav')})
    for it in random.sample(ex, min(40, len(ex))):
        im, m = cargar(it); assert im.shape[:2] == m.shape and set(np.unique(m)) <= {0, 1, 255}, it[1]
    if ex: print('externos: lectura OK')
    print('GPU:', torch.cuda.is_available()); sys.exit()

dev = 'cuda'
model = smp.Unet('efficientnet-b3', encoder_weights='imagenet', classes=2).to(dev)
ce = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, 3.0], device=dev), ignore_index=255); dice = smp.losses.DiceLoss('multiclass', ignore_index=255)
opt = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
dl = DataLoader(DS(tr, True), batch_size=BS, shuffle=True, num_workers=0, drop_last=True)
sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-4, total_steps=EP * len(dl), pct_start=0.1)
scaler = torch.amp.GradScaler('cuda'); t0 = time.time()
for ep in range(EP):
    model.train(); tot = 0
    for x, y in dl:
        x, y = x.to(dev), y.to(dev); opt.zero_grad()
        with torch.autocast('cuda'):
            o = model(x); loss = ce(o, y) + dice(o, y)
        scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sch.step(); tot += loss.item()
    print(f'época {ep + 1}/{EP} | pérdida {tot / len(dl):.3f} | {(time.time() - t0) / 60:.0f} min', flush=True)
    torch.save({'model': model.state_dict(), 'ep': ep + 1}, OUT / 'modelo.pt')

# --- evaluación (IoU acero) por fuente
model.eval(); res = {}
uav = [i for i in items if i[3] == 'uav']
for src in ('hrcds', 'dacl', 'ext', 'uav'):      # ext = 10 % retenido de Roboflow · uav = viaducto con dron (nunca entrenado)
    I = U = 0
    for it in [i for i in (uav if src == 'uav' else va) if i[0] == ('ext' if src == 'uav' else src)]:
        x, y = DS([it], False)[0]
        with torch.no_grad(), torch.autocast('cuda'):
            p = model(x[None].to(dev)).argmax(1)[0].cpu().numpy()
        t = y.numpy(); k = t != 255; I += int(((p == 1) & (t == 1) & k).sum()); U += int((((p == 1) | (t == 1)) & k).sum())
    res[f'iou_acero_{src}'] = round(I / max(U, 1), 3)
# --- prueba en las 14 fotos propias (sin máscara): % de píxeles de acero detectado
pr = {}; (OUT / 'propias').mkdir(exist_ok=True)
for p in sorted((D / 'acero_propias_14').glob('*.jpg')) + sorted((D / 'acero_propias_14').glob('*.JPG')):
    im = cv2.cvtColor(leer(p), cv2.COLOR_BGR2RGB); e = LADO / max(im.shape[:2]); im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]; ph, pw = (-h) % 32, (-w) % 32; imp = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT_101)
    x = torch.from_numpy((((imp.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)).copy())[None].to(dev)
    with torch.no_grad(), torch.autocast('cuda'):
        pm = model(x).argmax(1)[0].cpu().numpy()[:h, :w]
    pr[p.stem] = round(100 * float(pm.mean()), 2)
    o = cv2.cvtColor(im, cv2.COLOR_RGB2BGR); ov = o.copy(); ov[pm == 1] = (0, 0, 255)
    cv2.imencode('.jpg', np.hstack([o, cv2.addWeighted(o, .5, ov, .5, 0)]))[1].tofile(str(OUT / 'propias' / f'{p.stem}.jpg'))
res['propias_%acero'] = pr; res['propias_detectadas'] = sum(v > 0.1 for v in pr.values()); res['minutos'] = round((time.time() - t0) / 60, 1)
json.dump(res, open(OUT / 'resultado.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('LISTO', res)
