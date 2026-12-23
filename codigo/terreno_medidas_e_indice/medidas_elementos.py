"""Medidas en cm de columnas, vigas/losas, pisos y paños, y tipo de aparejo del ladrillo, desde una foto de fachada.

Escala (mm por píxel), dos fuentes independientes:
- LÁSER (solo dron DJI): distancia del telémetro (LRFTargetDistance) + focal equivalente a 35 mm.
  mm/px = distancia_mm * 43.27 / (f35 * diagonal_px)   (43.27 mm = diagonal del formato de 35 mm)
- LADRILLO: periodo de las hiladas en el muro de ladrillo visto. En teoría una hilada de King Kong mide ~10.25 cm
  (9 cm + 1.25 cm de junta), pero medida con el láser en el AA.HH. Víctor Castillo da 12.6 cm (juntas gruesas de
  autoconstrucción): se usa ese valor calibrado. El periodo horizontal (juntas verticales, aparejo trabado) es medio
  ladrillo: ~12.5 cm si está de soga (muro de 13 cm) y ~6.5 cm si está de cabeza (muro de 24 cm).

Máscara: 0 fondo, 1 muro, 2 muro_ligero, 3 columna, 4 banda (viga o losa), 5 ventana, 6 puerta, 255 no cuenta.
"""
import numpy as np, cv2

HILADA_MM = 126.0   # calibrado con el láser del dron en el AA.HH. (53 fotos): hilada 12.6 cm (p10-p90 11.8-13.3)
COLUMNA, BANDA, MURO = 3, 4, 1

def escala_laser(dist_m, f35, ancho_px, alto_px, ancho_usado, zoom_digital=1.0):
    """mm por píxel en la imagen usada (puede estar reducida respecto al original).
    OJO: la cámara tele del M4E guarda el zoom digital aparte (EXIF DigitalZoomRatio); la focal efectiva es f35 * zoom."""
    mm_px_orig = dist_m * 1000 * 43.27 / (f35 * zoom_digital * np.hypot(ancho_px, alto_px))
    return mm_px_orig * ancho_px / ancho_usado

def _periodo(perfil, lo, hi):
    p = perfil - perfil.mean()
    if p.std() < 1e-6: return None, 0
    ac = np.correlate(p, p, 'full')[len(p) - 1:]; ac = ac / ac[0]
    hi = min(hi, len(ac) - 2)
    if hi <= lo: return None, 0
    picos = [k for k in range(max(lo, 1), hi) if ac[k] > ac[k - 1] and ac[k] >= ac[k + 1] and ac[k] > 0]
    if not picos: return None, 0
    mejor = max(ac[k] for k in picos)
    k = next(k for k in picos if ac[k] >= 0.7 * mejor)          # el primer pico fuerte = periodo fundamental
    # refinamiento parabólico
    a, b, c = ac[k - 1], ac[k], ac[k + 1]; d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0
    return k + d, float(ac[k])

def ladrillo(gris, muro, win=96, min_fuerza=0.35):
    """periodo vertical (hilada) y horizontal (medio ladrillo) en px, a partir de ventanas dentro del muro"""
    hp = gris.astype(np.float32) - cv2.GaussianBlur(gris.astype(np.float32), (0, 0), 6)
    gy = np.abs(cv2.Sobel(hp, cv2.CV_32F, 0, 1, ksize=3)); gx = np.abs(cv2.Sobel(hp, cv2.CV_32F, 1, 0, ksize=3))
    m = cv2.erode(muro.astype(np.uint8), np.ones((9, 9), np.uint8))
    H, W = gris.shape; vs, hs = [], []
    for y in range(0, H - win, win // 2):
        for x in range(0, W - win, win // 2):
            if m[y:y + win, x:x + win].mean() < 0.98: continue
            pv, fv = _periodo(gy[y:y + win, x:x + win].mean(1), 4, win // 2)
            if pv is None or fv < min_fuerza: continue
            ph, fh = _periodo(gx[y:y + win, x:x + win].mean(0), 3, win // 2)
            vs.append(pv)
            if ph is not None and fh > 0.2: hs.append(ph)
    if len(vs) < 3: return None
    return dict(hilada_px=float(np.median(vs)), medio_px=float(np.median(hs)) if len(hs) >= 3 else None, ventanas=len(vs))

def aparejo(info, mm_px):
    """soga o cabeza según el largo de medio ladrillo en mm (necesita una escala)"""
    if not info or info['medio_px'] is None: return None, None
    medio = info['medio_px'] * mm_px
    return ('soga (muro ~13 cm)' if medio > 95 else 'cabeza (muro ~24 cm)'), round(2 * medio / 10, 1)

def columnas(m, min_alto_frac=0.04):
    """ancho (px) de cada trozo de columna claramente vertical: mediana del ancho por fila"""
    H = m.shape[0]
    n, cc, st, _ = cv2.connectedComponentsWithStats((m == COLUMNA).astype(np.uint8))
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if h < min_alto_frac * H or h < 1.5 * w: continue
        filas = (cc[y:y + h, x:x + w] == k).sum(1); filas = filas[filas > 0]
        out.append(dict(x=x + w / 2, y0=y, y1=y + h, ancho=float(np.median(filas))))
    return out

def bandas(m, min_largo_frac=0.05):
    """espesor (px) de cada banda horizontal y su altura (centro) en la imagen"""
    W = m.shape[1]
    n, cc, st, cen = cv2.connectedComponentsWithStats((m == BANDA).astype(np.uint8))
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if w < min_largo_frac * W or w < 2 * h: continue
        cols = (cc[y:y + h, x:x + w] == k).sum(0); cols = cols[cols > 0]
        out.append(dict(yc=float(cen[k][1]), x0=x, x1=x + w, espesor=float(np.median(cols))))
    return sorted(out, key=lambda b: b['yc'])

def altura_pisos(bs):
    """distancia entre centros de bandas superpuestas en x (px)"""
    d = []
    for i in range(len(bs) - 1):
        a, b = bs[i], bs[i + 1]
        if min(a['x1'], b['x1']) - max(a['x0'], b['x0']) > 0: d.append(b['yc'] - a['yc'])
    return d

def medir(m, mm_px, cos_pitch=1.0):
    """medidas en cm; las verticales se corrigen por la inclinación de la cámara"""
    cs, bs = columnas(m), bandas(m)
    cm_h, cm_v = mm_px / 10, mm_px / 10 / cos_pitch
    xs = sorted(c['x'] for c in cs)
    ejes = []
    for x in xs:
        if not ejes or x - ejes[-1] > 0.03 * m.shape[1]: ejes.append(x)
    return dict(
        col_ancho_cm=[round(c['ancho'] * cm_h, 1) for c in cs],
        banda_espesor_cm=[round(b['espesor'] * cm_v, 1) for b in bs],
        piso_alto_cm=[round(d * cm_v) for d in altura_pisos(bs) if d * cm_v >= 150],   # <1.5 m = dos trozos de la misma viga
        entre_ejes_cm=[round((b - a) * cm_h) for a, b in zip(ejes, ejes[1:])])

def ladrillo_multiescala(gris, muro, escalas=(1.0, 0.5, 0.25, 0.125)):
    """como ladrillo(), pero prueba varias reducciones: en primeros planos la hilada mide >100 px y no cabe en la
    ventana de 96 px. Elige la escala con más ventanas con hiladas y devuelve los periodos en px de la imagen ORIGINAL."""
    mejor = None
    for e in escalas:
        g = cv2.resize(gris, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else gris
        m = cv2.resize(muro.astype(np.uint8), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        r = ladrillo(g, m)
        if r and 6 <= r['hilada_px'] <= 40 and (mejor is None or r['ventanas'] > mejor[1]['ventanas']):
            mejor = (e, r)
    if mejor is None: return None
    e, r = mejor
    return dict(hilada_px=r['hilada_px'] / e, medio_px=r['medio_px'] / e if r['medio_px'] else None, ventanas=r['ventanas'], escala=e)

def ladrillo_color(bgr, muro, franja=None):
    """hilada por COLOR (ladrillo rojo / junta gris): periodo del perfil vertical de 'fracción roja' por fila, en franjas
    verticales del muro. Funciona a cualquier zoom (no depende de una ventana fija). Solo para ladrillo visto."""
    H, W = muro.shape; franja = franja or max(48, W // 12)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    rojo = (((hsv[..., 0] < 18) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 55) & (hsv[..., 2] > 50)).astype(np.float32)
    per = []
    for x in range(0, W - franja + 1, franja // 2):
        m = muro[:, x:x + franja].mean(1) > 0.8
        filas = np.where(m)[0]
        if len(filas) < 60: continue
        # tramo continuo más largo de filas de muro
        cortes = np.split(filas, np.where(np.diff(filas) > 1)[0] + 1); t = max(cortes, key=len)
        if len(t) < 60: continue
        perfil = rojo[t[0]:t[-1] + 1, x:x + franja].mean(1)
        p, fuerza = _periodo(perfil, 6, len(perfil) // 3)
        if p is not None and fuerza > 0.3: per.append(p)
    if len(per) < 3: return None
    per = np.array(per); med = np.median(per)
    ok = np.abs(per - med) < 0.2 * med                         # franjas que coinciden entre sí
    if ok.mean() < 0.5: return None
    return dict(hilada_px=float(np.median(per[ok])), ventanas=int(ok.sum()), metodo='color')
