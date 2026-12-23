"""Extrae de los zips de Roboflow las GRIETAS que la revisión del 14-dic dio por útiles (ver runs_local/grietas_externos/DECISIONES.md).
Decisiones (4 revisores por muestreo, ver runs_local/humedad_externos/DECISIONES.md):
- clases de humedad → 1; el resto de la foto → 0. Una copia por foto (se quitan aumentos y duplicados entre zips por nombre base).
- Se descartan: máscaras que cubren > 80 % de la imagen o < 0,2 %, y anotaciones que son solo cajas.
Salida: runs_local/humedad_externos/{img,mask}/<fuente>__<nombre>, lista.csv (fuente, licencia, uso). Uso: python extraer_humedad_roboflow.py
"""
import json, zipfile, re, csv, collections
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent; Z = B.parent / 'DESCARGAS DATASET'; O = B / 'runs_local' / 'grietas_externos'
for s in ('img', 'mask'): (O / s).mkdir(parents=True, exist_ok=True)
LADO = 1024
# zip → (clases de humedad, uso, filtro de nombre, máx. por grupo de nombre)
CS9K = re.compile(r'(crack500|cfd|deepcrack|gaps|rissbilder|cracktree|eugen|dacl10k|noncrack|forest|volker|sylvie)', re.I)
FUENTES = {
    'CONCRETE25FEB.v1i.coco-segmentation.zip': ({'Crack'}, 'entrenar', None, None),
    'Teste.v1i.coco-segmentation.zip': ({'crack'}, 'entrenar', lambda n: not CS9K.search(n), None),       # sin lo que ya es CrackSeg9k
    'detection-structural-buildbot.v4i.coco-segmentation.zip': ({'minor_crack', 'major_crack'}, 'entrenar', None, None),
    'Mixed Defects.v15i.coco-segmentation.zip': ({'Crack'}, 'entrenar', None, None),
    'bridge.v8i.coco-segmentation.zip': ({'Crack'}, 'entrenar', None, None),
    'codebrim.v4i.coco-segmentation.zip': ({'Crack'}, 'debil', None, None),                              # línea de grosor fijo: forma, no ancho
    'All.v20i.coco.zip': ({'Crack'}, 'debil', lambda n: not n.lower().startswith('drone'), None),
    'Heritage Structure.v2i.coco.zip': ({'Cracking'}, 'debil', None, None),
}
base = lambda f: re.sub(r'_(jpe?g|JPE?G|png|PNG)\.rf\..*', '', f)
grupo = lambda n: re.sub(r'[_\- ]?\d+$', '', n)            # p. ej. 21 fotos DSC recortadas muchas veces
vistos, filas, desc = set(), [], collections.Counter()
for zn, (clases, uso, filtro, maxg) in FUENTES.items():
    zf = zipfile.ZipFile(Z / zn)
    lic = ''
    for n in zf.namelist():
        if n.lower().endswith('readme.roboflow.txt'):
            m = re.search(r'License:\s*([^\n]+)', zf.read(n).decode('utf-8', 'ignore')); lic = m.group(1).strip() if m else ''
    porg = collections.Counter(); fuente = zn.split('.')[0].replace(' ', '_')
    for jn in [n for n in zf.namelist() if n.endswith('_annotations.coco.json')]:
        carpeta = jn.rsplit('/', 1)[0] + '/' if '/' in jn else ''
        d = json.loads(zf.read(jn)); cats = {c['id']: c['name'] for c in d['categories']}
        por = collections.defaultdict(list)
        for a in d['annotations']: por[a['image_id']].append(a)
        for im in d['images']:
            b = base(im['file_name'])
            hum = [a for a in por[im['id']] if cats.get(a['category_id']) in clases]
            if not hum: continue
            if b in vistos: desc['duplicado'] += 1; continue
            if filtro and not filtro(b): desc['filtro de nombre'] += 1; continue
            if maxg and porg[grupo(b)] >= maxg: desc['muchos recortes de la misma foto'] += 1; continue
            pol = [a for a in hum if isinstance(a.get('segmentation'), list) and any(len(p) >= 6 for p in a['segmentation'])]
            if not pol: desc['solo cajas'] += 1; continue
            W, H = im['width'], im['height']; m = np.zeros((H, W), np.uint8)
            for a in pol:
                for p in a['segmentation']:
                    if len(p) >= 6: cv2.fillPoly(m, [np.array(p, np.float32).reshape(-1, 2).astype(np.int32)], 1)
            f = float(m.mean())
            if f > 0.8: desc['máscara casi toda la imagen'] += 1; continue
            if f < 0.0003: desc['máscara diminuta'] += 1; continue
            try: bgr = cv2.imdecode(np.frombuffer(zf.read(carpeta + im['file_name']), np.uint8), 1)
            except KeyError: desc['imagen faltante'] += 1; continue
            if bgr is None: desc['imagen ilegible'] += 1; continue
            if (bgr.shape[1], bgr.shape[0]) != (W, H): bgr = cv2.resize(bgr, (W, H))
            e = min(1.0, LADO / max(H, W))
            if e < 1: bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA); m = cv2.resize(m, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST)
            k = f'{fuente}__{re.sub(r"[^A-Za-z0-9_-]", "_", b)[:80]}'
            cv2.imwrite(str(O / 'img' / f'{k}.jpg'), bgr, [cv2.IMWRITE_JPEG_QUALITY, 92]); cv2.imwrite(str(O / 'mask' / f'{k}.png'), m)
            vistos.add(b); porg[grupo(b)] += 1
            filas.append([k, fuente, uso, lic, round(f, 4)])
    print(f'{fuente}: {sum(1 for r in filas if r[1] == fuente)} imágenes', flush=True)
with open(O / 'lista.csv', 'w', newline='', encoding='utf-8') as h:
    w = csv.writer(h); w.writerow(['nombre', 'fuente', 'uso', 'licencia', 'fraccion_grieta']); w.writerows(filas)
print('TOTAL', len(filas), '· descartadas:', dict(desc))
