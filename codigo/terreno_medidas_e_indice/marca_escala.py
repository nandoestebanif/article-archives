"""Escala con la marca impresa (cuadro negro con dibujo interior, de los PDF de marcadores) — 16-dic.
Busca cuadriláteros negros casi cuadrados, con dibujo blanco por dentro y borde claro por fuera.
Devuelve los lados en píxeles; mm_px = LADO_MM / lado_px."""
import cv2
import numpy as np

LADO_MM = 200.0      # lado del cuadro NEGRO impreso (marca de 20 cm)


def _es_marca(g, q):
    q = q.reshape(4, 2).astype(np.float32)
    lados = [np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)]
    L = float(np.mean(lados))
    if L < 12 or max(lados) / min(lados) > 1.6: return None
    # enderezar a 70x70 (dentro) y mirar el anillo de afuera
    s = 70; m = 18
    dst = np.float32([[m, m], [m + s, m], [m + s, m + s], [m, m + s]])
    # ordenar esquinas (arriba-izq, arriba-der, abajo-der, abajo-izq)
    c = q.mean(0); ang = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]); q = q[np.argsort(ang)]
    q = np.roll(q, -int(np.argmin(q.sum(1))), axis=0)
    H = cv2.getPerspectiveTransform(q, dst)
    w = cv2.warpPerspective(g, H, (s + 2 * m, s + 2 * m), flags=cv2.INTER_LINEAR, borderValue=255)
    dentro = w[m + 4:m + s - 4, m + 4:m + s - 4]; borde = np.concatenate([w[m:m + 5, m:m + s].ravel(), w[m + s - 5:m + s, m:m + s].ravel(),
                                                                         w[m:m + s, m:m + 5].ravel(), w[m:m + s, m + s - 5:m + s].ravel()])
    afuera = np.concatenate([w[2:m - 4, :].ravel(), w[m + s + 4:-2, :].ravel(), w[:, 2:m - 4].ravel(), w[:, m + s + 4:-2].ravel()])
    neg = np.percentile(borde, 50); bla_in = np.percentile(dentro, 90); bla_out = np.percentile(afuera, 60)
    if not (bla_in - neg > 45 and bla_out - neg > 15): return None          # borde oscuro con dibujo claro dentro (afuera puede ser ladrillo)
    if np.percentile(borde, 85) > neg + 0.5 * (bla_in - neg): return None   # el marco negro es parejo (una reja o armadura no)
    frac = (dentro > (neg + bla_in) / 2).mean()
    if not 0.15 < frac < 0.75: return None                               # dibujo interior (no un cuadro liso)
    return L


def buscar(bgr):
    """Lista de lados (px) de las marcas encontradas, de mayor a menor."""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    e = 1.0
    e = 2600 / max(g.shape)          # se lleva a ~2600 px: achica las grandes y AMPLÍA las de WhatsApp (marcas de ~20 px)
    g = cv2.resize(g, None, fx=e, fy=e, interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_CUBIC)
    hall = []
    for bloque in (31, 51, 101):
        b = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, bloque, 10)
        cs, _ = cv2.findContours(b, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in cs:
            a = cv2.contourArea(c)
            if a < 144 or a > 0.05 * g.size: continue
            p = cv2.approxPolyDP(c, 0.06 * cv2.arcLength(c, True), True)
            if len(p) != 4 or not cv2.isContourConvex(p): continue
            if a / cv2.contourArea(cv2.convexHull(c)) < 0.85: continue
            L = _es_marca(g, p)
            if L and L >= 0.012 * max(g.shape): hall.append((L / e, tuple(np.round(p.reshape(4, 2).mean(0) / e).astype(int))))
    # quitar repetidas (mismo centro)
    unicas = []
    for L, c in sorted(hall, reverse=True):
        if all(np.hypot(c[0] - u[1][0], c[1] - u[1][1]) > 0.6 * u[0] for u in unicas): unicas.append((L, c))
    return unicas


def escala(bgr):
    """mm por píxel según la marca más grande (la más cercana / mejor resuelta), o None."""
    u = buscar(bgr)
    if not u: return None
    L, c = u[0]
    return dict(mm_px=LADO_MM / L, lado_px=L, centro=c, n=len(u))


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        im = cv2.imread(f); print(f.split('/')[-1].split('\\')[-1], im.shape[1], 'x', im.shape[0], [(round(L, 1), c) for L, c in buscar(im)])
