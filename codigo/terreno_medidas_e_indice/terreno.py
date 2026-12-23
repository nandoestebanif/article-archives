"""Terreno y ortofoto del vuelo (GeoTIFF en UTM 18S, EPSG:32718), sin GDAL ni pyproj.

Carpeta Para_Colab/terreno/ (la arma la PC del vuelo, PARA_LAPTOP_terreno): dtm.tif, pendiente_5m.tif, suelo_medido.tif,
orto/indice.json + orto/{fila}_{col}.jpg, huellas_candidatas.geojson.  (Otra carpeta: variable de entorno SOCIS_TERRENO.)
Uso:  python terreno.py LAT LON        → imprime la pendiente alrededor del punto
Límites: DTM interpolado bajo las casas y malo en la ladera norte; GPS del celular ±5–10 m; fechas de vuelo mezcladas.
"""
import base64, json, math, os, re, sys, time
from pathlib import Path
import numpy as np, cv2, tifffile

AQUI = Path(__file__).resolve().parent
CARPETA = Path(os.environ.get('SOCIS_TERRENO') or AQUI / 'terreno')
EVALUACIONES = Path(os.environ.get('SOCIS_EVALUACIONES') or AQUI / 'evaluaciones_app')
RADIO_M = 10.0
COLORES = {'BAJA': (91, 158, 46), 'MEDIA': (0, 143, 201), 'ALTA': (69, 69, 214)}    # BGR
_cache = {}


def utm18s(lat, lon):
    """lat/lon WGS84 → (este, norte) UTM zona 18 sur. Fórmulas de Snyder (error < 1 mm en la zona)."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2)
    lam0 = math.radians(-75.0); phi = math.radians(lat); lam = math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2); T = math.tan(phi) ** 2; C = ep2 * math.cos(phi) ** 2
    A = math.cos(phi) * (lam - lam0)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * phi - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * phi)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * phi) - (35 * e2 ** 3 / 3072) * math.sin(6 * phi))
    x = k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000.0
    y = k0 * (M + N * math.tan(phi) * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24 + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720))
    return x, y + 10000000.0


def utm18s_a_latlon(x, y):
    """(este, norte) UTM 18 sur → (lat, lon) WGS84. Inversa de Snyder."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2); e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    M = (y - 10000000.0) / k0; mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    N1 = a / math.sqrt(1 - e2 * math.sin(phi1) ** 2); T1 = math.tan(phi1) ** 2; C1 = ep2 * math.cos(phi1) ** 2
    R1 = a * (1 - e2) / (1 - e2 * math.sin(phi1) ** 2) ** 1.5; D = (x - 500000.0) / (N1 * k0)
    phi = phi1 - (N1 * math.tan(phi1) / R1) * (D ** 2 / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 ** 2 - 9 * ep2) * D ** 4 / 24
                                                 + (61 + 90 * T1 + 298 * C1 + 45 * T1 ** 2 - 252 * ep2 - 3 * C1 ** 2) * D ** 6 / 720)
    lam = math.radians(-75.0) + (D - (1 + 2 * T1 + C1) * D ** 3 / 6 + (5 - 2 * C1 + 28 * T1 - 3 * C1 ** 2 + 8 * ep2 + 24 * T1 ** 2) * D ** 5 / 120) / math.cos(phi1)
    return math.degrees(phi), math.degrees(lam)


def raster(nombre):
    """(matriz float32 con NaN donde no hay dato, x0, y0 = esquina noroeste, tamaño de píxel)."""
    ruta = CARPETA / nombre
    if ruta in _cache: return _cache[ruta]
    if not ruta.exists():
        raise FileNotFoundError(f'falta {nombre} en el servidor (carpeta Para_Colab/terreno)')
    with tifffile.TiffFile(ruta) as t:
        p = t.pages[0]; tags = p.tags
        escala = tags['ModelPixelScaleTag'].value; punto = tags['ModelTiepointTag'].value
        nodata = tags.get(42113)                                       # GDAL_NODATA
        nodata = None if nodata is None else float(str(nodata.value).strip('\x00 '))
        z = p.asarray().astype(np.float32)
    if z.ndim == 3: z = z[..., 0]
    if nodata is not None: z[z == nodata] = np.nan
    z[z < -1000] = np.nan                                              # respaldo por si la etiqueta faltara
    px = float(escala[0])
    _cache[ruta] = (z, punto[3] - punto[0] * px, punto[4] + punto[1] * float(escala[1]), px)
    return _cache[ruta]


def _circulo(nombre, x, y, radio):
    """valores del ráster dentro del círculo (con sus NaN)."""
    z, x0, y0, px = raster(nombre)
    c, f = (x - x0) / px, (y0 - y) / px
    r = int(math.ceil(radio / px)) + 1
    fi, ci = int(f), int(c)
    if not (0 <= fi < z.shape[0] and 0 <= ci < z.shape[1]):
        raise ValueError('la ubicación está fuera del área del vuelo')
    f0, c0 = max(0, fi - r), max(0, ci - r)
    v = z[f0:fi + r + 1, c0:ci + r + 1]
    yy, xx = np.mgrid[f0:f0 + v.shape[0], c0:c0 + v.shape[1]]
    return v[np.hypot(xx + 0.5 - c, yy + 0.5 - f) * px <= radio]


def pendiente(lat, lon):
    x, y = utm18s(lat, lon)
    alturas = _circulo('dtm.tif', x, y, RADIO_M / 2); alturas = alturas[np.isfinite(alturas)]
    if (CARPETA / 'pendiente_5m.tif').exists():
        s = _circulo('pendiente_5m.tif', x, y, RADIO_M); base = 'pendiente a 5 m'
    else:                                                  # respaldo: gradiente del DTM remuestreado a 5 m
        z, x0, y0, px = raster('dtm.tif'); k = max(1, int(round(5 / px)))
        h, w = (z.shape[0] // k) * k, (z.shape[1] // k) * k
        g = np.nanmean(z[:h, :w].reshape(h // k, k, w // k, k), axis=(1, 3))
        gy, gx = np.gradient(g, px * k); fi, ci = int((y0 - y) / (px * k)), int((x - x0) / (px * k))
        s = (100 * np.hypot(gx, gy))[max(0, fi - 2):fi + 3, max(0, ci - 2):ci + 3]; base = 'pendiente del DTM a 5 m'
    s = s[np.isfinite(s)]
    if s.size < 4: raise ValueError('el DTM no tiene datos en ese punto')
    medido = None
    if (CARPETA / 'suelo_medido.tif').exists():
        m = _circulo('suelo_medido.tif', x, y, RADIO_M); m = m[np.isfinite(m)]
        medido = float((m == 1).mean()) if m.size else 0.0
    fuente = f'DTM del dron, {base}, mediana en {RADIO_M:.0f} m alrededor del GPS.'
    if medido is not None and medido < 0.3: fuente += ' POCO CONFIABLE: casi todo el terreno aquí es estimado (bajo casas).'
    return dict(pendiente=float(np.median(s)), pendiente_p90=float(np.percentile(s, 90)),
                desnivel=float(np.percentile(alturas, 95) - np.percentile(alturas, 5)) if alturas.size > 4 else 0.0,
                suelo_medido=medido, fuente=fuente + ' Verificar en campo.')


def consulta(lat, lon):
    """Pendiente del DTM + geología de Benson bajo el punto. Cada parte falla por separado (si falta una, llega la otra)."""
    out, fallas = {}, []
    try: out.update(pendiente(lat, lon))
    except Exception as ex: fallas.append(f'pendiente: {ex}')
    try:
        import geologia; out['geologia'] = geologia.consulta(lat, lon)
    except Exception as ex: fallas.append(f'geología: {ex}')
    if not out: raise ValueError('; '.join(fallas))
    if fallas: out['faltante'] = '; '.join(fallas)
    return out


# ---------------------------------------------------------------- ortofoto y casas
def _indice():
    f = CARPETA / 'orto' / 'indice.json'
    if not f.exists(): raise FileNotFoundError('falta la ortofoto en el servidor (Para_Colab/terreno/orto)')
    return json.loads(f.read_text(encoding='utf-8'))


def _mosaico(xmin, ymax, lado_x, lado_y, px_salida):
    """imagen BGR de la zona [xmin, xmin+lado_x] × [ymax−lado_y, ymax] a px_salida m/píxel (blanco donde no hay foto)."""
    ix = _indice(); px, T = ix['px'], ix['tesela']; k = px / px_salida
    W, H = int(round(lado_x / px_salida)), int(round(lado_y / px_salida))
    out = np.full((H, W, 3), 255, np.uint8)
    c0, c1 = int((xmin - ix['x0']) / (T * px)), int((xmin + lado_x - ix['x0']) / (T * px))
    f0, f1 = int((ix['y0'] - ymax) / (T * px)), int((ix['y0'] - (ymax - lado_y)) / (T * px))
    for f in range(max(0, f0), f1 + 1):
        for c in range(max(0, c0), c1 + 1):
            p = CARPETA / 'orto' / f'{f}_{c}.jpg'
            if not p.exists(): continue
            t = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
            # posición de la tesela en la salida
            ox = (ix['x0'] + c * T * px - xmin) / px_salida; oy = (ymax - (ix['y0'] - f * T * px)) / px_salida
            M = np.float32([[k, 0, ox], [0, k, oy]])
            cv2.warpAffine(t, M, (W, H), dst=out, flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_TRANSPARENT)
    return out


def huellas():
    f = CARPETA / 'huellas_candidatas.geojson'
    corr = CARPETA / 'huellas_corregidas.geojson'
    if corr.exists(): f = corr                                  # las corregidas a mano mandan sobre las del modelo
    if (f, f.stat().st_mtime if f.exists() else 0) not in _cache:
        _cache.clear()
        out = []
        if f.exists():
            for ft in json.loads(f.read_text(encoding='utf-8'))['features']:
                g = ft['geometry']; polis = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
                anillo = max((p[0] for p in polis), key=len)                    # contorno exterior
                out.append((np.array([q[:2] for q in anillo], np.float64), ft.get('properties', {})))
        _cache[(f, f.stat().st_mtime if f.exists() else 0)] = out
    return _cache[(f, f.stat().st_mtime if f.exists() else 0)]


def _jpeg(img, q=82):
    return base64.b64encode(cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])[1]).decode()


def recorte(lat, lon, lado_m=50.0):
    """Recorte de ortofoto centrado en el GPS + contornos de las casas que caen dentro."""
    x, y = utm18s(lat, lon); lado_m = float(min(120, max(20, lado_m))); px = max(lado_m / 1000, _indice()['px'])
    xmin, ymax = x - lado_m / 2, y + lado_m / 2
    img = _mosaico(xmin, ymax, lado_m, lado_m, px)
    if (img == 255).all(): raise ValueError('la ubicación está fuera de la ortofoto')
    casas = []
    for xy, pr in huellas():
        if xy[:, 0].max() < xmin or xy[:, 0].min() > xmin + lado_m or xy[:, 1].min() > ymax or xy[:, 1].max() < ymax - lado_m: continue
        (_, _), (a, b), _ = cv2.minAreaRect((xy - xy[0]).astype(np.float32))
        casas.append(dict(id=pr.get('id'), puntos=[[round(float(p - xmin), 2), round(float(ymax - q), 2)] for p, q in xy],   # metros desde la esquina NO
                          area_m2=pr.get('area_m2'), perimetro_m=pr.get('perimetro_m'), pisos=pr.get('pisos_estimados'),
                          lado_menor=round(float(min(a, b)), 2), lado_mayor=round(float(max(a, b)), 2),
                          incierto=bool(pr.get('incierto')), motivo=pr.get('motivo') or ''))
    return dict(imagen=_jpeg(img), m_px=px, lado_m=lado_m, x0=xmin, y0=ymax, centro=[lado_m / 2, lado_m / 2], casas=casas,
                fecha=_indice().get('fecha', ''))


def zona():
    """Vista de TODA la zona del vuelo con los contornos de las casas (huellas del modelo), para elegir la casa sin GPS.
    Cada casa trae su centro en lat/lon; los puntos van en píxeles de la imagen. Se calcula una vez."""
    if 'zona' in _cache: return _cache['zona']
    hs = huellas()
    if not hs: raise FileNotFoundError('faltan las huellas de casas en el servidor (huellas_candidatas.geojson)')
    todo = np.vstack([h[0] for h in hs]); pad = 15.0
    xmin, xmax = todo[:, 0].min() - pad, todo[:, 0].max() + pad; ymin, ymax = todo[:, 1].min() - pad, todo[:, 1].max() + pad
    lx, ly = xmax - xmin, ymax - ymin; px = max(max(lx, ly) / 1800.0, _indice()['px'], 0.25)
    img = _mosaico(xmin, ymax, lx, ly, px)
    casas = []
    for i, (xy, pr) in enumerate(hs):
        x1, y1 = xy[:, 0], xy[:, 1]; x2, y2 = np.roll(x1, -1), np.roll(y1, -1); cr = x1 * y2 - x2 * y1; A = cr.sum() / 2          # centroide del polígono (fórmula del área)
        cx, cy = (((x1 + x2) * cr).sum() / (6 * A), ((y1 + y2) * cr).sum() / (6 * A)) if abs(A) > 1e-6 else (x1.mean(), y1.mean())
        lat, lon = utm18s_a_latlon(cx, cy)
        casas.append(dict(id=pr.get('id', i), puntos=[[round(float((p - xmin) / px), 1), round(float((ymax - q) / px), 1)] for p, q in xy],
                          lat=lat, lon=lon, area_m2=pr.get('area_m2'), pisos=pr.get('pisos_estimados'), incierto=bool(pr.get('incierto'))))
    capas = {}
    try:
        import geologia; capas = geologia.capas_pixel(xmin, ymax, px, img.shape[1], img.shape[0])
    except Exception as ex: print('capas de Benson no disponibles:', ex, flush=True)
    _cache['zona'] = dict(imagen=_jpeg(img, 78), ancho=img.shape[1], alto=img.shape[0], m_px=px, casas=casas, fecha=_indice().get('fecha', ''),
                          marco=dict(x0=xmin, y0=ymax, m_px=px), capas=capas, corregidas=(CARPETA / 'huellas_corregidas.geojson').exists())
    return _cache['zona']


def guardar_huellas(d, usuario=''):
    """Guarda las casas corregidas a mano (puntos en píxeles de la vista de la zona + marco) como huellas_corregidas.geojson.
    Respalda la versión anterior en huellas_corregidas_antes/. La app y /v1/zona usan desde ya las corregidas."""
    mk = d['marco']; x0, y0, pxm = float(mk['x0']), float(mk['y0']), float(mk['m_px'])
    cas = d['casas']
    if not 0 < len(cas) <= 3000: raise ValueError('cantidad de casas no válida')
    feats = []
    for i, c in enumerate(cas):
        pts = c['puntos']
        if len(pts) < 3 or len(pts) > 400: continue
        ring = [[x0 + float(px_) * pxm, y0 - float(py_) * pxm] for px_, py_ in pts]; ring.append(ring[0])
        a = np.array(ring); area = abs(float(np.dot(a[:-1, 0], a[1:, 1]) - np.dot(a[1:, 0], a[:-1, 1]))) / 2
        if area < 4: continue
        per = float(np.hypot(*np.diff(a, axis=0).T).sum())
        feats.append(dict(type='Feature', properties=dict(id=c.get('id', i + 1), area_m2=round(area, 1), perimetro_m=round(per, 1), pisos_estimados=c.get('pisos'),
                                                            incierto=bool(c.get('incierto')), editado=bool(c.get('editado')), nota=str(c.get('nota', ''))[:120]),
                          geometry=dict(type='Polygon', coordinates=[ring])))
    if not feats: raise ValueError('no quedó ninguna casa válida')
    destino = CARPETA / 'huellas_corregidas.geojson'
    if destino.exists():
        ant = CARPETA / 'huellas_corregidas_antes'; ant.mkdir(exist_ok=True); destino.replace(ant / f'huellas_{time.strftime("%Y%m%d_%H%M%S")}.geojson')
    destino.write_text(json.dumps(dict(type='FeatureCollection', features=feats, nota=f'corregidas a mano por {usuario} el {time.strftime("%Y-%m-%d %H:%M")}'), ensure_ascii=False), encoding='utf-8')
    _cache.clear()
    return dict(ok=True, casas=len(feats))


# ---------------------------------------------------------------- mapa de calor
def guardar_evaluacion(d, usuario=''):
    """d: {id, categoria, salida, ivn_min, ivn_max, poligono: [[x,y] UTM], lat, lon, vivienda: {...}}. Una vivienda = un archivo (se reemplaza).
    17-dic: ya NO se rechaza una casa sin ubicación o fuera de la ortofoto (se perdieron 3 en campo): se guarda igual
    con en_mapa=False y el mapa de calor la salta. La vivienda completa (respuestas, ficha) va aparte en evaluaciones_app/completas."""
    nombre = re.sub(r'[^A-Za-z0-9_-]', '', str(d.get('id', '')))[:80]
    if not nombre: raise ValueError('falta el identificador de la vivienda')
    pol = d.get('poligono') or []
    if not pol and d.get('lat') is not None: pol = [list(utm18s(float(d['lat']), float(d['lon'])))]
    motivo = ''
    if not pol or any(len(p) != 2 for p in pol) or len(pol) > 500: pol, motivo = [], 'sin ubicación'
    else:
        # solo puntos dentro de la ortofoto van al mapa: una coordenada disparatada colgaría el mapa para todos
        try:
            ix = _indice(); lx, ly = ix['cols'] * ix['tesela'] * ix['px'], ix['filas'] * ix['tesela'] * ix['px']
            if not all(ix['x0'] <= float(a) <= ix['x0'] + lx and ix['y0'] - ly <= float(b) <= ix['y0'] for a, b in pol): motivo = 'fuera de la ortofoto'
        except Exception: motivo = 'sin ortofoto en el servidor'
    EVALUACIONES.mkdir(exist_ok=True)
    previo = EVALUACIONES / f'{nombre}.json'      # 18-dic: un reenvío no borra lo que decidió el administrador (prueba / real)
    marca = json.loads(previo.read_text(encoding='utf-8')).get('prueba') if previo.exists() else None
    if marca is None and isinstance(d.get('prueba'), bool): marca = d['prueba']     # el inspector la marcó como práctica en la app
    reg = dict(id=nombre, prueba=marca, categoria=str(d.get('categoria', ''))[:40], salida=str(d.get('salida', ''))[:80],
               ivn_min=float(d.get('ivn_min') or 0), ivn_max=float(d.get('ivn_max') or 0),
               poligono=[[float(a), float(b)] for a, b in pol], en_mapa=not motivo, motivo=motivo,
               lat=d.get('lat'), lon=d.get('lon'), usuario=str(usuario or '')[:40], fecha=time.strftime('%Y-%m-%d %H:%M:%S'))
    (EVALUACIONES / f'{nombre}.json').write_text(json.dumps(reg, ensure_ascii=False), encoding='utf-8')
    if isinstance(d.get('vivienda'), dict):
        comp = EVALUACIONES / 'completas'; comp.mkdir(exist_ok=True)
        (comp / f'{nombre}.json').write_text(json.dumps(dict(usuario=reg['usuario'], recibida=reg['fecha'], vivienda=d['vivienda']), ensure_ascii=False), encoding='utf-8')
    return dict(ok=True, en_mapa=not motivo, motivo=motivo, guardadas=len(list(EVALUACIONES.glob('*.json'))))


# ---------------------------------------------------------------- 18-dic: vista del administrador (evaluaciones de todos; prueba o real)
def _es_ensayo(r):
    """indicio de prueba: índice sin datos (rango casi completo). Solo sugiere; decide el administrador."""
    return (float(r.get('ivn_min') or 0) <= 5 and float(r.get('ivn_max') or 0) >= 99)

def lista_evaluaciones():
    """todas las evaluaciones, más nuevas primero, con lo mínimo para elegir: id, clase, índice, inspector, dirección, prueba"""
    if not EVALUACIONES.exists(): return dict(evaluaciones=[])
    out = []
    for f in EVALUACIONES.glob('*.json'):
        try: r = json.loads(f.read_text(encoding='utf-8'))
        except Exception: continue
        comp = EVALUACIONES / 'completas' / f.name; viv = {}
        if comp.exists():
            try: c = json.loads(comp.read_text(encoding='utf-8')); viv = c.get('vivienda') or {}
            except Exception: pass
        resp = viv.get('respuestas') or {}
        out.append(dict(id=r.get('id', f.stem), categoria=r.get('categoria', ''), ivn_min=r.get('ivn_min'), ivn_max=r.get('ivn_max'),
                        usuario=r.get('usuario', ''), fecha=r.get('fecha', ''), en_mapa=r.get('en_mapa', True), motivo=r.get('motivo', ''),
                        direccion=str(viv.get('nombre') or resp.get('A2') or '')[:80], completa=bool(viv),
                        prueba=r.get('prueba'), sugerida_prueba=_es_ensayo(r), lat=r.get('lat'), lon=r.get('lon')))
    out.sort(key=lambda x: x['fecha'] or '', reverse=True)
    return dict(evaluaciones=out, reales=sum(1 for x in out if x['prueba'] is False),
                pruebas=sum(1 for x in out if x['prueba'] is True), sin_decidir=sum(1 for x in out if x['prueba'] is None))

def evaluacion_completa(idv):
    nombre = re.sub(r'[^A-Za-z0-9_-]', '', str(idv))[:80]
    comp = EVALUACIONES / 'completas' / f'{nombre}.json'
    if not comp.exists(): raise FileNotFoundError('esa evaluación llegó sin la ficha completa (app antigua o servidor sin el arreglo del 17-dic)')
    return json.loads(comp.read_text(encoding='utf-8'))

def marcar_prueba(idv, prueba, quien=''):
    """el administrador decide si fue prueba (no va al mapa ni al artículo) o evaluación real; se puede cambiar después"""
    nombre = re.sub(r'[^A-Za-z0-9_-]', '', str(idv))[:80]; f = EVALUACIONES / f'{nombre}.json'
    if not f.exists(): raise FileNotFoundError('no existe esa evaluación')
    r = json.loads(f.read_text(encoding='utf-8'))
    r['prueba'] = None if prueba is None else bool(prueba); r['prueba_marcada_por'] = str(quien or '')[:40]
    r['prueba_fecha'] = time.strftime('%Y-%m-%d %H:%M:%S')
    f.write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
    return dict(ok=True, id=nombre, prueba=r['prueba'])


def mapa():
    """Ortofoto de las casas evaluadas, pintadas por categoría (gris = sin categoría)."""
    regs = [json.loads(f.read_text(encoding='utf-8')) for f in sorted(EVALUACIONES.glob('*.json'))] if EVALUACIONES.exists() else []
    regs = [r for r in regs if r.get('en_mapa', True) and r.get('poligono') and r.get('prueba') is not True]   # 18-dic: las pruebas no se pintan      # 17-dic: las de fuera de la ortofoto se guardan pero no se pintan
    if not regs: raise ValueError('todavía no hay viviendas enviadas al mapa')
    todo = np.array([p for r in regs for p in r['poligono']])
    lado = float(max(60, np.ptp(todo[:, 0]) + 30, np.ptp(todo[:, 1]) + 30))
    cx, cy = (todo.min(0) + todo.max(0)) / 2; px = lado / 1400
    xmin, ymax = cx - lado / 2, cy + lado / 2
    img = _mosaico(xmin, ymax, lado, lado, px); capa = img.copy(); bordes = []
    for r in regs:
        pts = np.array([[(x - xmin) / px, (ymax - y) / px] for x, y in r['poligono']], np.int32)
        color = COLORES.get(r['categoria'], (150, 150, 150))
        if len(pts) >= 3: cv2.fillPoly(capa, [pts], color); bordes.append((pts, color))
        else: cv2.circle(capa, tuple(int(v) for v in pts[0]), max(8, int(2.5 / px)), color, -1)
    img = cv2.addWeighted(img, 0.4, capa, 0.6, 0)
    for pts, color in bordes: cv2.polylines(img, [pts], True, color, 3)
    conteo = {k: sum(r['categoria'] == k for r in regs) for k in COLORES}
    return dict(imagen=_jpeg(img), viviendas=len(regs), conteo=conteo, sin_categoria=len(regs) - sum(conteo.values()))


if __name__ == '__main__':
    print(pendiente(float(sys.argv[1]), float(sys.argv[2])))
