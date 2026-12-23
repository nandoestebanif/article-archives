"""Une 2 o 3 fotos de una misma fachada (tomadas en partes, con un tercio en común) en una sola imagen.
Usa el unidor de OpenCV en modo «planos» (SCANS) y, si falla, el de panorámicas. POST /v1/unir {"fotos":[b64...]} -> {"imagen": b64, "ancho", "alto", "modo"}."""
import base64
import cv2
import numpy as np

LADO_MAX = 2400


def _leer(b64):
    im = cv2.imdecode(np.frombuffer(base64.b64decode(b64), np.uint8), cv2.IMREAD_COLOR)
    if im is None: raise ValueError('una de las fotos no se pudo leer')
    e = LADO_MAX / max(im.shape[:2])
    return cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else im


def _recortar_bordes(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    _, m = cv2.threshold(g, 1, 255, cv2.THRESH_BINARY)
    m = cv2.erode(m, np.ones((5, 5), np.uint8))
    filas = np.where(m.mean(1) > 0.97 * 255)[0]; cols = np.where(m.mean(0) > 0.97 * 255)[0]
    if len(filas) > 0.5 * im.shape[0] and len(cols) > 0.5 * im.shape[1]:
        return im[filas[0]:filas[-1] + 1, cols[0]:cols[-1] + 1]
    ys, xs = np.where(m > 0)
    return im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def unir(fotos_b64):
    if not 2 <= len(fotos_b64) <= 4: raise ValueError('mande de 2 a 4 fotos')
    ims = [_leer(f) for f in fotos_b64]
    for modo, nombre in ((cv2.Stitcher_SCANS, 'planos'), (cv2.Stitcher_PANORAMA, 'panorámica')):
        st = cv2.Stitcher_create(modo)
        estado, pano = st.stitch(ims)
        if estado == cv2.Stitcher_OK and pano is not None:
            pano = _recortar_bordes(pano)
            ok, jpg = cv2.imencode('.jpg', pano, [cv2.IMWRITE_JPEG_QUALITY, 92])
            return dict(imagen=base64.b64encode(jpg.tobytes()).decode(), ancho=int(pano.shape[1]), alto=int(pano.shape[0]), modo=nombre)
    raise ValueError('no se pudieron unir: tome las partes con un tercio de la fachada en común, desde el mismo lugar y sin moverse mucho')


if __name__ == '__main__':
    import sys
    im = cv2.imread(sys.argv[1]); h, w = im.shape[:2]
    a, b = im[:, : int(w * 0.62)], im[:, int(w * 0.38):]
    M = cv2.getRotationMatrix2D((b.shape[1] / 2, b.shape[0] / 2), 2.0, 1.0); b = cv2.warpAffine(b, M, (b.shape[1], b.shape[0]))
    f = [base64.b64encode(cv2.imencode('.jpg', x)[1].tobytes()).decode() for x in (a, b)]
    r = unir(f); print('unida:', r['ancho'], 'x', r['alto'], 'modo', r['modo'], '(original', w, 'x', h, ')')
    cv2.imwrite(sys.argv[2] if len(sys.argv) > 2 else 'unida_prueba.jpg', cv2.imdecode(np.frombuffer(base64.b64decode(r['imagen']), np.uint8), 1))
