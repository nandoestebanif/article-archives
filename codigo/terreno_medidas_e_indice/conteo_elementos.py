"""De la segmentación a números: pisos, ejes de columna y confinamiento por fachada.

Entrada: máscara semántica (0 fondo, 1 muro, 2 muro_ligero, 3 columna, 4 banda_concreto, 5 ventana, 6 puerta, 255 no cuenta).

- PISOS: se recorre la fachada de arriba a abajo en muchas verticales. En cada una se cuentan los tramos de "piso"
  (muro, ventana, puerta o columna) separados por bandas de concreto (vigas o losas). Un tramo cuenta solo si mide
  al menos 30 % del tramo más alto de esa vertical (descarta parapetos y franjas sueltas). Se toma la mediana de las
  verticales donde hay fachada.
- EJES DE COLUMNA: cada columna se corta en cada piso (la viga pasa por encima), así que un eje vertical aparece como
  varios pedazos alineados. Se agrupan los pedazos por su posición horizontal: cada grupo es un eje. Solo cuentan
  pedazos claramente verticales.
- CONFINAMIENTO: para cada paño de muro de albañilería (muro, no muro_ligero) se mira si tiene columna a la izquierda,
  a la derecha y banda arriba (en una franja de unos píxeles alrededor). Se reporta el % de área de muro confinada.
"""
import numpy as np, cv2

FONDO, MURO, LIGERO, COLUMNA, BANDA, VENTANA, PUERTA, NO = 0, 1, 2, 3, 4, 5, 6, 255
PISO = (MURO, LIGERO, COLUMNA, VENTANA, PUERTA)

def contar_pisos(m, paso=None, min_frac_alto=0.04):
    H, W = m.shape; paso = paso or max(2, W // 200)
    piso = np.isin(m, PISO); banda = m == BANDA
    cuentas = []
    for x in range(0, W, paso):
        col_p, col_b = piso[:, x], banda[:, x]
        if col_p.sum() < min_frac_alto * H: continue
        tramos, actual, en_banda = [], 0, False
        for y in range(H):
            if col_p[y]: actual += 1
            elif col_b[y] and actual > 0: tramos.append(actual); actual = 0          # una banda cierra el tramo
        if actual > 0: tramos.append(actual)
        if not tramos: continue
        grande = max(tramos)
        cuentas.append(sum(1 for t in tramos if t >= 0.3 * grande and t >= min_frac_alto * H))
    return int(np.median(cuentas)) if cuentas else 0

def ejes_columna(m, min_alto=0.04, tol=None):
    H, W = m.shape; tol = tol or max(6, W // 80)
    n, cc, st, _ = cv2.connectedComponentsWithStats((m == COLUMNA).astype(np.uint8))
    trozos = [(st[k, 0] + st[k, 2] / 2, st[k, 2], st[k, 3]) for k in range(1, n)
              if st[k, 3] >= min_alto * H and st[k, 3] >= 1.5 * st[k, 2]]
    trozos.sort()
    ejes = []                                    # [x_centro, ancho, alto acumulado]
    for x, w, h in trozos:
        if ejes and abs(x - ejes[-1][0]) <= max(tol, 0.75 * max(w, ejes[-1][1])):
            e = ejes[-1]; e[0] = (e[0] * e[2] + x * h) / (e[2] + h); e[1] = max(e[1], w); e[2] += h
        else:
            ejes.append([x, w, h])
    return len(ejes), [round(e[0]) for e in ejes]

def confinamiento(m, franja=None):
    H, W = m.shape; franja = franja or max(5, W // 100)
    n, cc, st, _ = cv2.connectedComponentsWithStats((m == MURO).astype(np.uint8))
    total = conf = 0; panos = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a < 0.005 * H * W: continue
        izq = m[y:y + h, max(0, x - franja):x]; der = m[y:y + h, x + w:min(W, x + w + franja)]
        arr = m[max(0, y - franja):y, x:x + w]
        c_izq = (izq == COLUMNA).mean() > 0.3 if izq.size else False
        c_der = (der == COLUMNA).mean() > 0.3 if der.size else False
        b_arr = (arr == BANDA).mean() > 0.3 if arr.size else False
        ok = c_izq and c_der and b_arr
        total += a; conf += a * ok; panos.append(dict(area=int(a), col_izq=c_izq, col_der=c_der, viga_arriba=b_arr, confinado=ok))
    return (conf / total if total else None), panos

def fachada_principal(m):
    """deja solo la fachada principal: la región de construcción (muro, columna, banda, vanos) más grande,
    priorizando la que está más cerca del centro de la foto. Lo demás pasa a 'no cuenta'."""
    H, W = m.shape
    cons = np.isin(m, (MURO, LIGERO, COLUMNA, BANDA, VENTANA, PUERTA)).astype(np.uint8)
    cons = cv2.morphologyEx(cons, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, cc, st, cen = cv2.connectedComponentsWithStats(cons)
    if n <= 1: return m
    def puntaje(k):
        d = np.hypot((cen[k][0] - W / 2) / W, (cen[k][1] - H / 2) / H)
        return st[k, 4] * (1.2 - d)
    k = max(range(1, n), key=puntaje)
    out = m.copy(); out[cc != k] = NO
    return out

def filas_de_vanos(m, min_area=0.002):
    """número de filas de ventanas/puertas a distinta altura (otra forma de contar pisos cuando la viga no se ve)"""
    H, W = m.shape
    n, cc, st, cen = cv2.connectedComponentsWithStats(np.isin(m, (VENTANA, PUERTA)).astype(np.uint8))
    vanos = sorted((st[k, 1], st[k, 1] + st[k, 3]) for k in range(1, n) if st[k, 4] > min_area * H * W)
    filas = []
    for y0, y1 in vanos:
        if filas and y0 < filas[-1][1] - 0.3 * (y1 - y0): filas[-1] = (min(filas[-1][0], y0), max(filas[-1][1], y1))
        else: filas.append((y0, y1))
    return len(filas)


def filas_apiladas(m, min_area=0.002, sep=0.1):
    """filas de vanos UNA ENCIMA DE OTRA (se solapan en x, separadas por muro): versión estricta de filas_de_vanos.
    Validado 2026-10-28 contra 136 fotos con pisos anotados por el usuario: con vigas + esta regla, 89 % exacto sobre la
    anotación y 93 % sobre la predicción (antes 85 % / 89 % con filas_de_vanos, que contaba puerta + ventana alta como 2 pisos)."""
    H, W = m.shape
    n, cc, st, _ = cv2.connectedComponentsWithStats(np.isin(m, (VENTANA, PUERTA)).astype(np.uint8))
    v = sorted((st[k, 1], st[k, 1] + st[k, 3], st[k, 0], st[k, 0] + st[k, 2]) for k in range(1, n) if st[k, 4] > min_area * H * W)
    if not v: return 0
    filas = []
    for y0, y1, x0, x1 in v:
        if filas and y0 < filas[-1][1] - 0.3 * (y1 - y0):
            f = filas[-1]; filas[-1] = (min(f[0], y0), max(f[1], y1), f[2] + [(x0, x1)])
        else: filas.append((y0, y1, [(x0, x1)]))
    cuenta = 1
    for a, b in zip(filas, filas[1:]):
        hueco = b[0] - a[1]; alto = np.mean([a[1] - a[0], b[1] - b[0]])
        solapa = any(min(x1, X1) - max(x0, X0) > 0 for x0, x1 in a[2] for X0, X1 in b[2])
        entre = m[a[1]:b[0]]
        muro = entre.size and np.isin(entre, (MURO, LIGERO, BANDA, COLUMNA)).mean() > 0.3
        if hueco > sep * alto and solapa and muro: cuenta += 1
    return cuenta

def indicadores(m, solo_principal=True):
    if solo_principal: m = fachada_principal(m)
    pisos_b = contar_pisos(m); pisos_v = filas_apiladas(m); pisos = max(pisos_b, pisos_v)
    n_ejes, xs = ejes_columna(m); frac, panos = confinamiento(m)
    tot = (m != NO).sum()
    return dict(pisos=pisos, pisos_por_vigas=pisos_b, pisos_por_vanos=pisos_v, ejes_columna=n_ejes, x_ejes=xs, confinado_frac=None if frac is None else round(frac, 2),
                panos=len(panos), pct_muro=round(100 * (m == MURO).sum() / tot, 1), pct_ligero=round(100 * (m == LIGERO).sum() / tot, 1),
                pct_vanos=round(100 * np.isin(m, (VENTANA, PUERTA)).sum() / max(np.isin(m, (MURO, LIGERO, VENTANA, PUERTA)).sum(), 1), 1))
