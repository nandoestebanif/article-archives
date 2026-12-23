"""Mide columnas y largo de muro en MÓDULOS DE LADRILLO, sin intervención manual.

1. Elementos con el híbrido v9 (Mask2Former + DINOv2, partición 0).
2. Regla: juntas verticales reales dentro del muro (ladrillo visto) → módulo = ladrillo + junta, en px.
3. Columnas: ancho por fila en la franja central de cada columna; muro: distancia entre caras de columnas vecinas.
4. cm = módulos × tamaño del módulo (King Kong 23–24 cm + junta 1–1,5 cm → 24,5–25,5 cm; o el que mida el inspector).

Uso: python medir_por_ladrillo.py "carpeta/*.jpg" carpeta_salida [modulo_cm]
"""
import sys, glob, json
from pathlib import Path
import numpy as np, cv2, torch
from PIL import Image, ImageOps
from scipy.signal import find_peaks

sys.path.insert(0, str(Path(__file__).parent))
import grietas_por_elemento as ge
from medidas_elementos import _periodo

RUNS = Path(__file__).parent / 'runs_local' / 'elementos_modelos_v9'
MURO, COLUMNA = 1, 3

def cargar_hibrido(fold=0):
    import json as _j, re, random, time
    from collections import Counter, defaultdict
    import torch.nn as nn, torch.nn.functional as F, segmentation_models_pytorch as smp
    nb = _j.load(open(Path(__file__).parent / 'Fase7_Elementos_Comparar_Modelos.ipynb', encoding='utf-8'))
    src = next(''.join(c['source']) for c in nb['cells'] if 'class Mask2Former' in ''.join(c['source']))
    g = {'json': _j, 're': re, 'random': random, 'Counter': Counter, 'defaultdict': defaultdict, 'np': np, 'cv2': cv2,
         'torch': torch, 'nn': nn, 'F': F, 'Path': Path, 'time': time, 'smp': smp, 'CLASES': ge.CLASES, 'NC': 7}
    exec(src, g)
    ms = []
    for nombre, cls in (('dinov2', 'DinoV2'), ('mask2former', 'Mask2Former')):
        m = g[cls]().to(ge.dev); m.load_state_dict(torch.load(RUNS / nombre / 'ep20' / f'fold{fold}' / 'modelo.pt', map_location=ge.dev)['model'])
        m.eval(); ms.append(m)
    return ms

def rojo(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return (((hsv[..., 0] < 18) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 50) & (hsv[..., 2] > 50)).astype(np.float32)

def modulo(bgr, seg):
    """módulo horizontal (ladrillo + junta) en px a partir de las juntas verticales reales dentro del muro"""
    r = rojo(bgr); muro = seg == MURO
    cols = np.nonzero(muro.mean(0) > 0.5)[0]
    if len(cols) < 200: return None
    x0, x1 = cols[0], cols[-1]
    pv = np.convolve((r * muro)[:, x0:x1].mean(1), np.ones(15) / 15, 'same')
    hil, _ = _periodo(pv, 40, 400)
    if not hil: return None
    pk, _ = find_peaks(pv, distance=int(0.7 * hil), height=0.3)
    seps, xs = [], []
    for yc in pk:
        # cada paño de muro de la fila por separado (entre columnas o casas vecinas)
        fila = np.r_[0, muro[yc].astype(int), 0]; tramos = np.nonzero(np.diff(fila))[0].reshape(-1, 2)
        for a, b in tramos:
            if b - a < 4 * hil: continue
            p = np.convolve(r[max(0, yc - int(hil / 5)):yc + int(hil / 5), a:b].mean(0), np.ones(7) / 7, 'same')
            j, _ = find_peaks(-p, distance=int(1.4 * hil), prominence=0.25)
            d = np.diff(j); ok = (d > 1.6 * hil) & (d < 3.2 * hil)
            seps += list(d[ok]); xs += list(a + (j[:-1][ok] + j[1:][ok]) / 2)
    if len(seps) < 8: return None
    seps, xs = np.array(seps, float), np.array(xs, float)
    # escala LOCAL: si la foto no está paralela al muro, el ladrillo se ve más grande del lado más cercano.
    # Ajuste lineal sobre medianas por tramo de 300 px (robusto a juntas mal detectadas).
    tramos = [(x0 + 150, np.median(seps[(xs >= x0) & (xs < x0 + 300)])) for x0 in range(int(xs.min()), int(xs.max()), 300)
              if ((xs >= x0) & (xs < x0 + 300)).sum() >= 6]
    pend, base = (np.polyfit(*np.array(tramos).T, 1) if len(tramos) >= 3 else (0.0, float(np.median(seps))))
    return dict(modulo_px=float(np.median(seps)), p25=float(np.percentile(seps, 25)), p75=float(np.percentile(seps, 75)),
                n_juntas=len(seps), hilada_px=float(hil), pendiente=float(pend), base=float(base),
                x_min=float(xs.min()), x_max=float(xs.max()))

def modulo_en(m, x):
    """px por módulo en la columna x de la foto (fuera del rango medido se usa el borde del ajuste, sin extrapolar)"""
    x = np.clip(x, m['x_min'], m['x_max']); return m['base'] + m['pendiente'] * x

def largo_modulos(m, x0, x1):
    """largo de x0 a x1 en módulos de ladrillo, integrando la escala local"""
    xs = np.linspace(x0, x1, 100); return float(np.trapezoid(1.0 / modulo_en(m, xs), xs))

def cara_lisa(g, x, y, lado, M, alto=300):
    """Si junto al ladrillo hay una franja de mortero, la columna empieza en la cara LISA del encofrado.
    Perfil de 'borde recto' (|d/dx| promediado en bloques de 60 filas y mediana entre bloques): el borde externo de la
    franja es muy fuerte; la cara lisa es un 2º borde recto, más débil, ~3–6 cm hacia adentro. Sin ese patrón
    (p. ej. columna con dentado) se deja el borde tal cual. lado = +1 si la columna queda a la derecha de x."""
    H, W = g.shape; a = int(x - lado * 0.08 * M); b = int(x + lado * 0.45 * M); lo, hi = sorted((a, b))
    lo, hi = max(1, lo), min(W - 1, hi)
    if hi - lo < 20: return x
    sx = cv2.Sobel(g[max(0, y - alto):min(H, y + alto), lo:hi], cv2.CV_32F, 1, 0, ksize=3)
    blo = [np.abs(sx[k:k + 60].mean(0)) for k in range(0, sx.shape[0] - 59, 60)]   # promedio CON signo: la textura se anula, el borde recto no
    if len(blo) < 3: return x
    f = np.median(np.array(blo), axis=0)
    if lado < 0: f = f[::-1]                                # f[0] = lado del ladrillo, avanzando hacia la columna
    base = np.median(f); n1 = int(0.18 * M)
    k1 = int(np.argmax(f[:n1]))
    if f[k1] < 3 * base: return x                           # no hay franja recta: dentado o borde limpio
    zona = f[k1 + int(0.07 * M):k1 + int(0.30 * M)]
    if not len(zona): return x
    k2 = k1 + int(0.07 * M) + int(np.argmax(zona))
    borde = lambda k: float(lo + k if lado > 0 else hi - k)
    if f[k2] < 2 * base: return borde(k1)                   # solo el borde de la franja
    # la franja de mortero es MÁS CLARA que el concreto; una línea de tabla del encofrado no cambia el brillo
    filas = slice(max(0, y - alto), min(H, y + alto))
    tira = lambda k0, k1_: g[filas, int(min(borde(k0), borde(k1_))):int(max(borde(k0), borde(k1_))) + 1].mean()
    franja, cuerpo = tira(k1 + 3, k2 - 3), tira(k2 + 3, k2 + int(0.25 * M))
    return borde(k2) if franja > cuerpo + 1 else borde(k1)        # medido: franja +2 a +18; tabla de encofrado −8

def columnas(seg, min_alto=0.25):
    """columnas verticales: para cada una, borde izq/der por fila en su tercio central"""
    H, W = seg.shape
    n, cc, st, _ = cv2.connectedComponentsWithStats((seg == COLUMNA).astype(np.uint8))
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if h < min_alto * H or h < 1.5 * w: continue
        izq, der = [], []
        for yy in range(y + h // 3, y + 2 * h // 3, 4):
            xs = np.nonzero(cc[yy] == k)[0]
            if len(xs): izq.append(xs[0]); der.append(xs[-1] + 1)
        if len(izq) < 5: continue
        out.append(dict(izq=float(np.median(izq)), der=float(np.median(der)), y0=int(y), y1=int(y + h),
                        ancho=float(np.median(np.array(der) - np.array(izq)))))
    return sorted(out, key=lambda c: c['izq'])

def partir_juntas(bgr, cs, M):
    """columna más ancha que ~2,2 módulos: busca una junta vertical clara (dos columnas vaciadas por separado) y la parte"""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    out = []
    for c in cs:
        a, b = int(c['izq']), int(c['der'])
        if b - a < 2.2 * M: out.append(c); continue      # una columna de confinamiento rara vez pasa de ~55 cm
        y0, y1 = c['y0'] + (c['y1'] - c['y0']) // 3, c['y0'] + 2 * (c['y1'] - c['y0']) // 3
        p = g[y0:y1, a:b].mean(0); hp = p - np.convolve(p, np.ones(61) / 61, 'same')
        m0 = int(0.25 * M)
        pk, pr = find_peaks(hp[m0:len(hp) - m0], prominence=8, width=(3, 60))
        if not len(pk): out.append(c); continue
        k = int(np.argmax(pr['prominences']))
        # la junta no es solo la línea blanca: a cada lado hay una franja rugosa -> ancho casi en la base del pico
        from scipy.signal import peak_widths
        _, _, li, ri = peak_widths(hp[m0:len(hp) - m0], [pk[k]], rel_height=0.95)
        iz, de = a + m0 + int(li[0]), a + m0 + int(ri[0])
        out += [dict(c, der=float(iz), ancho=float(iz - a), junta_der=True), dict(c, izq=float(de), ancho=float(b - de), junta_izq=True)]
    return out

def nucleo(bgr, cs, M):
    """ancho de ladrillo a ladrillo por fila (el dentado hace que cambie mucho); núcleo = fila más angosta (p5).
    Si a un lado no hay ladrillo (junta con otra columna, borde de la foto) se usa el borde de la segmentación."""
    r = cv2.blur(rojo(bgr), (1, 9)) > 0.5
    W = bgr.shape[1]; out = []
    for c in cs:
        a, b = int(c['izq']), int(c['der']); h = c['y1'] - c['y0']; ws = []
        for yy in range(c['y0'] + h // 10, c['y1'] - h // 10, 5):
            iz = np.nonzero(r[yy, max(0, a - int(0.6 * M)):a + int(0.3 * M)])[0]
            de = np.nonzero(r[yy, b - int(0.3 * M):min(W, b + int(0.6 * M))])[0]
            x0 = max(0, a - int(0.6 * M)) + iz.max() + 1 if len(iz) and not c.get('junta_izq') else a
            x1 = b - int(0.3 * M) + de.min() if len(de) and not c.get('junta_der') else b
            if x1 > x0: ws.append(x1 - x0)
        out.append(dict(c, ancho=float(np.percentile(ws, 5)) if len(ws) > 10 else c['ancho'], ancho_mediana=float(np.median(ws)) if ws else None))
    return out

ALTURA_MM = 1300    # protocolo: se mide a 1,3 m del piso (barrido 0,9–1,7 m: mejor muro y menos dentado)

def bordes_en_fila(bgr, seg, cs, M, y, banda):
    """bordes de cada columna en la fila y (mediana de la banda y±banda):
    cara de concreto = el más interior entre el borde del modelo y el ladrillo más próximo (sin la franja de mortero);
    al lado de una junta entre columnas se usa la junta."""
    r = cv2.blur(rojo(bgr), (1, 9)) > 0.5; W = bgr.shape[1]; out = []
    for c in cs:
        I, D = [], []
        for yy in range(max(0, y - banda), min(seg.shape[0], y + banda + 1), 3):
            xs = np.nonzero(seg[yy, int(c['izq']) - int(0.3 * M):int(c['der']) + int(0.3 * M)] == COLUMNA)[0]
            a = int(c['izq']) if c.get('junta_izq') or not len(xs) else int(c['izq']) - int(0.3 * M) + xs[0]
            b = int(c['der']) if c.get('junta_der') or not len(xs) else int(c['izq']) - int(0.3 * M) + xs[-1] + 1
            if not c.get('junta_izq'):
                iz = np.nonzero(r[yy, max(0, a - int(0.6 * M)):a + int(0.3 * M)])[0]
                if len(iz): a = max(a, max(0, a - int(0.6 * M)) + iz.max() + 1)
            if not c.get('junta_der'):
                de = np.nonzero(r[yy, b - int(0.3 * M):min(W, b + int(0.6 * M))])[0]
                if len(de): b = min(b, b - int(0.3 * M) + de.min())
            if b > a: I.append(a); D.append(b)
        if I: out.append(dict(c, x0=float(np.median(I)), x1=float(np.median(D))))
    return out

def medir(bgr, seg, mod_cm=(24.5, 25.5), y=None):
    """y = fila donde medir (p. ej. la que marca el inspector); por defecto, ALTURA_MM sobre el pie de las columnas"""
    m = modulo(bgr, seg); cs = columnas(seg)
    res = dict(modulo=m, columnas=[], muros=[])
    if not m or not cs: return res
    M = m['modulo_px']; mm_px = 10 * np.mean(mod_cm) / M
    cs = partir_juntas(bgr, cs, M)
    piso = max(c['y1'] for c in cs)                      # pie de las columnas (si llega al borde de la foto, el piso puede estar más abajo)
    y = int(piso - ALTURA_MM / mm_px) if y is None else int(y); banda = int(0.25 * m['hilada_px'])
    res.update(fila=y, altura_mm=ALTURA_MM, piso_en_borde=bool(piso >= seg.shape[0] - 5))
    cs = bordes_en_fila(bgr, seg, cs, M, y, banda)
    g = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)
    for c in cs:   # columna: desde la cara lisa (sin la franja de mortero); el muro sigue midiéndose hasta el ladrillo
        c['c0'] = c['x0'] if c.get('junta_izq') else cara_lisa(g, c['x0'], y, +1, M)
        c['c1'] = c['x1'] if c.get('junta_der') else cara_lisa(g, c['x1'], y, -1, M)
    cm = lambda n: [round(n * mod_cm[0], 1), round(n * mod_cm[1], 1)]
    for c in cs:
        n = largo_modulos(m, c['c0'], c['c1'])
        res['columnas'].append(dict(x0=round(c['c0']), x1=round(c['c1']), ancho_px=round(c['c1'] - c['c0']), modulos=round(n, 2), cm=cm(n),
                                    franja_mortero_px=[round(c['c0'] - c['x0']), round(c['x1'] - c['c1'])]))
    for a, b in zip(cs, cs[1:]):
        L = b['x0'] - a['x1']
        if L > 0.5 * M:
            n = largo_modulos(m, a['x1'], b['x0'])
            res['muros'].append(dict(x0=round(a['x1']), x1=round(b['x0']), px=round(L), modulos=round(n, 2), cm=cm(n)))
    return res

def dibujar(bgr, seg, res, ruta):
    im = bgr.copy(); H, W = seg.shape; R = (0, 0, 230)
    col = (seg == COLUMNA).astype(np.uint8)
    cs, _ = cv2.findContours(col, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(im, cs, -1, (230, 60, 150), 6)
    fs = W / 2000
    def flecha(y, x0, x1, txt, abajo=False):
        cv2.arrowedLine(im, (x0, y), (x1, y), R, max(3, int(4 * fs)), tipLength=min(0.1, 40 / max(1, x1 - x0)))
        cv2.arrowedLine(im, (x1, y), (x0, y), R, max(3, int(4 * fs)), tipLength=min(0.1, 40 / max(1, x1 - x0)))
        (w, h), _ = cv2.getTextSize(txt, 0, 0.9 * fs, int(3 * fs)); xm = int(min(max(10, (x0 + x1) / 2 - w / 2), W - w - 10))
        yt = y + h + int(40 * fs) if abajo else y - 22               # etiquetas alternadas para que no se pisen
        cv2.rectangle(im, (xm - 6, yt - h - 8), (xm + w + 6, yt + 8), (255, 255, 255), -1)
        cv2.putText(im, txt, (xm, yt), 0, 0.9 * fs, R, int(3 * fs))
    if 'fila' not in res: cv2.imwrite(str(ruta), cv2.resize(im, None, fx=0.5, fy=0.5)); return
    y = res['fila']                                     # todas las flechas en la fila donde se midió
    cv2.line(im, (0, y), (W, y), (0, 200, 255), max(2, int(2 * fs)))
    cv2.putText(im, f"fila de medicion: {res['altura_mm']/1000:.1f} m sobre el pie de la columna", (int(600 * fs), y + int(45 * fs)), 0, 0.8 * fs, (0, 200, 255), int(3 * fs))
    for i, c in enumerate(res['columnas']):
        flecha(y, c['x0'], c['x1'], f"{c['modulos']} mod = {c['cm'][0]:.0f}-{c['cm'][1]:.0f} cm", abajo=i % 2 == 1)
    for mu in res['muros']:
        flecha(y - int(160 * fs), mu['x0'], mu['x1'], f"{mu['modulos']} mod = {mu['cm'][0]:.0f}-{mu['cm'][1]:.0f} cm")
    m = res['modulo']
    if m:
        cv2.rectangle(im, (10, H - int(70 * fs)), (int(1500 * fs), H - 8), (255, 255, 255), -1)
        cv2.putText(im, f"modulo ladrillo+junta = {m['modulo_px']:.0f} px ({m['n_juntas']} juntas)  |  automatico: hibrido v9 + juntas reales",
                    (20, H - int(28 * fs)), 0, 0.75 * fs, (40, 40, 40), int(2 * fs))
    cv2.imwrite(str(ruta), cv2.resize(im, None, fx=0.5, fy=0.5), [cv2.IMWRITE_JPEG_QUALITY, 85])

if __name__ == '__main__':
    patron, salida = sys.argv[1], Path(sys.argv[2]); salida.mkdir(parents=True, exist_ok=True)
    mod_cm = (float(sys.argv[3]),) * 2 if len(sys.argv) > 3 else (24.5, 25.5)
    ms = cargar_hibrido(); todo = {}
    for f in sorted(glob.glob(patron)):
        bgr = np.array(ImageOps.exif_transpose(Image.open(f)).convert('RGB'))[:, :, ::-1].copy()
        seg = ge.elementos(ms, bgr[:, :, ::-1].copy())
        res = medir(bgr, seg, mod_cm); todo[Path(f).name] = res
        dibujar(bgr, seg, res, salida / (Path(f).stem + '_auto.jpg'))
        print(Path(f).name, json.dumps({k: v for k, v in res.items()}, ensure_ascii=False))
    json.dump(todo, open(salida / 'medidas_auto.json', 'w'), indent=1, ensure_ascii=False)
