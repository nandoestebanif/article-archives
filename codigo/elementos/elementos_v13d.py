"""Modelo de elementos v13d para el servidor de la app (reemplaza al híbrido v9).

v13d = DINOv2-Base CONGELADO + cabeza pequeña, entrenado en 5 particiones sin fuga (entrenar_v13.py, 14-dic-2026).
mIoU 0.717 en las 232 fotos (fuera de partición), contención pintada 8.7 %.
Como el backbone está congelado y es el mismo en las 5 particiones, se calcula UNA vez y se aplican las 5 cabezas
(ensamble de las 5 particiones, con volteo horizontal) -> cuesta casi lo mismo que un solo modelo.
Clases: 0 fondo · 1 muro · 2 muro ligero · 3 columna · 4 banda · 5 ventana · 6 puerta (igual que grietas_por_elemento.CLASES).
"""
import json
from pathlib import Path
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F

B = Path(__file__).resolve().parent
RUTA = B / 'runs_local' / 'elementos_v13d' / 'dinov2' / 'dinov2' / 'ep40'
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
NC, LADO = 7, 1024
dev = 'cuda' if torch.cuda.is_available() else 'cpu'


def _cabeza(d):
    return nn.Sequential(nn.Conv2d(d, 256, 3, padding=1), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.Conv2d(256, NC, 1))


def cargar(folds=(0, 1, 2, 3, 4)):
    import elementos_nuevo
    if elementos_nuevo.disponible():                  # variante ganadora del 14-dic, si sus pesos están
        v = (elementos_nuevo.RUTA / 'variante.txt').read_text().strip()
        print('elementos: variante', v, flush=True)
        return elementos_nuevo.Modelo(v, folds=folds), None
    from transformers import Dinov2Model
    b = Dinov2Model.from_pretrained('facebook/dinov2-base').to(dev).eval()
    cabezas = []
    for f in folds:
        sd = torch.load(RUTA / f'fold{f}' / 'modelo.pt', map_location='cpu', weights_only=False)
        sd = sd['model'] if isinstance(sd, dict) and 'model' in sd else sd
        if not cabezas:                                   # el backbone guardado es el preentrenado congelado: se usa el del fold 0
            b.load_state_dict({k[2:]: v for k, v in sd.items() if k.startswith('b.')})
        h = _cabeza(b.config.hidden_size); h.load_state_dict({k[2:]: v for k, v in sd.items() if k.startswith('h.')})
        cabezas.append(h.to(dev).eval())
    return b, cabezas


@torch.no_grad()
def elementos(M, rgb):
    """rgb (H, W, 3) uint8 -> máscara de clases (H, W) uint8, al tamaño de la foto."""
    b, cabezas = M
    e = LADO / max(rgb.shape[:2]); im = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]; im = cv2.copyMakeBorder(im, 0, (-h) % 32, 0, (-w) % 32, cv2.BORDER_REFLECT_101)
    x = torch.from_numpy(((im.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())[None].to(dev)
    H, W = x.shape[-2:]; hh, ww = -(-H // 14) * 14, -(-W // 14) * 14
    P = 0
    if cabezas is None:                                  # modelo nuevo
        P = b.probs(x, (H, W)) + b.probs(torch.flip(x, (3,)), (H, W)).flip(3)
        seg = P[0, :, :h, :w].argmax(0).cpu().numpy().astype(np.uint8)
        return cv2.resize(seg, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
    for fl in (False, True):
        xi = F.interpolate(torch.flip(x, (3,)) if fl else x, size=(hh, ww), mode='bilinear', align_corners=False)
        with torch.autocast('cuda', enabled=dev == 'cuda'):
            t = b(pixel_values=xi).last_hidden_state[:, 1:]
        f = t.transpose(1, 2).reshape(1, -1, hh // 14, ww // 14).float()
        for c in cabezas:
            p = F.interpolate(c(f), size=(H, W), mode='bilinear', align_corners=False).softmax(1)
            P = P + (p.flip(3) if fl else p)
    seg = P[0, :, :h, :w].argmax(0).cpu().numpy().astype(np.uint8)
    return cv2.resize(seg, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)


# ---------------------------------------------------------------- vista "limpia" (bordes rectos) para mostrar y corregir
def _limpiar(seg, frac=0.002):
    """las manchas sueltas muy chicas toman la clase que las rodea"""
    out = seg.copy(); chicas = np.zeros(seg.shape, bool)
    for c in range(NC):
        n, lab, st, _ = cv2.connectedComponentsWithStats((seg == c).astype(np.uint8), 8)
        ids = [i for i in range(1, n) if st[i, 4] < frac * seg.size]
        if ids: chicas |= np.isin(lab, ids)
    if chicas.any() and (~chicas).any():
        _, lab = cv2.distanceTransformWithLabels(chicas.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        ys, xs = np.nonzero(~chicas); tabla = np.zeros(lab.max() + 1, np.uint8); tabla[lab[ys, xs]] = seg[ys, xs]
        out[chicas] = tabla[lab[chicas]]
    return out


@torch.no_grad()
def limpio(M, rgb):
    """Igual que elementos(), pero para VER: promedia tres tamaños, junta por regiones de color parecido y conserva
    las columnas y bandas del modelo (las regiones las pierden). Medido 14-dic con una partición por foto: mIoU 0,727
    contra 0,717; en celular queda igual. Sin scikit-image devuelve None (el servidor usa entonces elementos())."""
    try:
        from skimage.segmentation import felzenszwalb
    except ImportError:
        return None
    b, cabezas = M
    e = min(1.0, LADO / max(rgb.shape[:2])); base = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    H, W = base.shape[:2]; P = 0
    for lado in (768, 1024, 1536):
        k = lado / max(H, W); im = cv2.resize(rgb, (round(W * k), round(H * k)), interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]; x = torch.from_numpy(((im.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())[None].to(dev)
        hh, ww = -(-h // 14) * 14, -(-w // 14) * 14
        if cabezas is None:
            p = b.probs(x, (H, W)); P = P + p + b.probs(torch.flip(x, (3,)), (H, W)).flip(3)
            continue
        for fl in (False, True):
            xi = F.interpolate(torch.flip(x, (3,)) if fl else x, size=(hh, ww), mode='bilinear', align_corners=False)
            with torch.autocast('cuda', enabled=dev == 'cuda'):
                t = b(pixel_values=xi).last_hidden_state[:, 1:]
            f = t.transpose(1, 2).reshape(1, -1, hh // 14, ww // 14).float()
            for c in cabezas:
                p = F.interpolate(c(f), size=(H, W), mode='bilinear', align_corners=False).softmax(1)
                P = P + (p.flip(3) if fl else p)
    P = (P[0] / (3 * 2 * len(cabezas if cabezas is not None else b.cabezas))).cpu().numpy()
    fino = _limpiar(P.argmax(0).astype(np.uint8))
    lab = felzenszwalb(base, scale=120, sigma=0.8, min_size=150); n = int(lab.max()) + 1
    suma = np.stack([np.bincount(lab.ravel(), weights=P[c].ravel(), minlength=n) for c in range(NC)])
    reg = _limpiar(suma.argmax(0).astype(np.uint8)[lab])
    out = reg.copy(); finos = (fino == 3) | (fino == 4) | (reg == 3) | (reg == 4)      # columnas y bandas: las del modelo
    out[finos] = fino[finos]
    return cv2.resize(out, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
