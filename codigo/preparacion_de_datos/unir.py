"""Une de 2 a 10 fotos de una misma fachada (tomadas en partes, con un tercio en común) en una sola imagen.
Usa el unidor de OpenCV en modo «planos» (SCANS: la fachada es casi un plano) y, si falla, el de panorámicas.
Pedido de la app: POST /v1/unir con JSON {"fotos": ["<jpeg en base64>", ...]}  →  {"imagen": "<jpeg base64>", "ancho", "alto", "modo"}.
16-dic: para fachadas que no entran en una sola foto (calles angostas de ladera).
18-dic: hasta 10 fotos (casas largas); con muchas fotos cada parte se achica para que no tarde ni se quede sin memoria,
y la respuesta dice cuáles entraron (indices) para avisar al inspector de las que no encajaron."""
import base64
import cv2
import numpy as np
cv2.ocl.setUseOpenCL(False)   # 18-dic: con OpenCL la panorámica pedía mapas gigantes y CERRABA el proceso (tumbaría el servidor)

LADO_MAX = 2400          # cada parte se reduce a este lado mayor antes de unir (rápido y suficiente para el análisis)
MAX_FOTOS = 10
PIX_TOTAL = 24e6         # con muchas fotos: tope de píxeles sumando todas las partes
NEGRO_MAX = 0.35         # más de un tercio de negro alrededor = la unión salió torcida (se descarta)


def _leer(b64, lado=LADO_MAX):
    im = cv2.imdecode(np.frombuffer(base64.b64decode(b64), np.uint8), cv2.IMREAD_COLOR)
    if im is None: raise ValueError('una de las fotos no se pudo leer')
    e = lado / max(im.shape[:2])
    return cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else im


def _recortar_bordes(im):
    """Quita el negro de alrededor. Si recortar a un rectángulo lleno perdería mucha fachada (fotos en «L»),
    se deja el contorno con algo de negro: mejor negro en las esquinas que perder un piso."""
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    _, m = cv2.threshold(g, 1, 255, cv2.THRESH_BINARY)
    m = cv2.erode(m, np.ones((5, 5), np.uint8))
    ys, xs = np.where(m > 0)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    caja = im[y0:y1, x0:x1]; mc = m[y0:y1, x0:x1]
    filas = np.where(mc.mean(1) > 0.97 * 255)[0]; cols = np.where(mc.mean(0) > 0.97 * 255)[0]
    if len(filas) and len(cols):
        r = caja[filas[0]:filas[-1] + 1, cols[0]:cols[-1] + 1]
        if r.shape[0] * r.shape[1] >= 0.8 * (mc > 0).sum(): return r
    return caja


def _cubierto(pano):
    return int((cv2.cvtColor(pano, cv2.COLOR_BGR2GRAY) > 1).sum())


def unir(fotos_b64):
    if not 2 <= len(fotos_b64) <= MAX_FOTOS: raise ValueError(f'mande de 2 a {MAX_FOTOS} fotos')
    lado = LADO_MAX if len(fotos_b64) <= 4 else int(max(1200, min(LADO_MAX, (PIX_TOTAL / len(fotos_b64) / 0.5625) ** 0.5)))
    ims = [_leer(f, lado) for f in fotos_b64]
    # el unidor descarta EN SILENCIO las fotos que no encajan: se prueban modos y tolerancias y se queda
    # el resultado que use MÁS fotos y, a igualdad, el que muestre más fachada
    mejor = None
    for modo, nombre in ((cv2.Stitcher_SCANS, 'planos'), (cv2.Stitcher_PANORAMA, 'panorámica')):
        if mejor is not None and mejor[3][0]: break      # «planos» ya unió la mayoría: no se prueba la panorámica (lenta y curva)
        for umbral in (1.0, 0.6, 0.3):
            st = cv2.Stitcher_create(modo); st.setPanoConfidenceThresh(umbral)
            try: estado, pano = st.stitch(ims)
            except cv2.error: continue
            if estado != cv2.Stitcher_OK or pano is None: continue
            usadas = len(st.component())
            negro = 1 - _cubierto(pano) / (pano.shape[0] * pano.shape[1])
            if negro > NEGRO_MAX: continue          # 18-dic: unión deformada (fotos tomadas caminando, de cerca y de lejos mezcladas)
            # 18-dic: «planos» primero si entra la mayoría de las fotos (la panorámica curva la pared cuando se tomaron caminando);
            # luego cuántas fotos entraron y luego la menos deformada
            clave = (nombre == 'planos' and usadas >= max(2, 0.6 * len(ims)), usadas, -round(negro, 2))
            if mejor is None or clave > mejor[3]: mejor = (usadas, pano, nombre, clave, [int(i) for i in st.component()])
            if usadas == len(ims): break
    if mejor is None or mejor[0] < 2:
        raise ValueError('no se pudieron unir sin deformar: use fotos tomadas a la misma distancia de la pared, de frente, con un tercio en común entre vecinas, y deje fuera los acercamientos')
    usadas, pano, nombre, _, indices = mejor
    pano = _recortar_bordes(pano)
    ok, jpg = cv2.imencode('.jpg', pano, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dict(imagen=base64.b64encode(jpg.tobytes()).decode(), ancho=int(pano.shape[1]), alto=int(pano.shape[0]), modo=nombre,
                usadas=usadas, total=len(ims), indices=indices, faltan=[i for i in range(len(ims)) if i not in indices])

if __name__ == '__main__':          # prueba: python unir.py foto.jpg  (la parte en 2 con un tercio en común y la vuelve a unir)
    import sys
    im = cv2.imread(sys.argv[1]); h, w = im.shape[:2]
    a, b = im[:, : int(w * 0.62)], im[:, int(w * 0.38):]
    # la segunda con una leve inclinación, como si se hubiera girado el celular
    M = cv2.getRotationMatrix2D((b.shape[1] / 2, b.shape[0] / 2), 2.0, 1.0); b = cv2.warpAffine(b, M, (b.shape[1], b.shape[0]))
    f = [base64.b64encode(cv2.imencode('.jpg', x)[1].tobytes()).decode() for x in (a, b)]
    r = unir(f); print('unida:', r['ancho'], 'x', r['alto'], 'modo', r['modo'], '(original', w, 'x', h, ')')
    cv2.imwrite(sys.argv[2] if len(sys.argv) > 2 else 'unida_prueba.jpg', cv2.imdecode(np.frombuffer(base64.b64decode(r['imagen']), np.uint8), 1))
