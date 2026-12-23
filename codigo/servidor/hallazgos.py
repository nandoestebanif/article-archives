"""Hallazgos individuales (cada grieta, mancha de humedad y zona de acero) con su contorno, para que el inspector los confirme o descarte en la app.
Coordenadas normalizadas 0..1 sobre la foto analizada. Sin modelos: solo OpenCV."""
import cv2, numpy as np


def _poligono(m, W, H, max_pts=60):
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs: return []
    c = max(cs, key=cv2.contourArea); eps = 0.004 * cv2.arcLength(c, True)
    a = cv2.approxPolyDP(c, eps, True)[:, 0, :]
    while len(a) > max_pts: eps *= 1.5; a = cv2.approxPolyDP(c, eps, True)[:, 0, :]
    return [[round(float(x) / W, 4), round(float(y) / H, 4)] for x, y in a]


def _manchas(mask, tipo, pref, min_frac, maxn=10):
    if mask is None or not mask.any(): return []
    H, W = mask.shape[:2]; n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    orden = sorted(range(1, n), key=lambda i: -st[i, cv2.CC_STAT_AREA])[:maxn]; out = []
    for i in orden:
        if st[i, cv2.CC_STAT_AREA] < min_frac * H * W: continue
        out.append(dict(id=f'{pref}{len(out) + 1}', tipo=tipo, area_pct=round(float(100 * st[i, cv2.CC_STAT_AREA] / (H * W)), 2),
                        poligono=_poligono(lab == i, W, H)))
    return out


def hallazgos_de(gs, mk, hum, ace):
    """gs: lista de grietas de grietas_por_elemento.analizar (n, forma, elemento, x, y, largo_cm); mk, hum, ace: máscaras uint8."""
    out = []
    H, W = mk.shape[:2]
    if gs and mk.any():
        # una grieta larga sale en varios trozos: se juntan los trozos que están cerca (3 veces más lejos que al contarlos) para que sea UN hallazgo
        unir = max(9, max(mk.shape) // 80); k = 3 * unir | 1
        _, cc = cv2.connectedComponents(cv2.dilate(mk, np.ones((k, k), np.uint8)))
        ys, xs = np.nonzero(cc); grupos = {}
        for g in gs:
            lab = cc[min(H - 1, g['y']), min(W - 1, g['x'])]
            if lab == 0 and len(xs): i = int(np.argmin((xs - g['x']) ** 2 + (ys - g['y']) ** 2)); lab = cc[ys[i], xs[i]]
            if lab: grupos.setdefault(int(lab), []).append(g)
        for lab, trozos in sorted(grupos.items(), key=lambda t: t[1][0]['n']):
            rep = max(trozos, key=lambda g: g.get('largo_px', 0)); largo = sum(g.get('largo_cm', 0) for g in trozos)
            m = cv2.dilate(((mk > 0) & (cc == lab)).astype(np.uint8), np.ones((7, 7), np.uint8))
            out.append(dict(id=f"g{trozos[0]['n']}", tipo='grieta', forma=rep['forma'], elemento=rep['elemento'], largo_cm=round(largo, 1) if largo else None,
                            trozos=len(trozos), poligono=_poligono(m, W, H)))
    out += _manchas(hum, 'humedad', 'h', 0.004)
    out += _manchas(ace, 'acero', 'a', 0.0003)
    return out
