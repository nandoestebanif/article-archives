"""Ingreso ordenado de fotos nuevas (OneDrive / WhatsApp / celular / dron). COPIA, nunca mueve ni borra.

Uso:  python ingresar_fotos.py "<carpeta o .zip de origen>" [--salida Data/Campo_nuevas]

Qué hace:
1. Recorre el origen (si es .zip lo lee sin descomprimirlo en otro lado).
2. Clasifica cada foto por su metadato:
     dron/          DJI_*  (trae distancia del láser y GPS)
     celular/       fotos originales del celular (>= 3000 px, con EXIF de cámara)
     whatsapp/      IMG-*-WA*  o fotos reducidas (< 2000 px): NO sirven para medir, sí para ver
     otros/         lo que no se reconoce
   y dentro de cada una, una carpeta por día de toma (AAAA-MM-DD).
3. Si un archivo con el mismo contenido ya está en Data/ (mismo hash), no lo copia otra vez.
4. Escribe indice.csv: archivo, origen, tipo, fecha y hora, cámara, ancho x alto, GPS, zoom digital,
   distancia del láser (dron) y si sirve para medir (resolución original).
"""
import sys, csv, hashlib, zipfile, io, re, shutil, argparse
from pathlib import Path
from datetime import datetime
from PIL import Image, ExifTags

RAIZ = Path(__file__).resolve().parents[1]
EXT = {'.jpg', '.jpeg', '.png', '.heic', '.dng'}

def exif(img):
    try:
        e = img.getexif(); d = {ExifTags.TAGS.get(k, k): v for k, v in e.items()}
        d.update({ExifTags.TAGS.get(k, k): v for k, v in e.get_ifd(0x8769).items()})
        gps = e.get_ifd(0x8825)
        if gps and 2 in gps and 4 in gps:
            f = lambda t: float(t[0]) + float(t[1]) / 60 + float(t[2]) / 3600
            d['lat'] = f(gps[2]) * (-1 if gps.get(1) == 'S' else 1); d['lon'] = f(gps[4]) * (-1 if gps.get(3) == 'W' else 1)
        return d
    except Exception:
        return {}

def clasificar(nombre, w, h, d):
    n = Path(nombre).name
    if n.upper().startswith('DJI_'): return 'dron'
    if re.search(r'-WA\d+', n, re.I) or max(w, h) < 2000: return 'whatsapp'
    if max(w, h) >= 3000 and (d.get('Model') or d.get('Make')): return 'celular'
    return 'otros'

def fecha(nombre, d):
    for k in ('DateTimeOriginal', 'DateTime'):
        if d.get(k):
            try: return datetime.strptime(str(d[k])[:19], '%Y:%m:%d %H:%M:%S')
            except ValueError: pass
    m = re.search(r'(20\d{6})[_-]?(\d{6})?', Path(nombre).name)
    if m: return datetime.strptime(m.group(1) + (m.group(2) or '000000'), '%Y%m%d%H%M%S')
    return None

def archivos(origen):
    if origen.suffix.lower() == '.zip':
        with zipfile.ZipFile(origen) as z:
            for i in z.infolist():
                if not i.is_dir() and Path(i.filename).suffix.lower() in EXT: yield i.filename, z.read(i)
    else:
        for p in sorted(origen.rglob('*')):
            if p.is_file() and p.suffix.lower() in EXT and not ({'resultados', 'figuras', 'auto'} & set(p.parts)):   # salidas nuestras, no fotos
                yield str(p.relative_to(origen)), p.read_bytes()

def hashes_existentes():
    vistos = set()
    for p in (RAIZ / 'Data').rglob('*'):
        if p.is_file() and p.suffix.lower() in EXT and p.stat().st_size > 50_000:
            vistos.add(hashlib.md5(p.read_bytes()).hexdigest())
    return vistos

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('origen'); ap.add_argument('--salida', default=str(RAIZ / 'Data' / 'Campo_nuevas'))
    a = ap.parse_args(); origen, salida = Path(a.origen), Path(a.salida); salida.mkdir(parents=True, exist_ok=True)
    print('revisando fotos que ya están en Data/ …'); ya = hashes_existentes()
    filas, n_dup = [], 0
    for nombre, datos in archivos(origen):
        hsh = hashlib.md5(datos).hexdigest()
        if hsh in ya: n_dup += 1; continue
        ya.add(hsh)
        try: img = Image.open(io.BytesIO(datos)); w, h = img.size; d = exif(img)
        except Exception: w = h = 0; d = {}
        tipo = clasificar(nombre, w, h, d); f = fecha(nombre, d)
        dest = salida / tipo / (f.strftime('%Y-%m-%d') if f else 'sin_fecha') / Path(nombre).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists(): dest.write_bytes(datos)
        filas.append(dict(archivo=str(dest.relative_to(RAIZ)), origen=nombre, tipo=tipo, fecha=f.isoformat(sep=' ') if f else '',
                          camara=f"{d.get('Make', '')} {d.get('Model', '')}".strip(), ancho=w, alto=h,
                          lat=d.get('lat', ''), lon=d.get('lon', ''), zoom_digital=d.get('DigitalZoomRatio', ''),
                          sirve_para_medir='sí' if tipo in ('celular', 'dron') else 'no (reducida)',
                          registro_app=str(d.get('ImageDescription', '')) if str(d.get('ImageDescription', '')).startswith('SOCIS') else ''))   # inclinación, giro, nitidez, pared, wincha
    idx = salida / 'indice.csv'; nuevo = not idx.exists()
    with open(idx, 'a', newline='', encoding='utf-8-sig') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(filas[0].keys()) if filas else ['archivo'])
        if nuevo: wr.writeheader()
        wr.writerows(filas)
    from collections import Counter
    print(f'copiadas {len(filas)} fotos nuevas ({dict(Counter(f["tipo"] for f in filas))}); {n_dup} ya estaban en Data/ y no se copiaron')
    print('índice:', idx)
