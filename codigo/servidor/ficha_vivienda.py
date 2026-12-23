"""Ficha por vivienda: reglas sobre la segmentación de elementos para indicadores de la E.030 / E.070.

Entrada: máscara semántica (0 fondo, 1 muro, 2 muro_ligero, 3 columna, 4 banda, 5 ventana, 6 puerta, 255 no cuenta).
Todo se calcula sobre la fachada principal (conteo_elementos.fachada_principal).

Piezas:
- niveles(): bandas horizontales (vigas/losas) = filas donde la banda ocupa buena parte del ancho de la fachada.
- pisos(): tramos entre niveles, de abajo hacia arriba, con su composición (muro, ligero, vanos, columnas) y su ancho.
- Reglas (cada una devuelve True/False/None = no determinable, y un texto con el porqué):
  * piso_blando: 1er piso con mucho menos muro que los de arriba (cochera, tienda).        E.030 Tabla 11
  * volado: un piso más ancho que el de abajo (> 10 %).                                    E.030 Tabla 11 (geométrica vertical)
  * discontinuidad: eje de columna de un piso alto sin columna debajo.                     E.030 Tabla 11
  * columna_sin_viga: columna cuyo extremo superior no toca una banda (muro encima).       E.070 Art. 22.a
  * columna_corta: ventana alta (alféizar > 50 % del piso) pegada a una columna.           E.070 Art. 33
  * parapeto: muro sobre la última banda, bajo (< 50 % de un piso); arriostrado si tiene columnetas.  E.070 Art. 81
"""
import numpy as np, cv2
from conteo_elementos import fachada_principal, contar_pisos, filas_apiladas, MURO, LIGERO, COLUMNA, BANDA, VENTANA, PUERTA, NO

def contar_pisos_validado(m):
    """el mismo criterio del conteo validado (90 % exacto): máximo entre tramos por vigas y filas de vanos"""
    return max(contar_pisos(m), filas_apiladas(m))

CONS = (MURO, LIGERO, COLUMNA, BANDA, VENTANA, PUERTA)

def niveles(m, frac=0.30, min_alto=None):
    """[(y0, y1)] de bandas horizontales, de arriba hacia abajo"""
    H, W = m.shape
    cons = np.isin(m, CONS)
    ancho = cons.sum(1).astype(float)
    banda = (m == BANDA).sum(1) / np.maximum(ancho, 1)
    es = (banda > frac) & (ancho > 0.1 * W)
    es = cv2.morphologyEx(es.astype(np.uint8)[:, None], cv2.MORPH_CLOSE, np.ones((max(3, H // 150), 1), np.uint8))[:, 0] > 0
    out, y = [], 0
    while y < H:
        if es[y]:
            y0 = y
            while y < H and es[y]: y += 1
            if y - y0 >= (min_alto or max(2, H // 300)): out.append((y0, y))
        y += 1
    return out

def _tramo(m, y0, y1):
    t = m[y0:y1]; cons = np.isin(t, CONS)
    cols = np.where(cons.any(0))[0]
    tot = max(int(np.isin(t, (MURO, LIGERO, VENTANA, PUERTA, COLUMNA)).sum()), 1)
    return dict(y0=int(y0), y1=int(y1), alto=int(y1 - y0),
                ancho=int(cols.max() - cols.min() + 1) if len(cols) else 0, x0=int(cols.min()) if len(cols) else 0,
                x1=int(cols.max()) if len(cols) else 0,
                muro=float((t == MURO).sum() / tot), ligero=float((t == LIGERO).sum() / tot),
                vano=float(np.isin(t, (VENTANA, PUERTA)).sum() / tot), columna=float((t == COLUMNA).sum() / tot),
                cons=float(cons.mean()))

def pisos(m):
    """tramos entre niveles, de ABAJO hacia ARRIBA. También devuelve lo que hay sobre la última banda (posible parapeto)."""
    H, W = m.shape
    lv = niveles(m)
    cons_rows = np.where(np.isin(m, CONS).sum(1) > 0.05 * W)[0]
    if len(cons_rows) == 0: return [], None, lv
    top, bot = cons_rows.min(), cons_rows.max() + 1
    cortes = [top] + [y for l in lv for y in l] + [bot]
    tramos = []
    # tramos entre niveles (saltando el interior de cada banda)
    bordes = [(top, lv[0][0])] if lv else [(top, bot)]
    for a, b in zip(lv, lv[1:]): bordes.append((a[1], b[0]))
    if lv: bordes.append((lv[-1][1], bot))
    tramos = [_tramo(m, a, b) for a, b in bordes if b - a > 0.03 * H]
    if not tramos: return [], None, lv
    # si las bandas visibles no explican el número de pisos del conteo validado (tarrajeadas, vigas tapadas),
    # se reparte la altura de la fachada en N pisos iguales
    n_val = contar_pisos_validado(m)
    n_bandas = len([t for t in tramos if t['alto'] >= 0.5 * max(t2['alto'] for t2 in tramos)])
    if n_val >= 2 and n_bandas < n_val:
        # hay más pisos que vigas visibles: los límites entre pisos NO se ven → no se inventan (antes se repartía)
        return None, None, lv
    tipico = np.median([t['alto'] for t in tramos if t['alto'] > 0.08 * H] or [tramos[0]['alto']])
    # el tramo más alto de la imagen (encima de la última banda) es parapeto si es bajo
    sobre = None
    if lv and tramos[0]['y1'] <= lv[0][0] + 1 and tramos[0]['alto'] < 0.5 * tipico:
        sobre = tramos.pop(0)
    # el tramo de abajo es sobrecimiento/vereda si es muy bajo
    if tramos and tramos[-1]['alto'] < 0.25 * tipico: tramos.pop()
    return tramos[::-1], sobre, lv           # piso 1 primero

def _ejes(m, y0, y1, tol):
    n, cc, st, _ = cv2.connectedComponentsWithStats((m[y0:y1] == COLUMNA).astype(np.uint8))
    xs = sorted(st[k, 0] + st[k, 2] / 2 for k in range(1, n) if st[k, 3] > 0.4 * (y1 - y0) and st[k, 3] > 1.5 * st[k, 2])
    ejes = []
    for x in xs:
        if not ejes or x - ejes[-1] > tol: ejes.append(x)
    return ejes

def reglas(m_entera):
    m = fachada_principal(m_entera)
    H, W = m.shape
    ps, sobre, lv = pisos(m)
    if ps is None:                                   # límites de pisos no visibles: solo se reporta el número
        R = dict(n_pisos=contar_pisos_validado(m), pisos=[], parapeto_tramo=None, limites='no visibles')
        for k in ('piso_blando', 'volado', 'discontinuidad', 'columna_corta'):
            R[k], R[k + '_porque'] = None, 'límites entre pisos no visibles (vigas tapadas o tarrajeadas)'
        ps = []
    else:
        R = dict(n_pisos=len(ps), pisos=ps, parapeto_tramo=sobre, limites='por vigas')
    tol = max(8, W // 40)
    # --- piso blando
    # el último piso sin ningún vano suele ser muro en construcción (sin techo): no cuenta como "piso de arriba"
    superiores = [p for i, p in enumerate(ps[1:], 2) if not (i == len(ps) and p['vano'] < 0.03)]
    if len(ps) >= 2 and superiores:
        arriba = np.median([p['muro'] + p['ligero'] for p in superiores])
        abajo = ps[0]['muro'] + ps[0]['ligero']
        R['piso_blando'] = bool(abajo < 0.5 * arriba and ps[0]['vano'] > 0.45)
        R['piso_blando_porque'] = f"muro 1er piso {abajo:.0%} vs pisos superiores {arriba:.0%}; vanos 1er piso {ps[0]['vano']:.0%}"
    elif len(ps) >= 2:
        R['piso_blando'], R['piso_blando_porque'] = None, 'piso superior sin vanos (¿en construcción?)'
    else:
        R['piso_blando'], R['piso_blando_porque'] = None, 'un solo piso'
    # --- volado / geométrica vertical
    if len(ps) >= 2:
        sal = [(i + 2, ps[i + 1]['ancho'] / max(ps[i]['ancho'], 1)) for i in range(len(ps) - 1)]
        peor = max(sal, key=lambda t: t[1])
        R['volado'] = bool(peor[1] > 1.10)
        R['volado_porque'] = f"piso {peor[0]} es {peor[1]:.0%} del ancho del piso de abajo"
    else:
        R['volado'], R['volado_porque'] = None, 'un solo piso'
    # --- discontinuidad de columnas
    if len(ps) >= 2:
        ej = [_ejes(m, p['y0'], p['y1'], tol) for p in ps]
        falt = []
        for i in range(1, len(ps)):
            for x in ej[i]:
                if ej[i - 1] and not any(abs(x - x2) <= 2 * tol for x2 in ej[i - 1]):
                    # solo si debajo hay construcción (no vacío ni oclusión)
                    col = m[ps[i - 1]['y0']:ps[i - 1]['y1'], int(max(0, x - tol)):int(min(W, x + tol))]
                    if np.isin(col, (MURO, LIGERO, VENTANA, PUERTA)).mean() > 0.5: falt.append((i + 1, int(x)))
        R['discontinuidad'] = bool(falt) if any(ej[:-1]) else None
        R['discontinuidad_porque'] = (f"columnas sin continuidad abajo en (piso, x): {falt}" if falt else f"ejes por piso: {[len(e) for e in ej]}")
        R['ejes_por_piso'] = [[int(x) for x in e] for e in ej]
    else:
        R['discontinuidad'], R['discontinuidad_porque'] = None, 'un solo piso'
    # --- columna que no llega a la viga (extremo superior con muro encima)
    n, cc, st, _ = cv2.connectedComponentsWithStats((m == COLUMNA).astype(np.uint8))
    malas = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if h < 0.12 * H or h < 1.5 * w or y < 0.03 * H: continue
        franja = m[max(0, y - max(4, H // 60)):y, x:x + w]
        if franja.size and np.isin(franja, (MURO, LIGERO)).mean() > 0.6 and (franja == BANDA).mean() < 0.15:
            malas.append(int(x + w / 2))
    R['columna_sin_viga'] = bool(malas) if n > 1 else None
    R['columna_sin_viga_porque'] = f"columnas con muro encima en x = {malas}" if malas else ('sin columnas' if n <= 1 else 'todas llegan a una banda')
    # --- columna corta: ventana con alféizar alto, pegada a una columna
    cortas = []
    nv, ccv, stv, _ = cv2.connectedComponentsWithStats((m == VENTANA).astype(np.uint8))
    for p in ps:
        for k in range(1, nv):
            x, y, w, h, a = stv[k]
            if a < 0.002 * H * W or y + h < p['y0'] or y > p['y1']: continue
            alfeizar = (p['y1'] - (y + h)) / max(p['alto'], 1)
            # columna corta: ventana alta Y baja (franja), con muro lleno debajo; no en pisos repartidos a ciegas
            debajo = m[y + h:p['y1'], x:x + w]
            if alfeizar > 0.5 and h < 0.35 * p['alto'] and p.get('por') != 'reparto' and debajo.size and np.isin(debajo, (MURO, LIGERO)).mean() > 0.7:
                lados = np.concatenate([m[y:y + h, max(0, x - tol):x].ravel(), m[y:y + h, x + w:min(W, x + w + tol)].ravel()])
                if lados.size and (lados == COLUMNA).mean() > 0.2: cortas.append((ps.index(p) + 1, int(x + w / 2), round(alfeizar, 2)))
    R['columna_corta'] = bool(cortas) if nv > 1 else None
    R['columna_corta_porque'] = f"ventanas altas junto a columna (piso, x, alféizar/piso): {cortas}" if cortas else ('sin ventanas' if nv <= 1 else 'ninguna ventana alta junto a columna')
    # --- parapeto
    if sobre is not None and sobre['muro'] + sobre['ligero'] > 0.4:
        cols_par = _ejes(m, sobre['y0'], sobre['y1'], tol)
        R['parapeto'] = True
        R['parapeto_arriostrado'] = len(cols_par) >= 2
        R['parapeto_porque'] = f"muro de {sobre['alto']} px sobre la última banda; {len(cols_par)} columnetas visibles"
    else:
        R['parapeto'], R['parapeto_arriostrado'], R['parapeto_porque'] = False, None, 'no hay muro bajo sobre la última banda'
    if R.get('limites') == 'no visibles':          # las reglas por piso no aplican
        for k in ('piso_blando', 'volado', 'discontinuidad', 'columna_corta'):
            R[k], R[k + '_porque'] = None, 'límites entre pisos no visibles (vigas tapadas o tarrajeadas)'
    return R

def dibujar(img, m_entera, R):
    """overlay para revisión: pisos numerados, niveles y banderas"""
    m = fachada_principal(m_entera); o = img.copy(); H, W = m.shape
    COL = {MURO: (80, 40, 230), LIGERO: (0, 215, 255), COLUMNA: (230, 60, 150), BANDA: (0, 140, 255), VENTANA: (60, 200, 30), PUERTA: (230, 60, 30)}
    for k, c in COL.items(): o[m == k] = (0.5 * o[m == k] + 0.5 * np.array(c)).astype(np.uint8)
    for i, p in enumerate(R['pisos'], 1):
        cv2.rectangle(o, (p['x0'], p['y0']), (p['x1'], p['y1']), (255, 255, 255), 2)
        cv2.putText(o, f'P{i}', (p['x0'] + 6, p['y0'] + 34), 0, 1.1, (0, 0, 0), 6); cv2.putText(o, f'P{i}', (p['x0'] + 6, p['y0'] + 34), 0, 1.1, (255, 255, 255), 2)
    if R['parapeto_tramo'] is not None:
        p = R['parapeto_tramo']; cv2.rectangle(o, (p['x0'], p['y0']), (p['x1'], p['y1']), (0, 255, 255), 3)
    return o

def fachada_completa(m_entera):
    """¿La foto sirve para pisos / piso blando / volado? La fachada principal no debe estar cortada por el borde
    superior ni inferior y debe ocupar al menos 25 % del alto. (156 de 233 fotos cumplen.)"""
    m = fachada_principal(m_entera); H, W = m.shape; c = np.isin(m, CONS)
    filas = np.where(c.sum(1) > 0.02 * W)[0]
    if len(filas) == 0: return False, 'sin fachada'
    xs = np.where(c.any(0))[0]; ancho = (xs.max() - xs.min()) / W
    motivos = []
    if c[:max(3, H // 100)].mean() > 0.15 * ancho: motivos.append('cortada arriba')
    if c[-max(3, H // 100):].mean() > 0.15 * ancho: motivos.append('cortada abajo')
    if (filas.max() - filas.min()) / H < 0.25: motivos.append('muy pequeña')
    return not motivos, ', '.join(motivos) or 'fachada completa'
