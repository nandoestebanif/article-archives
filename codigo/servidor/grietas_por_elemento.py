"""Grietas por elemento: forma (horizontal, vertical, diagonal, escalonada, en X, arqueada, en red), elemento donde
está (muro, columna, viga/losa, ...) y largo (cm si hay ladrillo visto para la escala).

Corre en .venv_gpu desde Para_Colab:
    python grietas_por_elemento.py <carpeta de fotos> <carpeta de salida>
Usa: descarga/best.pt (grietas, DeepLabV3+ EffB3) y descarga/modelo.pt + "modelo (1).pt" (Mask2Former + DINOv2 → híbrido).
"""
import sys, json, re, random, time, csv
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F
from skimage.morphology import skeletonize
import segmentation_models_pytorch as smp

DESC = Path(__file__).resolve().parents[1] / 'descarga'
CLASES = ['fondo', 'muro', 'muro_ligero', 'columna', 'banda', 'ventana', 'puerta']
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda' if torch.cuda.is_available() else 'cpu'

# ---------------- modelos de elementos (las clases vienen del notebook Fase7, igual que en el entrenamiento)
def cargar_elementos():
    nb = json.load(open(Path(__file__).parent / 'Fase7_Elementos_Comparar_Modelos.ipynb', encoding='utf-8'))
    src = next(''.join(c['source']) for c in nb['cells'] if 'class Mask2Former' in ''.join(c['source']))
    g = {'json': json, 're': re, 'random': random, 'Counter': Counter, 'defaultdict': defaultdict, 'np': np, 'cv2': cv2,
         'torch': torch, 'nn': nn, 'F': F, 'Path': Path, 'time': time, 'smp': smp, 'CLASES': CLASES, 'NC': 7}
    exec(src, g)
    ms = []
    for arch, cls in (('modelo (1).pt', 'DinoV2'), ('modelo.pt', 'Mask2Former')):
        m = g[cls]().to(dev); m.load_state_dict(torch.load(DESC / arch, map_location=dev)['model']); m.eval(); ms.append(m)
    return ms

def _prep(im, lado):
    e = lado / max(im.shape[:2]); im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]; x = cv2.copyMakeBorder(im, 0, (-h) % 32, 0, (-w) % 32, cv2.BORDER_REFLECT_101)
    return torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))[None].to(dev), (h, w)

@torch.no_grad()
def elementos(ms, rgb):
    x, (h, w) = _prep(rgb, 1024); P = []
    for m in ms:
        with torch.autocast('cuda', enabled=dev == 'cuda'):
            p = m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
        P.append((p / 2)[0, :, :h, :w].cpu())
    pe = 0.5 * P[0] + 0.5 * P[1]; seg, ens = P[1].argmax(0).numpy().astype(np.uint8), pe.argmax(0).numpy()
    out = np.zeros_like(seg)                       # híbrido: regiones de Mask2Former, clase del ensamble
    for c in range(7):
        n, cc = cv2.connectedComponents((seg == c).astype(np.uint8))
        for k in range(1, n): r = cc == k; out[r] = np.bincount(ens[r], minlength=7).argmax()
    return cv2.resize(out, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)

# ---------------- modelo de grietas (mosaicos a resolución completa)
def cargar_grietas():
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
    m.load_state_dict(torch.load(DESC / 'best.pt', map_location=dev)['model']); return m.to(dev).eval()

@torch.no_grad()
def grietas(m, rgb, T=512, S=384, umbral=0.7):
    H, W = rgb.shape[:2]; x = ((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)
    acc = np.zeros((H, W), np.float32); n = np.zeros((H, W), np.float32)
    ys = list(range(0, max(H - T, 0) + 1, S)) + ([H - T] if H > T and (H - T) % S else [])
    xs = list(range(0, max(W - T, 0) + 1, S)) + ([W - T] if W > T and (W - T) % S else [])
    for y in ys:
        for x0 in xs:
            t = torch.from_numpy(x[:, y:y + T, x0:x0 + T])[None].to(dev); p = 0
            for fl in ((), (3,), (2,), (2, 3)):
                tt = torch.flip(t, fl) if fl else t
                o = torch.sigmoid(m(tt)); p = p + (torch.flip(o, fl) if fl else o)
            acc[y:y + T, x0:x0 + T] += (p / 4)[0, 0].cpu().numpy(); n[y:y + T, x0:x0 + T] += 1
    mk = (acc / np.maximum(n, 1) > umbral).astype(np.uint8)
    k, cc, st, _ = cv2.connectedComponentsWithStats(mk)
    for i in range(1, k):
        if st[i, 4] < 25 * (max(H, W) / 768) ** 2: mk[cc == i] = 0
    return mk

# ---------------- forma de cada grieta
def _angulo(pts):
    c = pts - pts.mean(0); w, v = np.linalg.eigh(np.cov(c.T)); d = v[:, -1]
    ang = np.degrees(np.arctan2(-d[1], d[0]))                # y hacia arriba
    ang = (ang + 90) % 180 - 90                              # (-90, 90]
    lin = w[-1] / max(w.sum(), 1e-9)
    return ang, lin

def forma(esq):
    """esq: esqueleto binario de UNA grieta → (clase, detalles)"""
    ys, xs = np.nonzero(esq); pts = np.c_[xs, ys].astype(float)
    L = len(pts)
    if L < 10: return 'corta', {}
    ang, lin = _angulo(pts)
    # orientaciones locales (vecindario de ~8 px)
    from scipy.spatial import cKDTree
    tr = cKDTree(pts); loc = []
    for i in range(0, L, max(1, L // 400)):
        idx = tr.query_ball_point(pts[i], 8)
        if len(idx) >= 5: loc.append(_angulo(pts[idx])[0])
    loc = np.array(loc) if loc else np.array([ang])
    f_h = np.mean(np.abs(loc) < 20); f_v = np.mean(np.abs(loc) > 70)
    f_dp = np.mean((loc >= 20) & (loc <= 70)); f_dn = np.mean((loc <= -20) & (loc >= -70))
    # topología: extremos y cruces
    nb = cv2.filter2D(esq.astype(np.uint8), -1, np.ones((3, 3), np.float32)) * esq
    extremos = int((nb == 2).sum()); cruces = int((nb >= 4).sum())
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max(); cuerda = np.hypot(x1 - x0, y1 - y0)
    d = dict(angulo=round(float(ang), 1), linealidad=round(float(lin), 2), largo_px=int(L), f_horiz=round(f_h, 2), f_vert=round(f_v, 2),
             f_diag_pos=round(f_dp, 2), f_diag_neg=round(f_dn, 2), extremos=extremos, cruces=cruces, largo_sobre_cuerda=round(L / max(cuerda, 1), 2))
    if cruces > max(6, L / 60) and lin < 0.75: return 'en red', d
    if f_dp > 0.25 and f_dn > 0.25 and lin < 0.8: return 'en X', d
    if 20 <= abs(ang) <= 70 and f_h + f_v > 0.55: return 'escalonada', d
    if L / max(cuerda, 1) > 1.35 and lin < 0.85: return 'arqueada', d
    if abs(ang) < 20: return 'horizontal', d
    if abs(ang) > 70: return 'vertical', d
    return 'diagonal', d

def analizar(mk, el, mm_px=None, unir=None):
    """agrupa trozos cercanos (una grieta partida cuenta una vez) y describe cada grieta"""
    unir = unir or max(9, max(mk.shape) // 80)            # ~25 px a 2048: une trozos de la misma grieta
    grupos = cv2.dilate(mk, np.ones((unir, unir), np.uint8))
    n, cc = cv2.connectedComponents(grupos)
    esq_total = skeletonize(mk > 0)
    out = []
    for k in range(1, n):
        esq = esq_total & (cc == k)
        if esq.sum() < 15: continue
        clase, d = forma(esq)
        cls = el[esq]; cls = cls[cls > 0]
        cuenta = Counter(CLASES[c] for c in cls)
        elem = cuenta.most_common(1)[0][0] if cuenta else 'fuera de muro/columna (base, suelo u otro)'
        # ¿junto al borde columna–muro? (vertical y con columna a menos de unos px)
        col = cv2.dilate((el == 3).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
        if clase == 'vertical' and elem in ('muro', 'columna') and col[esq].mean() > 0.6 and (el == 1)[cv2.dilate(esq.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0].any():
            elem = 'encuentro columna–muro'
        ys, xs = np.nonzero(esq)
        g = dict(n=len(out) + 1, forma=clase, elemento=elem, x=int(xs.mean()), y=int(ys.mean()), **d)
        if mm_px: g['largo_cm'] = round(d['largo_px'] * mm_px / 10, 1)
        out.append(g)
    return out

COL_EL = {1: (80, 40, 230), 2: (0, 215, 255), 3: (230, 60, 150), 4: (0, 140, 255), 5: (60, 200, 30), 6: (230, 60, 30)}
def dibujar(bgr, el, mk, gs):
    o = bgr.copy()
    for k, c in COL_EL.items(): o[el == k] = (0.65 * o[el == k] + 0.35 * np.array(c)).astype(np.uint8)
    o[cv2.dilate(mk, np.ones((3, 3), np.uint8)) > 0] = (0, 0, 255)
    e = max(bgr.shape[:2]) / 1500
    for g in gs:
        t = f"#{g['n']} {g['forma']} · {g['elemento']}" + (f" · {g['largo_cm']:.0f} cm" if 'largo_cm' in g else '')
        for col, gr in (((0, 0, 0), int(7 * e)), ((255, 255, 255), max(1, int(2 * e)))):
            cv2.putText(o, t, (max(5, g['x'] - int(150 * e)), max(30, g['y'] - int(20 * e))), 0, 0.9 * e, col, gr, cv2.LINE_AA)
    return o

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).parent)); import medidas_elementos as me
    ent, sal = Path(sys.argv[1]), Path(sys.argv[2]); sal.mkdir(parents=True, exist_ok=True)
    lado = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
    ms = cargar_elementos(); mg = cargar_grietas(); filas = []
    for p in sorted(q for q in ent.rglob('*') if q.suffix.lower() in ('.jpg', '.jpeg', '.png')):
        bgr = cv2.imdecode(np.fromfile(str(p), np.uint8), 1)
        e = lado / max(bgr.shape[:2]); bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else bgr
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        el = elementos(ms, rgb); mk = grietas(mg, rgb)
        # escala solo si hay LADRILLO VISTO de verdad (color de ladrillo + muchas ventanas con hiladas); si no, sin cm
        from copypaste_elementos import es_ladrillo
        lad = me.ladrillo_color(bgr, el == 1) if es_ladrillo(bgr, el, 0.35) else None
        mm_px = me.HILADA_MM / lad['hilada_px'] if lad else None
        gs = analizar(mk, el, mm_px)
        rel = p.relative_to(ent); nombre = '__'.join(rel.with_suffix('').parts)
        cv2.imencode('.jpg', dibujar(bgr, el, mk, gs), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(str(sal / f'{nombre}.jpg'))
        for g in gs: filas.append(dict(foto=nombre, mm_px=round(mm_px, 2) if mm_px else '', **g))
        print(nombre, len(gs), 'grietas', Counter(g['forma'] for g in gs).most_common(), flush=True)
    if filas:
        campos = list(dict.fromkeys(k for f in filas for k in f))
        with open(sal / 'grietas_por_elemento.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=campos); w.writeheader(); w.writerows(filas)
    print('listo', len(filas), 'grietas')
