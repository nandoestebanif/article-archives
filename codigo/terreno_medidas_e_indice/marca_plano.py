"""Medir en cm con la marca impresa usando la PERSPECTIVA de la pared (homografía), no una escala única — 16-dic.

Por qué: marca_escala.escala() da UN mm/px (el de la marca más grande) y el servidor lo aplica a toda la foto.
Si la pared se ve en ángulo, la escala cambia a lo largo de la pared (en frente_marca.jpg, más del doble de un
extremo al otro), así que una sola escala sobreestima lo lejano y subestima lo cercano.

La marca (PDF "Marcadores_fiduciales_A4 ... 05_MATRIZ"): cuadro negro de 200 mm = 8 x 8 celdas de 25 mm, borde negro
de 1 celda y matriz interior de 6 x 6 asimétrica. NO pertenece a ningún diccionario de cv2.aruco (distancia mínima
6-8 bits a DICT_6X6_*, APRILTAG_36h10/36h11, ARUCO_MIP_36h12), pero se puede declarar como diccionario propio de
1 marcador: así cv2.aruco la detecta, da sus 4 esquinas y además su orientación (la matriz es asimétrica: girada
90/180/270 difiere en 20 de 36 bits).

Qué hace:
  detectar(bgr)            -> marcas con sus 4 esquinas (orden de la marca impresa: sup-izq, sup-der, inf-der, inf-izq)
                              con aruco (varias escalas) y, si falla, con el detector de marca_escala (contornos);
                              las esquinas se afinan ajustando una recta a cada borde (subpíxel).
  homografia(marcas)       -> H: imagen (px) -> plano de la pared (mm). Con 1 marca: exacta con sus 4 esquinas.
                              Con 2+ marcas: UNA sola H ajustada con todas las esquinas, con la condición de que
                              cada marca sea un cuadrado de 200 mm (su posición y giro en la pared son incógnitas).
                              La marca lejana aporta justo lo que falta: cómo se achica la pared a lo lejos.
  medir(H, p, q)           -> distancia real (cm) entre dos puntos de la foto.
  medir_horizontal(H, x0, x1, y)
  columnas_cm(H, columnas) -> ancho de cada columna de mp.columnas(seg) (y paños entre ellas) en cm.

LIMITACIÓN IMPORTANTE: la homografía solo vale para puntos que están EN EL PLANO DE LA PARED donde está pegada la
marca. Una columna que sobresale unos cm, un volado, una pared de otro plano (retranqueo, casa vecina, segundo piso
con volado) o el piso quedan mal medidos. Tampoco corrige la distorsión del lente (gran angular del celular).
"""
import numpy as np
import cv2

LADO_MM = 200.0
# matriz interior 6x6 (1 = negro), leída del PDF rasterizado
_MATRIZ = np.array([[1, 1, 0, 0, 1, 0],
                    [1, 0, 0, 1, 0, 0],
                    [0, 1, 1, 0, 1, 0],
                    [0, 0, 1, 0, 1, 1],
                    [1, 1, 0, 0, 0, 0],
                    [0, 1, 0, 1, 0, 1]], np.uint8)
_CUADRO = np.float32([[0, 0], [LADO_MM, 0], [LADO_MM, LADO_MM], [0, LADO_MM]])


# ------------------------------------------------------------------ detección
def _detector():
    A = cv2.aruco
    D = A.Dictionary(A.Dictionary.getByteListFromBits(1 - _MATRIZ), 6, 3)   # aruco: bit 1 = blanco
    p = A.DetectorParameters()
    p.cornerRefinementMethod = A.CORNER_REFINE_SUBPIX
    p.minMarkerPerimeterRate = 0.005          # marcas de ~20 px en fotos de WhatsApp
    p.errorCorrectionRate = 0.6
    return A.ArucoDetector(D, p)


def _ordenar_geom(q):
    """sup-izq, sup-der, inf-der, inf-izq por geometría (para el detector de contornos, sin orientación)"""
    q = np.asarray(q, np.float32).reshape(4, 2); c = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]
    return np.roll(q, -int(np.argmin(q.sum(1))), axis=0)


def _por_aruco(gris):
    det = _detector(); H, W = gris.shape
    hall = []
    for e in (1.0, 2.0, 3.0, 4.0):
        if max(H, W) * e > 6000: continue
        g = gris if e == 1 else cv2.resize(gris, None, fx=e, fy=e, interpolation=cv2.INTER_CUBIC)
        co, ids, _ = det.detectMarkers(g)
        if ids is None: continue
        for c in co: hall.append(c.reshape(4, 2) / e)
    return hall


def _por_contorno(bgr):
    """mismo criterio que marca_escala.buscar(), pero devolviendo el cuadrilátero"""
    import marca_escala as me
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    e = 2600 / max(g.shape)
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
            L = me._es_marca(g, p)
            if L and L >= 0.012 * max(g.shape):
                q = _ordenar_geom(p).astype(np.float32)
                q = cv2.cornerSubPix(g, q.reshape(-1, 1, 2), (3, 3), (-1, -1),
                                     (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)).reshape(4, 2)
                hall.append(q / e)
    return hall


def _afinar_bordes(gris, q):
    """Ajusta una recta a cada borde negro->claro (máximo del gradiente a lo largo de la normal, con subpíxel)
    y recalcula las esquinas como cruce de rectas. Más estable que una esquina sola en marcas de 20 px."""
    g = cv2.GaussianBlur(gris.astype(np.float32), (3, 3), 0.7)
    q = np.asarray(q, np.float64); c = q.mean(0)
    lado = np.mean([np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)])
    r = max(2.0, 0.12 * lado); ts = np.linspace(-r, r, int(8 * r) + 1)
    rectas = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]; d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]])
        if np.dot(n, (a + b) / 2 - c) < 0: n = -n                       # normal hacia afuera
        pts = []
        for s in np.linspace(0.15, 0.85, max(8, int(lado))):
            p0 = a + s * (b - a); xy = p0[None] + ts[:, None] * n[None]
            perf = cv2.remap(g, xy[:, 0].astype(np.float32).reshape(1, -1), xy[:, 1].astype(np.float32).reshape(1, -1),
                             cv2.INTER_LINEAR).ravel()
            dp = np.diff(perf)                                           # adentro negro -> afuera claro: dp > 0
            k = int(np.argmax(dp))
            if dp[k] <= 0 or k == 0 or k == len(dp) - 1: continue
            den = dp[k - 1] - 2 * dp[k] + dp[k + 1]
            off = 0.5 * (dp[k - 1] - dp[k + 1]) / den if den != 0 else 0.0
            t = ts[0] + (k + 0.5 + off) * (ts[1] - ts[0])
            pts.append(p0 + t * n)
        if len(pts) < 5: return q.astype(np.float32), False
        vx, vy, x0, y0 = cv2.fitLine(np.float32(pts), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        rectas.append((np.array([x0, y0]), np.array([vx, vy])))
    out = []
    for i in range(4):                       # esquina i = cruce del borde (i-1) con el borde i
        (p1, d1), (p2, d2) = rectas[i - 1], rectas[i]
        M = np.array([d1, -d2]).T
        if abs(np.linalg.det(M)) < 1e-6: return q.astype(np.float32), False
        s = np.linalg.solve(M, p2 - p1); out.append(p1 + s[0] * d1)
    out = np.array(out)
    if np.max(np.linalg.norm(out - q, axis=1)) > 0.15 * lado: return q.astype(np.float32), False
    return out.astype(np.float32), True


def detectar(bgr, afinar=True):
    """Marcas de la foto, de mayor a menor. Cada una: dict(esquinas (4x2, px; sup-izq, sup-der, inf-der, inf-izq de
    la marca impresa), centro, lado_px, metodo 'aruco'|'contorno', afinada bool)."""
    gris = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    grupos = []
    def agregar(q, metodo):
        c = q.mean(0); L = np.mean([np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)])
        for gr in grupos:
            if np.linalg.norm(gr['c'] - c) < 0.5 * gr['L']:
                if gr['metodo'] == metodo: gr['qs'].append(q)
                elif metodo == 'aruco': gr.update(qs=[q], metodo='aruco')      # aruco manda: trae la orientación
                return
        grupos.append(dict(c=c, L=L, qs=[q], metodo=metodo))
    for q in _por_aruco(gris): agregar(q, 'aruco')
    try:
        for q in _por_contorno(bgr): agregar(q, 'contorno')
    except Exception: pass
    out = []
    for gr in grupos:
        q = np.median(np.array(gr['qs']), axis=0).astype(np.float32)
        ok = False
        if afinar: q, ok = _afinar_bordes(gris, q)
        L = float(np.mean([np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)]))
        out.append(dict(esquinas=q, centro=tuple(np.round(q.mean(0), 1)), lado_px=L, metodo=gr['metodo'], afinada=ok))
    return sorted(out, key=lambda m: -m['lado_px'])


# ------------------------------------------------------------------ homografía
def _aplicar(H, pts):
    pts = np.asarray(pts, np.float64).reshape(-1, 2)
    p = np.c_[pts, np.ones(len(pts))] @ H.T
    return p[:, :2] / p[:, 2:3]


def _G_de(v):
    return np.append(v, 1.0).reshape(3, 3)


def homografia(marcas, lado_mm=LADO_MM, iter_max=100):
    """H (3x3) imagen px -> pared mm, más info. Acepta la lista de detectar() o una lista de arrays 4x2.
    Origen y ejes: los de la primera marca (la más grande); x hacia su borde superior derecho."""
    Q = [np.asarray(m['esquinas'] if isinstance(m, dict) else m, np.float64).reshape(4, 2) for m in marcas]
    if not Q: return None
    sq = _CUADRO.astype(np.float64) * (lado_mm / LADO_MM)
    # normalizar coordenadas de imagen (mejor condicionamiento)
    todo = np.vstack(Q); mu = todo.mean(0); esc = np.sqrt(2) / np.mean(np.linalg.norm(todo - mu, axis=1))
    T = np.array([[esc, 0, -esc * mu[0]], [0, esc, -esc * mu[1]], [0, 0, 1]])
    Qn = [_aplicar(T, q) for q in Q]
    G0 = cv2.getPerspectiveTransform(sq.astype(np.float32), Qn[0].astype(np.float32)).astype(np.float64)
    G0 /= G0[2, 2]
    if len(Q) == 1:
        G = G0; err = np.zeros(4)
    else:
        # incógnitas: G (8) + (tx, ty, giro) de cada marca extra en el plano de la pared
        p0 = [G0.ravel()[:8]]
        for qn in Qn[1:]:
            w = _aplicar(np.linalg.inv(G0), qn)                         # marca k vista desde la H de la marca 1
            a = w - w.mean(0); b = sq - sq.mean(0)                     # Procrustes rígido cuadro -> w
            U, _, Vt = np.linalg.svd(b.T @ a); R = (U @ Vt).T
            if np.linalg.det(R) < 0: R = -R
            th = np.arctan2(R[1, 0], R[0, 0]); t = w.mean(0) - R @ sq.mean(0)
            p0.append([t[0], t[1], th])
        p = np.concatenate([np.ravel(x) for x in p0])

        def resid(p):
            G = _G_de(p[:8]); r = [_aplicar(G, sq) - Qn[0]]
            for k, qn in enumerate(Qn[1:]):
                tx, ty, th = p[8 + 3 * k:11 + 3 * k]
                R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
                r.append(_aplicar(G, sq @ R.T + [tx, ty]) - qn)
            return np.concatenate([x.ravel() for x in r])
        lam = 1e-3; r = resid(p); c = r @ r
        for _ in range(iter_max):                                       # Levenberg-Marquardt con jacobiano numérico
            J = np.empty((len(r), len(p)))
            for j in range(len(p)):
                h = 1e-7 * max(1.0, abs(p[j])); dp = np.zeros_like(p); dp[j] = h
                J[:, j] = (resid(p + dp) - r) / h
            A = J.T @ J; g = J.T @ r
            mejor = False
            for _ in range(10):
                paso = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), -g)
                rn = resid(p + paso); cn = rn @ rn
                if cn < c: p, r, c, lam, mejor = p + paso, rn, cn, lam * 0.3, True; break
                lam *= 10
            if not mejor or np.linalg.norm(paso) < 1e-12 * (1 + np.linalg.norm(p)): break
        G = _G_de(p[:8]); err = r
    Gpx = np.linalg.inv(T) @ G                                          # pared mm -> imagen px
    H = np.linalg.inv(Gpx); H /= H[2, 2]
    # error de cada esquina en px: distancia entre la esquina vista y la del cuadrado ideal reproyectado
    err_px = np.linalg.norm(err.reshape(-1, 2) / esc, axis=1)
    return dict(H=H, n_marcas=len(Q), err_px_medio=float(err_px.mean()), err_px_max=float(err_px.max()))


def medir(H, p, q):
    """distancia real en cm entre dos puntos (x, y) de la foto, ambos sobre el plano de la pared"""
    a, b = _aplicar(H, [p, q]); return float(np.linalg.norm(b - a) / 10)


def medir_horizontal(H, x0, x1, y):
    """distancia real en cm entre (x0, y) y (x1, y) de la foto (puntos en el plano de la pared)"""
    return medir(H, (x0, y), (x1, y))


def mm_px_local(H, x, y, eje='x'):
    """mm por píxel en (x, y) en la dirección horizontal ('x') o vertical ('y') de la foto (diagnóstico)"""
    d = (1.0, 0.0) if eje == 'x' else (0.0, 1.0)
    return medir(H, (x - d[0] / 2, y - d[1] / 2), (x + d[0] / 2, y + d[1] / 2)) * 10


def columnas_cm(H, columnas, y=None, rango_pct=None, muros=True):
    """Ancho en cm de cada columna de mp.columnas(seg) (dicts con izq, der, y0, y1), medido a su altura media o a la
    altura y que se pase (p. ej. la fila de la marca, que es donde mejor vale la homografía). Devuelve el mismo
    formato que usa el servidor: columnas [dict(x0, x1, ancho_px, cm=[lo, hi], cm_med, y)] y muros (paños entre
    columnas). rango_pct: ± de la banda (por defecto 5 %, válido con 2+ marcas separadas a lo largo de la pared;
    con UNA sola marca la homografía extrapola mal lejos de ella: usar solo cerca de la marca y con banda mayor)."""
    k = rango_pct if rango_pct is not None else 5.0
    rango = lambda v: [round(v * (1 - k / 100), 1), round(v * (1 + k / 100), 1)]
    cs, out_m = [], []
    for c in columnas:
        yy = y if y is not None else (c['y0'] + c['y1']) / 2
        v = medir_horizontal(H, c['izq'], c['der'], yy)
        cs.append(dict(x0=round(c['izq']), x1=round(c['der']), ancho_px=round(c['der'] - c['izq']), cm=rango(v),
                       cm_med=round(v, 1), y=int(yy)))
    if muros:
        for a, b in zip(columnas, columnas[1:]):
            if b['izq'] - a['der'] <= 0: continue
            yy = y if y is not None else (max(a['y0'], b['y0']) + min(a['y1'], b['y1'])) / 2
            v = medir_horizontal(H, a['der'], b['izq'], yy)
            out_m.append(dict(x0=round(a['der']), x1=round(b['izq']), px=round(b['izq'] - a['der']), cm=rango(v),
                              cm_med=round(v, 1), y=int(yy)))
    return dict(columnas=cs, muros=out_m)


def es_nuestra(gris, q, max_bits=4):
    """¿El dibujo interior es el de NUESTRA marca? (descarta marcas viejas de otras pruebas, rejillas, etc.)
    Endereza la marca a 8x8 celdas, lee la matriz 6x6 interior y la compara con _MATRIZ en sus 4 giros."""
    q = np.asarray(q, np.float32).reshape(4, 2); s = 10
    dst = np.float32([[0, 0], [8 * s, 0], [8 * s, 8 * s], [0, 8 * s]])
    w = cv2.warpPerspective(gris, cv2.getPerspectiveTransform(q, dst), (8 * s, 8 * s), flags=cv2.INTER_AREA)
    celdas = w.reshape(8, s, 8, s)[:, 2:s - 2, :, 2:s - 2].mean(axis=(1, 3))
    borde = np.r_[celdas[0], celdas[-1], celdas[1:-1, 0], celdas[1:-1, -1]]
    claro = np.percentile(celdas[1:-1, 1:-1], 90)
    if claro - np.median(borde) < 30: return False                       # sin contraste: no es marca
    u = (np.median(borde) + claro) / 2
    if (borde > u).mean() > 0.15: return False                            # el borde de 1 celda debe ser negro
    bits = (celdas[1:-1, 1:-1] < u).astype(np.uint8)                      # 1 = negro
    return min(int((np.rot90(bits, k) != _MATRIZ).sum()) for k in range(4)) <= max_bits


def validas(bgr, afinar=True):
    """detectar() dejando solo las marcas con nuestro dibujo (las de aruco ya lo cumplen)."""
    gris = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return [m for m in detectar(bgr, afinar) if m['metodo'] == 'aruco' or es_nuestra(gris, m['esquinas'])]


def oblicuidad(m):
    """lado mayor / lado menor de la marca: 1,00 de frente; ~1,16 con 30° de costado; ~1,43 con 45°."""
    q = np.asarray(m['esquinas'], np.float64).reshape(4, 2)
    L = [np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)]
    return float(max(L) / min(L))


def plano(bgr, afinar=True):
    """Atajo: detecta las marcas (solo las nuestras) y ajusta la homografía. None si no hay marca."""
    ms = validas(bgr, afinar)
    if not ms: return None
    h = homografia(ms); h['marcas'] = ms
    return h


def dibujar(bgr, marcas, color=(0, 255, 255)):
    out = bgr.copy()
    for i, m in enumerate(marcas):
        q = np.asarray(m['esquinas'] if isinstance(m, dict) else m)
        cv2.polylines(out, [np.round(q * 8).astype(np.int32)], True, color, 1, cv2.LINE_AA, shift=3)
        for j, p in enumerate(q):
            cv2.circle(out, tuple(np.round(p * 8).astype(int)), 2 * 8, (0, 0, 255) if j == 0 else (255, 0, 0), 1, cv2.LINE_AA, shift=3)
    return out


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        im = cv2.imread(f); h = plano(im)
        if not h: print(f, 'sin marca'); continue
        print(f, im.shape[1], 'x', im.shape[0], h['n_marcas'], 'marcas, error medio', round(h['err_px_medio'], 2), 'px')
        for m in h['marcas']:
            print('  ', m['metodo'], m['centro'], round(m['lado_px'], 1), 'px', np.round(m['esquinas'], 1).tolist())
