"""Geología bajo un punto GPS, desde los shapefiles de Benson (G-01 unidades geológicas, U-01 área de estudio; UTM 18S).
Solo SUGIERE: la geología es INGEMMET 1:50 000 y el GPS del celular tiene ±5–10 m, así que el inspector confirma.
Sin librerías de SIG: lee .shp (polígonos) y .dbf a mano. Archivos en Para_Colab/terreno/geologia/ (o SOCIS_TERRENO/geologia)."""
import os, struct
from pathlib import Path
import numpy as np

CARPETA = Path(os.environ.get('SOCIS_TERRENO') or Path(__file__).resolve().parent / 'terreno') / 'geologia'
AVISO_M = 15.0          # a menos de esta distancia de un contacto entre unidades se avisa
# símbolo INGEMMET → (terreno de P4, suelo de la junta sísmica, nombre corto)
CLASE = {'Kis-qui3': ('Roca', 'Roca o grava densa', 'roca volcánica (Grupo Casma: andesita, brechas)'),
         'Ks-sr1-tn,di': ('Roca', 'Roca o grava densa', 'roca intrusiva (tonalita, diorita)'),
         'Qh-al': ('Suelo', 'Suelo intermedio', 'depósito aluvial (grava y arena)'),
         'Q-fl': ('Suelo', 'Suelo intermedio', 'depósito fluvial (cantos y arena)')}
_c = {}


def _poligonos(ruta, tipo=5):
    sh = Path(ruta).read_bytes(); o = 100; out = []
    while o < len(sh):
        ln = struct.unpack('>i', sh[o + 4:o + 8])[0] * 2; rec = sh[o + 8:o + 8 + ln]; o += 8 + ln
        if struct.unpack('<i', rec[:4])[0] != tipo: out.append([]); continue
        npart, npts = struct.unpack('<ii', rec[36:44]); parts = struct.unpack(f'<{npart}i', rec[44:44 + 4 * npart]) + (npts,)
        pts = np.frombuffer(rec[44 + 4 * npart:44 + 4 * npart + 16 * npts], '<f8').reshape(-1, 2)
        out.append([pts[parts[i]:parts[i + 1]] for i in range(npart)])
    return out


def _dbf(ruta):
    f = Path(ruta).read_bytes(); n, hl, rl = struct.unpack('<xxxxIHH', f[:12]); campos, o = [], 32
    while f[o] != 0x0D: campos.append((f[o:o + 11].split(b'\0')[0].decode(), f[o + 16])); o += 32
    filas = []
    for i in range(n):
        r = f[hl + i * rl + 1:hl + (i + 1) * rl]; p = 0; fila = {}
        for nom, ln in campos: fila[nom] = r[p:p + ln].decode('utf-8', 'ignore').strip(); p += ln
        filas.append(fila)
    return filas


def _dentro(anillos, x, y):
    ins = False
    for a in anillos:                                   # xor entre anillos: los huecos restan
        r = False
        for i in range(len(a) - 1):
            (x1, y1), (x2, y2) = a[i], a[i + 1]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: r = not r
        ins ^= r
    return ins


def _dist_borde(anillos, x, y):
    d = 1e18
    for a in anillos:
        p, q = a[:-1], a[1:]; v = q - p; w = np.array([x, y]) - p
        t = np.clip((w * v).sum(1) / np.maximum((v * v).sum(1), 1e-12), 0, 1)
        d = min(d, float(np.hypot(*(w - v * t[:, None]).T).min()))
    return d


def _cargar():
    if not _c:
        if not (CARPETA / 'G-01.shp').exists(): raise FileNotFoundError('no están los shapefiles de geología')
        _c['g'] = list(zip(_poligonos(CARPETA / 'G-01.shp'), _dbf(CARPETA / 'G-01.dbf')))
        _c['u'] = _poligonos(CARPETA / 'U-01.shp')[0] if (CARPETA / 'U-01.shp').exists() else None
    return _c


def en_utm(x, y):
    c = _cargar(); area = c['u']
    dentro_area = _dentro(area, x, y) if area is not None else None
    for anillos, fila in c['g']:
        if anillos and _dentro(anillos, x, y):
            sim = fila.get('SIMBOLO', ''); terr, suelo, corto = CLASE.get(sim, (None, None, fila.get('UNIDAD', '')))
            d = _dist_borde(anillos, x, y)
            if terr is None: return dict(unidad=fila.get('UNIDAD', ''), simbolo=sim, dentro_area=dentro_area, texto='Unidad geológica sin clasificar: ' + fila.get('UNIDAD', ''))
            txt = f'El mapa geológico (INGEMMET 1:50 000) indica {corto}: sugiere «{terr}». Confirme con lo que ve en la casa.'
            if d < AVISO_M: txt += f' Ojo: el punto está a {d:.0f} m de un cambio de unidad geológica; el GPS puede estar en la otra.'
            if dentro_area is False: txt += ' El punto está fuera del área de estudio.'
            return dict(unidad=fila.get('UNIDAD', ''), litologia=fila.get('LITOLOGIA', ''), simbolo=sim, terreno=terr, suelo=suelo,
                        distancia_contacto_m=round(d, 1), dentro_area=dentro_area, texto=txt)
    return dict(dentro_area=dentro_area, texto='El punto no cae en ninguna unidad del mapa geológico de Benson (fuera de la zona cubierta).')


def _simple(pts, eps=0.8):
    import cv2
    a = cv2.approxPolyDP(np.array(pts, np.float32).reshape(-1, 1, 2), eps, False).reshape(-1, 2)
    return [[round(float(x), 1), round(float(y), 1)] for x, y in a]


def capas_pixel(xmin, ymax, px, ancho, alto):
    """Capas de Benson convertidas a píxeles de la vista de la zona: geología (G-01), hidrogeología (H-01), curvas de nivel a 1 m (T-01) y área de estudio (U-01).
    Fuente: Ing. Benson Canchaco Huahualuque (14-dic-2026); geología INGEMMET 1:50 000. Cada capa falla por separado si falta su archivo."""
    conv = lambda a: [((float(x) - xmin) / px, (ymax - float(y)) / px) for x, y in a]
    out = {}
    def poli(archivo, clave_color, campos):
        if not (CARPETA / (archivo + '.shp')).exists(): return None
        return [dict(**{c: fila.get(c, '') for c in campos}, color=fila.get(clave_color, '#999999'),
                     poligonos=[_simple(conv(a)) for a in anillos if len(a) > 3]) for anillos, fila in zip(_poligonos(CARPETA / (archivo + '.shp')), _dbf(CARPETA / (archivo + '.dbf')))]
    g = poli('G-01', 'COLOR', ['SIMBOLO', 'UNIDAD', 'LITOLOGIA'])
    if g: out['geologia'] = g
    h = poli('H-01', 'RGB', ['UH', 'PERM_EST', 'LITO'])
    if h: out['hidrogeologia'] = h
    if (CARPETA / 'U-01.shp').exists():
        out['area'] = [_simple(conv(a)) for an in _poligonos(CARPETA / 'U-01.shp') for a in an if len(a) > 3]
    if (CARPETA / 'T-01.shp').exists():
        cur = []
        for partes, fila in zip(_poligonos(CARPETA / 'T-01.shp', tipo=3), _dbf(CARPETA / 'T-01.dbf')):
            for a in partes:
                p = conv(a)
                if not any(-5 <= x <= ancho + 5 and -5 <= y <= alto + 5 for x, y in p): continue
                cur.append(dict(cota=fila.get('cota', ''), tipo=fila.get('tipo', ''), puntos=_simple(p, 1.6)))
        out['curvas'] = cur
    return out


def consulta(lat, lon):
    from terreno import utm18s
    x, y = utm18s(lat, lon); return en_utm(x, y)


if __name__ == '__main__':
    import sys; print(consulta(float(sys.argv[1]), float(sys.argv[2])))
