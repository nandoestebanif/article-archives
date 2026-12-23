"""Copy-paste de columnas y bandas de concreto (datos sintéticos para la Etapa 1).

Recorta columnas y bandas REALES (con su máscara) de unas fotos y las pega sobre paños de muro de ladrillo de otras,
respetando la lógica constructiva:
  - columna: vertical, ocupa todo el alto del paño de muro donde se pega (de banda a banda / de piso a techo)
  - banda:   horizontal, ocupa todo el ancho del paño donde se pega
Ajusta el color al de la foto destino (LAB), suaviza el borde y actualiza la máscara (la zona pegada pasa a esa clase).

Uso:  python copypaste_elementos.py <carpeta con img/ y mask/> <carpeta salida> [n_fotos] [semilla]
Las clases son las del notebook: 0 fondo, 1 muro, 2 muro_ligero, 3 columna, 4 banda_concreto, 5 ventana, 6 puerta, 255 no cuenta.
IMPORTANTE para entrenar: generar SOLO con fotos de entrenamiento de cada partición (nunca de las casas de prueba).
"""
import sys, random
from pathlib import Path
import numpy as np, cv2

MURO, COLUMNA, BANDA = 1, 3, 4

def instancias(img, mask, clase, min_px=1500):
    """recorta cada mancha conectada de la clase: (parche RGB, máscara 0/1, alto, ancho)"""
    n, cc, st, _ = cv2.connectedComponentsWithStats((mask == clase).astype(np.uint8))
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a < min_px: continue
        if clase == COLUMNA and h < 2.5 * w: continue        # solo columnas claramente verticales
        if clase == BANDA and w < 2.5 * h: continue          # solo bandas claramente horizontales
        if clase == BANDA and (cc[y:y + h, x:x + w] == k).mean() < 0.8: continue   # bandas completas, sin huecos
        m = (cc[y:y + h, x:x + w] == k).astype(np.uint8)
        if m.mean() < 0.6: continue                          # descarta formas raras (en L, en diagonal fuerte)
        out.append((img[y:y + h, x:x + w].copy(), m))
    return out

def ajustar_color(parche, m, ref):
    """lleva la luminosidad y el tono del parche a los del concreto de la foto destino (o, si no hay, a su muro)"""
    p = cv2.cvtColor(parche, cv2.COLOR_BGR2LAB).astype(np.float32); r = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
    k = m > 0
    for c in range(3):
        mu_p, sd_p = p[..., c][k].mean(), p[..., c][k].std() + 1e-3
        mu_r, sd_r = r[..., c].reshape(-1).mean(), r[..., c].reshape(-1).std() + 1e-3
        a = 0.6 if c == 0 else 0.35                          # se acerca, sin copiar del todo (conserva textura propia)
        p[..., c] = (p[..., c] - mu_p) * (1 + a * (sd_r / sd_p - 1)) + mu_p + a * (mu_r - mu_p)
    return cv2.cvtColor(np.clip(p, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)

def pegar(img, mask, parche, m, x, y, clase, borde=5):
    h, w = m.shape
    alfa = cv2.GaussianBlur(m.astype(np.float32), (2 * borde + 1, 2 * borde + 1), 0)[..., None] * (m[..., None] > 0)
    alfa = np.maximum(alfa, cv2.erode(m, np.ones((3, 3), np.uint8))[..., None].astype(np.float32))
    zona = img[y:y + h, x:x + w].astype(np.float32)
    img[y:y + h, x:x + w] = (alfa * parche + (1 - alfa) * zona).astype(np.uint8)
    mask[y:y + h, x:x + w][m > 0] = clase

def tramo_vertical(mask, x):
    """tramo continuo más largo de muro en la columna x de píxeles: (y0, y1)"""
    col = (mask[:, x] == MURO).astype(np.int8); mejor = (0, 0); y0 = None
    for y, v in enumerate(np.append(col, 0)):
        if v and y0 is None: y0 = y
        if not v and y0 is not None:
            if y - y0 > mejor[1] - mejor[0]: mejor = (y0, y)
            y0 = None
    return mejor

def tramo_horizontal(mask, y):
    return tramo_vertical(mask.T, y)

def zona_ladrillo(img, y0, y1, x0, x1, minimo=0.45):
    """el lugar exacto donde se pega también tiene que ser ladrillo visto"""
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    if len(hsv) == 0: return False
    rojo = ((hsv[:, 0] < 18) | (hsv[:, 0] > 165)) & (hsv[:, 1] > 55) & (hsv[:, 2] > 50)
    return rojo.mean() > minimo

def pegar_columna(img, mask, inst, rng):
    H, W = mask.shape
    for _ in range(40):                                      # busca un lugar válido
        x = rng.randrange(int(0.05 * W), int(0.95 * W))
        y0, y1 = tramo_vertical(mask, x); alto = y1 - y0
        if alto < 0.15 * H: continue
        parche, m = rng.choice(inst)
        tip = ancho_tipico(mask, COLUMNA, 0)
        ancho = tip * rng.uniform(0.85, 1.15) if tip else m.shape[1] * alto / m.shape[0]
        ancho = int(round(max(ancho, 0.025 * W, 12)))
        if ancho > 0.6 * alto: continue
        x0 = x - ancho // 2
        if x0 < 0 or x0 + ancho > W: continue
        zona = mask[y0:y1, x0:x0 + ancho]
        if (zona == MURO).mean() < 0.92: continue            # todo el ancho debe caer sobre muro (no sobre vanos)
        if not zona_ladrillo(img, y0, y1, max(0, x0 - ancho), min(W, x0 + 2 * ancho)): continue
        vec = mask[y0:y1, max(0, x0 - 3 * ancho):min(W, x0 + 4 * ancho)]
        if (vec == COLUMNA).any(): continue                  # no pegar pegado a otra columna
        P = cv2.resize(parche, (ancho, alto), interpolation=cv2.INTER_AREA)
        M = (cv2.resize(m, (ancho, alto), interpolation=cv2.INTER_NEAREST) > 0).astype(np.uint8)
        ref = img[mask == COLUMNA] if (mask == COLUMNA).sum() > 500 else img[mask == MURO]
        P = ajustar_color(P, M, ref.reshape(-1, 1, 3))
        pegar(img, mask, P, M, x0, y0, COLUMNA)
        return (x0, y0, ancho, alto)
    return None

def pegar_banda(img, mask, inst, rng):
    H, W = mask.shape
    for _ in range(40):
        y = rng.randrange(int(0.1 * H), int(0.9 * H))
        x0, x1 = tramo_horizontal(mask, y); largo = x1 - x0
        if largo < 0.2 * W: continue
        parche, m = rng.choice(inst)
        tip = ancho_tipico(mask, BANDA, 1)
        grosor = tip * rng.uniform(0.85, 1.15) if tip else m.shape[0] * largo / m.shape[1]
        grosor = int(round(min(max(grosor, 0.02 * H, 10), 0.08 * H)))
        y0 = y - grosor // 2
        if y0 < 0 or y0 + grosor > H: continue
        zona = mask[y0:y0 + grosor, x0:x1]
        if (zona == MURO).mean() < 0.92: continue
        if not zona_ladrillo(img, max(0, y0 - grosor), min(H, y0 + 2 * grosor), x0, x1): continue
        bordes = [mask[y0:y0 + grosor, max(0, x0 - 6):x0], mask[y0:y0 + grosor, x1:min(W, x1 + 6)]]
        if not all(b.size == 0 or (b == COLUMNA).mean() > 0.3 or (b != MURO).mean() > 0.5 for b in bordes): continue   # de columna a columna (o al borde del muro)
        vec = mask[max(0, y0 - 4 * grosor):min(H, y0 + 5 * grosor), x0:x1]
        if (vec == BANDA).any(): continue
        P = cv2.resize(parche, (largo, grosor), interpolation=cv2.INTER_AREA)
        M = (cv2.resize(m, (largo, grosor), interpolation=cv2.INTER_NEAREST) > 0).astype(np.uint8)
        ref = img[mask == BANDA] if (mask == BANDA).sum() > 500 else img[mask == MURO]
        P = ajustar_color(P, M, ref.reshape(-1, 1, 3))
        pegar(img, mask, P, M, x0, y0, BANDA)
        return (x0, y0, largo, grosor)
    return None

def es_ladrillo(img, mask, minimo=0.45):
    """fracción del muro con color de ladrillo (rojo/naranja y saturado): descarta muros tarrajeados o pintados"""
    k = mask == MURO
    if k.sum() < 1000: return False
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[k]
    rojo = ((hsv[:, 0] < 18) | (hsv[:, 0] > 165)) & (hsv[:, 1] > 55) & (hsv[:, 2] > 50)
    return rojo.mean() > minimo

def ancho_tipico(mask, clase, eje):
    """ancho (columna) o grosor (banda) mediano de los elementos reales de la foto; None si no hay"""
    n, cc, st, _ = cv2.connectedComponentsWithStats((mask == clase).astype(np.uint8))
    v = [st[k, 2] if eje == 0 else st[k, 3] for k in range(1, n) if st[k, 4] > 800]
    return float(np.median(v)) if v else None

def generar(src, dst, n_fotos=40, semilla=0, fotos_permitidas=None, n_col=(1, 2), n_banda=(0, 1)):
    rng = random.Random(semilla)
    src, dst = Path(src), Path(dst); (dst / 'img').mkdir(parents=True, exist_ok=True); (dst / 'mask').mkdir(exist_ok=True)
    stems = sorted(p.stem for p in (src / 'img').glob('*.jpg'))
    if fotos_permitidas is not None: stems = [s for s in stems if s in set(fotos_permitidas)]
    cols, bands, destinos = [], [], []
    for s in stems:
        im = cv2.imread(str(src / 'img' / f'{s}.jpg')); mk = cv2.imread(str(src / 'mask' / f'{s}.png'), 0)
        cols += [(s, *i) for i in instancias(im, mk, COLUMNA)]; bands += [(s, *i) for i in instancias(im, mk, BANDA)]
        if (mk == MURO).mean() > 0.15 and es_ladrillo(im, mk): destinos.append(s)
    print(f'{len(cols)} columnas y {len(bands)} bandas recortadas · {len(destinos)} fotos con muro de LADRILLO VISTO para pegar')
    hechos = []
    for i in range(n_fotos):
        s = rng.choice(destinos)
        im = cv2.imread(str(src / 'img' / f'{s}.jpg')); mk = cv2.imread(str(src / 'mask' / f'{s}.png'), 0)
        pegados = []
        for _ in range(rng.randint(*n_col)):
            ok = pegar_columna(im, mk, [(p, m) for o, p, m in cols if o != s], rng)
            if ok: pegados.append(('columna', ok))
        for _ in range(rng.randint(*n_banda)):
            ok = pegar_banda(im, mk, [(p, m) for o, p, m in bands if o != s], rng)
            if ok: pegados.append(('banda', ok))
        if not pegados: continue
        nombre = f'syn{i:04d}__{s}'
        cv2.imwrite(str(dst / 'img' / f'{nombre}.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        cv2.imwrite(str(dst / 'mask' / f'{nombre}.png'), mk)
        hechos.append((nombre, s, pegados))
    print(f'{len(hechos)} fotos sintéticas en {dst}')
    return hechos

if __name__ == '__main__':
    generar(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 40, int(sys.argv[4]) if len(sys.argv) > 4 else 0)
