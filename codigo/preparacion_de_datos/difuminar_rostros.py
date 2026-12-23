"""Difumina rostros en fotos antes de publicarlas (informe, paper, dataset compartido).

Detecta rostros con YuNet (OpenCV) a varias escalas (los de lejos son chicos) y aplica un desenfoque fuerte
sobre cada uno, con margen. NO cubre placas de vehículos: revisar a mano las fotos con autos o mototaxis.

Uso:  python difuminar_rostros.py <carpeta o imagen de entrada> <carpeta de salida> [umbral=0.6]
Escribe además <salida>/rostros_detectados.csv para revisar qué se tapó.
"""
import sys, csv
from pathlib import Path
import numpy as np, cv2

MODELO = Path(__file__).parent / 'modelos_aux' / 'face_detection_yunet_2023mar.onnx'

def detectar(img, umbral=0.6, lados=(640, 1280, 2048)):
    H, W = img.shape[:2]; cajas = []
    det = cv2.FaceDetectorYN.create(str(MODELO), '', (320, 320), umbral, 0.3, 5000)
    for lado in lados:
        e = min(1.0, lado / max(H, W)); im = cv2.resize(img, None, fx=e, fy=e) if e < 1 else img
        det.setInputSize((im.shape[1], im.shape[0]))
        _, caras = det.detect(im)
        if caras is None: continue
        for c in caras:
            x, y, w, h = (c[:4] / e).astype(int); cajas.append((x, y, w, h, float(c[-1])))
    # quita duplicados entre escalas
    final = []
    for b in sorted(cajas, key=lambda t: -t[4]):
        if all(iou(b, f) < 0.3 for f in final): final.append(b)
    return final

def iou(a, b):
    ax, ay, aw, ah = a[:4]; bx, by, bw, bh = b[:4]
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx)); iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    u = aw * ah + bw * bh - ix * iy
    return ix * iy / u if u else 0

def difuminar(img, cajas, margen=0.35):
    out = img.copy(); H, W = img.shape[:2]
    for x, y, w, h, _ in cajas:
        m = int(margen * max(w, h)); x0, y0 = max(0, x - m), max(0, y - m); x1, y1 = min(W, x + w + m), min(H, y + h + m)
        if x1 <= x0 or y1 <= y0: continue
        zona = out[y0:y1, x0:x1]; k = max(15, (max(x1 - x0, y1 - y0) // 2) | 1)
        borr = cv2.GaussianBlur(cv2.resize(cv2.resize(zona, (8, 8)), (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST), (k, k), 0)
        mk = np.zeros((y1 - y0, x1 - x0), np.float32); cv2.ellipse(mk, ((x1 - x0) // 2, (y1 - y0) // 2), ((x1 - x0) // 2, (y1 - y0) // 2), 0, 0, 360, 1, -1)
        mk = cv2.GaussianBlur(mk, (0, 0), max(2, (x1 - x0) / 12))[..., None]
        out[y0:y1, x0:x1] = (mk * borr + (1 - mk) * zona).astype(np.uint8)
    return out

def procesar(entrada, salida, umbral=0.6):
    entrada, salida = Path(entrada), Path(salida); salida.mkdir(parents=True, exist_ok=True)
    fotos = [entrada] if entrada.is_file() else sorted(p for p in entrada.rglob('*') if p.suffix.lower() in ('.jpg', '.jpeg', '.png'))
    filas = []
    for p in fotos:
        img = cv2.imdecode(np.fromfile(str(p), np.uint8), 1)
        if img is None: continue
        cajas = detectar(img, umbral)
        rel = p.name if entrada.is_file() else p.relative_to(entrada)
        dst = salida / rel; dst.parent.mkdir(parents=True, exist_ok=True)
        cv2.imencode(p.suffix, difuminar(img, cajas))[1].tofile(str(dst))
        filas.append({'foto': str(rel), 'rostros': len(cajas), 'cajas': ';'.join(f'{x},{y},{w},{h}' for x, y, w, h, _ in cajas)})
    with open(salida / 'rostros_detectados.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=['foto', 'rostros', 'cajas']); w.writeheader(); w.writerows(filas)
    print(f'{len(filas)} fotos · {sum(f["rostros"] for f in filas)} rostros difuminados → {salida}')
    return filas

if __name__ == '__main__':
    procesar(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.6)
