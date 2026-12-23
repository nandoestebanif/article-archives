"""Variantes del modelo de elementos, con la MISMA receta de v13d (datos, particiones, semilla, aumentos, pérdida, épocas).

  python entrenar_elementos_variantes.py probar  <variante>           una pasada corta: revisa que todo funcione
  python entrenar_elementos_variantes.py entrenar <variante> [0 1 2 3 4]
  python entrenar_elementos_variantes.py comparar                     contra v13d, partición por partición
Variantes:  grande   = DINOv2-Large congelado + la misma cabeza          (cambia solo el codificador)
            detalle  = DINOv2-Base congelado + cabeza con 4 capas y una rama de bordes a 1/4   (cambia solo la cabeza)
            base     = v13d otra vez (control: con --semilla 1 dice cuánto cambia solo por el azar)
            grande_detalle = DINOv2-Large + la cabeza nueva
            pegar    = v13d + pega columnas y bandas de OTRA foto de entrenamiento (más variedad sin anotar)
            ajuste   = v13d pero las 4 últimas capas de DINOv2 también aprenden (despacio)
Varias de estas se comparan contra lo mismo: una que gane por poco puede ser azar; confirmarla con --semilla 1.
Datos: --datos <carpeta> con img/  mask/  particion.json   (por defecto, las carpetas de esta laptop)
Salida: runs_local/elementos_var/<variante>/fold<k>/  (resultado.json, confusion_todo.npy, modelo.pt sin el codificador)
Regla para adoptar (fijada antes de ver resultados): mejora (columna+banda)/2 en >= 4 de 5 particiones y en promedio >= +0,01,
sin bajar el mIoU promedio.
"""
import sys, json, re, random, time
from pathlib import Path
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
import segmentation_models_pytorch as smp

B = Path(__file__).resolve().parent
args = sys.argv[1:]
DATOS = None
if '--datos' in args:
    i = args.index('--datos'); DATOS = Path(args[i + 1]); del args[i:i + 2]
SEMILLA = 0
if '--semilla' in args:
    i = args.index('--semilla'); SEMILLA = int(args[i + 1]); del args[i:i + 2]
SUF = f'_s{SEMILLA}' if SEMILLA else ''
IMG = DATOS / 'img' if DATOS else B / 'runs_local' / '_elem_v9' / 'ds' / 'img'
MSK = DATOS / 'mask' if DATOS else B / 'runs_local' / '_elem_v13_borrador' / 'mask'
PART = DATOS / 'particion.json' if DATOS else B / 'runs_local' / '_elem_v13_borrador' / 'particion_v10.json'
REF = DATOS / 'v13d' if DATOS else B / 'runs_local' / 'elementos_v13d' / 'dinov2' / 'dinov2' / 'ep40'
OUT = B / 'runs_local' / 'elementos_var'

CLASES = ['fondo', 'muro', 'muro_ligero', 'columna', 'banda_concreto', 'ventana', 'puerta']
NC, LADO, CROP, EPOCAS, LOTE, LR = len(CLASES), 1024, 512, 40, 8, 1e-3
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda'

J = json.load(open(PART, encoding='utf-8'))
FD, GR, EXC = J['fold'], J['grupo'], J.get('excluir', {})
stems = [s for s in FD if (IMG / f'{s}.jpg').exists() and (MSK / f'{s}.png').exists()]


def particion(f):
    tr = [s for s in stems if FD[s] != f and f not in EXC.get(s, [])]; va = [s for s in stems if FD[s] == f]
    assert not {GR[s] for s in tr} & {GR[s] for s in va}, 'fuga: una casa en entrenamiento y validación'
    return tr, va


_CACHE = {}
def cargar(s):
    if s not in _CACHE:
        im = cv2.cvtColor(cv2.imdecode(np.fromfile(str(IMG / f'{s}.jpg'), np.uint8), 1), cv2.COLOR_BGR2RGB)
        m = cv2.imdecode(np.fromfile(str(MSK / f'{s}.png'), np.uint8), 0)
        e = LADO / max(im.shape[:2])
        im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
        _CACHE[s] = (im, cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST))
    return _CACHE[s]


def aug_foto(im):                                    # copia de entrenar_v13.py
    x = im.astype(np.float32)
    if random.random() < 0.8: x = x * random.uniform(0.7, 1.3) + random.uniform(-25, 25)
    if random.random() < 0.5: x = 255 * (np.clip(x, 0, 255) / 255) ** random.uniform(0.7, 1.5)
    x = np.clip(x, 0, 255).astype(np.uint8); r = random.random()
    if r < 0.25: x = cv2.GaussianBlur(x, (0, 0), random.uniform(0.6, 1.6))
    elif r < 0.45:
        b = cv2.GaussianBlur(x, (0, 0), 1.2); x = cv2.addWeighted(x, 1.6, b, -0.6, 0)
    return x


def pegar(im, m, otra):
    """pega las columnas y bandas de otra foto (del mismo lado de la partición) sobre esta"""
    im2, m2 = cargar(otra); h, w = m.shape
    im2 = cv2.resize(im2, (w, h), interpolation=cv2.INTER_AREA); m2 = cv2.resize(m2, (w, h), interpolation=cv2.INTER_NEAREST)
    if random.random() < 0.5: im2, m2 = im2[:, ::-1], m2[:, ::-1]
    dx = random.randint(-w // 4, w // 4); im2 = np.roll(im2, dx, 1); m2 = np.roll(m2, dx, 1)
    k = ((m2 == 3) | (m2 == 4)) & (m != 255)
    im, m = im.copy(), m.copy(); im[k] = im2[k]; m[k] = m2[k]
    return im, m


class Fachadas(Dataset):
    def __init__(self, st, train, repetir=8, con_pegado=False):
        self.st, self.train, self.con_pegado = st, train, con_pegado; self.n = len(st) * (repetir if train else 1)
    def __len__(self): return self.n
    def __getitem__(self, i):
        im, m = cargar(self.st[i % len(self.st)])
        if self.train:
            if self.con_pegado and random.random() < 0.5: im, m = pegar(im, m, random.choice(self.st))
            im = aug_foto(im); h, w = m.shape
            M = cv2.getRotationMatrix2D((w / 2, h / 2), random.uniform(-8, 8), random.uniform(0.7, 1.3))
            im = cv2.warpAffine(im, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            m = cv2.warpAffine(m, M, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
            if random.random() < 0.5: im, m = im[:, ::-1], m[:, ::-1]
            ph, pw = max(0, CROP - h), max(0, CROP - w)
            if ph or pw:
                im = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT_101)
                m = cv2.copyMakeBorder(m, 0, ph, 0, pw, cv2.BORDER_CONSTANT, value=255)
            y = random.randint(0, m.shape[0] - CROP); x = random.randint(0, m.shape[1] - CROP)
            im, m = im[y:y + CROP, x:x + CROP], m[y:y + CROP, x:x + CROP]
            im = np.clip(im.astype(np.float32) * random.uniform(0.75, 1.25) + random.uniform(-20, 20), 0, 255)
        else:
            h, w = m.shape; ph, pw = (-h) % 32, (-w) % 32
            im = cv2.copyMakeBorder(im, 0, ph, 0, pw, cv2.BORDER_REFLECT_101)
            m = cv2.copyMakeBorder(m, 0, ph, 0, pw, cv2.BORDER_CONSTANT, value=255)
        x = ((np.ascontiguousarray(im).astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)
        return torch.from_numpy(x), torch.from_numpy(np.ascontiguousarray(m).astype(np.int64))


def bloque(a, b, k=3):
    return nn.Sequential(nn.Conv2d(a, b, k, padding=k // 2, bias=False), nn.BatchNorm2d(b), nn.ReLU(inplace=True))


class Simple(nn.Module):
    """v13d: última capa de DINOv2 + cabeza pequeña"""
    def __init__(self, nombre):
        super().__init__()
        from transformers import Dinov2Model
        self.b = Dinov2Model.from_pretrained(nombre).requires_grad_(False)
        d = self.b.config.hidden_size
        self.h = nn.Sequential(nn.Conv2d(d, 256, 3, padding=1), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.Conv2d(256, NC, 1))

    def train(self, modo=True):
        super().train(modo); self.b.eval(); return self

    def rasgos(self, x, capas=False):
        H, W = x.shape[-2:]; h, w = -(-H // 14) * 14, -(-W // 14) * 14
        xi = F.interpolate(x, size=(h, w), mode='bilinear', align_corners=False)
        with torch.set_grad_enabled(self.ajusta and torch.is_grad_enabled()):
            o = self.b(pixel_values=xi, output_hidden_states=capas)
        def mapa(t): return t[:, 1:].transpose(1, 2).reshape(x.shape[0], -1, h // 14, w // 14).float()
        if not capas: return mapa(o.last_hidden_state)
        n = len(o.hidden_states) - 1
        return [mapa(self.b.layernorm(o.hidden_states[k])) for k in (n // 4, n // 2, 3 * n // 4, n)]

    def logits(self, x):
        return F.interpolate(self.h(self.rasgos(x)), size=x.shape[-2:], mode='bilinear', align_corners=False)

    def perdida(self, x, y):
        o = self.logits(x).float()
        return F.cross_entropy(o, y, ignore_index=255) + self.dice(o, y)

    dice = smp.losses.DiceLoss('multiclass', ignore_index=255)


    ajusta = False


class Ajuste(Simple):
    ajusta = True

    def __init__(self, nombre):
        super().__init__(nombre)
        for bloque_ in self.b.encoder.layer[-4:]: bloque_.requires_grad_(True)
        self.b.layernorm.requires_grad_(True)


class Detalle(Simple):
    """4 capas de DINOv2 (qué es cada cosa) + rama de convoluciones a 1/4 de la foto (dónde están los bordes)"""
    def __init__(self, nombre):
        super().__init__(nombre)
        d = self.b.config.hidden_size
        self.h = nn.Module()
        self.h.proy = nn.ModuleList([bloque(d, 96, 1) for _ in range(4)])
        self.h.mezcla = bloque(384, 192)
        self.h.bordes = nn.Sequential(nn.Conv2d(3, 32, 3, 2, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True),
                                      nn.Conv2d(32, 48, 3, 2, 1, bias=False), nn.BatchNorm2d(48), nn.ReLU(inplace=True))
        self.h.final = nn.Sequential(bloque(240, 128), bloque(128, 128), nn.Conv2d(128, NC, 1))

    def logits(self, x):
        f = self.h.mezcla(torch.cat([p(r) for p, r in zip(self.h.proy, self.rasgos(x, capas=True))], 1))
        e = self.h.bordes(x)
        f = F.interpolate(f, size=e.shape[-2:], mode='bilinear', align_corners=False)
        return F.interpolate(self.h.final(torch.cat([f, e], 1)), size=x.shape[-2:], mode='bilinear', align_corners=False)


VARIANTES = {'base': (Simple, 'facebook/dinov2-base'), 'grande': (Simple, 'facebook/dinov2-large'), 'detalle': (Detalle, 'facebook/dinov2-base'),
             'grande_detalle': (Detalle, 'facebook/dinov2-large'), 'pegar': (Simple, 'facebook/dinov2-base'), 'ajuste': (Ajuste, 'facebook/dinov2-base')}


@torch.no_grad()
def evaluar(modelo, va):
    modelo.eval(); cm = np.zeros((NC, NC), np.int64); ds = Fachadas(va, False)
    for i in range(len(va)):
        x, y = ds[i]; x = x[None].to(dev)
        with torch.autocast('cuda'):
            p = modelo.logits(x).float().softmax(1) + modelo.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
        p = p.argmax(1)[0].cpu().numpy().ravel(); t = y.numpy().ravel(); k = t != 255
        cm += np.bincount(t[k] * NC + p[k], minlength=NC * NC).reshape(NC, NC)
    return cm


def iou(cm): return np.diag(cm) / np.maximum(cm.sum(0) + cm.sum(1) - np.diag(cm), 1)


def _semilla(i): s = (torch.initial_seed() + i) % 2**32; random.seed(s); np.random.seed(s)


def correr(nombre, fold, corto=False):
    Clase, cod = VARIANTES[nombre]
    out = OUT / (nombre + SUF) / f'fold{fold}'; out.mkdir(parents=True, exist_ok=True)
    if (out / 'resultado.json').exists() and not corto:
        print(f'ya estaba: {nombre} partición {fold}'); return
    tr_s, va_s = particion(fold)
    if corto: tr_s, va_s = tr_s[:8], va_s[:3]
    random.seed(SEMILLA); np.random.seed(SEMILLA); torch.manual_seed(SEMILLA)
    import os
    nw = int(os.environ.get('SOCIS_WORKERS') or 0)   # 0 = como antes (5080/5090); >0 acelera si la GPU espera al procesador
    tr = DataLoader(Fachadas(tr_s, True, con_pegado=nombre == 'pegar'), batch_size=LOTE, shuffle=True, num_workers=nw,
                    drop_last=True, persistent_workers=nw > 0, worker_init_fn=_semilla if nw else None)
    modelo = Clase(cod).to(dev)
    ep_total = 1 if corto else EPOCAS
    grupos = [dict(params=[p for k, p in modelo.named_parameters() if p.requires_grad and not k.startswith('b.')], lr=LR)]
    lrs = [LR]
    base_ = [p for k, p in modelo.named_parameters() if p.requires_grad and k.startswith('b.')]
    if base_: grupos.append(dict(params=base_, lr=1e-5)); lrs.append(1e-5)
    opt = torch.optim.AdamW(grupos, weight_decay=1e-4)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lrs, total_steps=ep_total * len(tr), pct_start=0.1)
    esc = torch.amp.GradScaler('cuda'); t0 = time.time()
    print(f'▶ {nombre} · partición {fold} · {ep_total} épocas · {len(tr_s)} fotos', flush=True)
    for ep in range(1, ep_total + 1):
        modelo.train(); tot = 0
        for x, y in tr:
            with torch.autocast('cuda'): l = modelo.perdida(x.to(dev), y.to(dev))
            opt.zero_grad(set_to_none=True); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step(); tot += l.item()
        if ep % 5 == 0 or ep == ep_total or ep == 1:
            print(f'   época {ep:3d}/{ep_total} | pérdida {tot / len(tr):.3f} | {(time.time() - t0) / 60:.1f} min', flush=True)
    cm = evaluar(modelo, va_s); v = iou(cm)
    res = dict(variante=nombre, fold=fold, n_train=len(tr_s), n_val=len(va_s), minutos=round((time.time() - t0) / 60, 1),
               iou={c: float(v[k]) for k, c in enumerate(CLASES)}, miou=float(v[cm.sum(1) > 0].mean()),
               memoria_gb=round(torch.cuda.max_memory_allocated() / 1e9, 1))
    print(f'■ {nombre} · partición {fold}: mIoU {res["miou"]:.3f} · columna {v[3]:.3f} · banda {v[4]:.3f} · {res["memoria_gb"]} GB', flush=True)
    if corto: return
    np.save(out / 'confusion_todo.npy', cm)
    aprendidas = {k for k, p in modelo.named_parameters() if p.requires_grad}
    torch.save({k: w for k, w in modelo.state_dict().items() if not k.startswith('b.') or k in aprendidas}, out / 'modelo.pt')
    json.dump(res, open(out / 'resultado.json', 'w'), indent=1)


def comparar():
    for nombre in sorted(p.name for p in OUT.iterdir() if p.is_dir()):
        dirs = [OUT / nombre / f'fold{f}' for f in range(5)]
        if not all((d / 'confusion_todo.npy').exists() for d in dirs): continue
        dif, m_var, m_ref, suma, suma_r = [], [], [], 0, 0
        for f, d in enumerate(dirs):
            a, r = np.load(d / 'confusion_todo.npy'), np.load(REF / f'fold{f}' / 'confusion_todo.npy')
            va, vr = iou(a), iou(r); dif.append((va[3] + va[4]) / 2 - (vr[3] + vr[4]) / 2); suma = suma + a; suma_r = suma_r + r
            m_var.append(va.mean()); m_ref.append(vr.mean())
        gana = sum(x > 0 for x in dif) >= 4 and np.mean(dif) >= 0.01 and np.mean(m_var) >= np.mean(m_ref)
        print(f'\n{nombre}: (columna+banda)/2 por partición {[f"{x:+.3f}" for x in dif]} · media {np.mean(dif):+.3f}')
        print(f'   mIoU conjunto {iou(suma).mean():.3f}  (v13d {iou(suma_r).mean():.3f})  ->  {"SE ADOPTA" if gana else "NO se adopta"}')
        for k, c in enumerate(CLASES): print(f'   {c:15s} {iou(suma)[k]:.3f}   v13d {iou(suma_r)[k]:.3f}')


if __name__ == '__main__':
    modo = args[0] if args else 'probar'
    if modo == 'comparar': comparar(); sys.exit()
    nombre = args[1] if len(args) > 1 else 'detalle'
    print(len(stems), 'fotos · particiones (entrenamiento, validación):', [tuple(map(len, particion(f))) for f in range(5)], flush=True)
    if modo == 'probar': correr(nombre, 0, corto=True); print('PRUEBA OK')
    else:
        for f in [int(a) for a in args[2:]] or range(5): correr(nombre, f)
        comparar()
