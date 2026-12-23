"""Extrae de los zips de Roboflow el ACERO EXPUESTO (varilla visible) que la revisión del 14-dic dio por útil.
Máscara: 1 = varilla expuesta; 255 = ignorar (manchas de óxido pegadas a la varilla, clases dudosas); 0 = resto.
En fotos sin varilla etiquetada, la mancha de óxido queda en 255 (en la revisión algunas tapaban una varilla sin etiquetar).
Una copia por foto (nombre base); fuera: dacl10k / HRCDS / RC2119 que ya están en Data/Externos/Acero.
Salida: runs_local/acero_externos/{img,mask}, lista.csv (fuente, uso, licencia). Ver DECISIONES.md.
"""
import json, zipfile, re, csv, collections
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent; Z = B.parent / 'DESCARGAS DATASET'; O = B / 'runs_local' / 'acero_externos'
for s in ('img', 'mask'): (O / s).mkdir(parents=True, exist_ok=True)
LADO = 1024
P10 = lambda n: n.upper().startswith('P10')
# zip: (clases varilla, clases a ignorar, clases negativo-si-no-hay-varilla, uso, filtro de nombre)
FUENTES = [
    ('CONCRETE25FEB.v1i.coco-segmentation.zip', {'Exposed Rebar'}, set(), set(), 'entrenar', None),
    ('codebrim.v4i.coco-segmentation.zip', {'ExposedBars'}, {'CorrosionStain'}, {'CorrosionStain'}, 'entrenar', None),
    ('test.v1i.coco-segmentation.zip', {'ExposedBars'}, {'CorrosionStain'}, {'CorrosionStain'}, 'entrenar', None),
    ('Other_Damages.v3i.coco-segmentation.zip', {'ExposedBars'}, {'CorrosionStain'}, {'CorrosionStain'}, 'entrenar', None),
    ('building-defects-v2.v1i.coco.zip', {'exposed_rebar'}, set(), set(), 'entrenar', None),
    ('images_bb_seg.v1i.coco-segmentation.zip', {'rebar'}, {'corrosionstrain'}, set(), 'entrenar', None),
    ('BridgeData_Fonseca.v10i.coco-segmentation.zip', {'exposed rebar'}, set(), set(), 'entrenar', P10),
    ('misu.v3i.coco-segmentation.zip', {'Exposed Rebar'}, set(), set(), 'debil', None),          # región, no varilla
    ('New_Campaign_UAV.v1i.coco-segmentation.zip', {'exposed rebar'}, set(), set(), 'prueba', None),   # un solo viaducto: solo prueba
]
base = lambda f: re.sub(r'_(jpe?g|JPE?G|png|PNG)\.rf\..*', '', f)
ya = lambda b: b.startswith('dacl10k') or re.match(r'^(HRCDS|RC2119|MDMCS)', b, re.I)
vistos, filas, desc = set(), [], collections.Counter()
for zn, var, ign, neg, uso, filtro in FUENTES:
    zf = zipfile.ZipFile(Z / zn); lic = ''
    for n in zf.namelist():
        if n.lower().endswith('readme.roboflow.txt'):
            m = re.search(r'License:\s*([^\n]+)', zf.read(n).decode('utf-8', 'ignore')); lic = m.group(1).strip() if m else ''
    fuente = zn.split('.')[0].replace(' ', '_'); antes = len(filas)
    for jn in [n for n in zf.namelist() if n.endswith('_annotations.coco.json')]:
        carpeta = jn.rsplit('/', 1)[0] + '/' if '/' in jn else ''
        d = json.loads(zf.read(jn)); cats = {c['id']: c['name'] for c in d['categories']}
        por = collections.defaultdict(list)
        for a in d['annotations']: por[a['image_id']].append(a)
        for im in d['images']:
            b = base(im['file_name']); anns = por[im['id']]
            nombres = {cats.get(a['category_id']) for a in anns}
            tiene_var = bool(nombres & var); es_neg = not tiene_var and bool(nombres & neg)
            if not (tiene_var or es_neg): continue
            if b in vistos: desc['duplicado'] += 1; continue
            if ya(b): desc['ya en Data/Externos/Acero'] += 1; continue
            if filtro and not filtro(b): desc['filtro de nombre'] += 1; continue
            poli = lambda a: isinstance(a.get('segmentation'), list) and any(len(p) >= 6 for p in a['segmentation'])
            if tiene_var and not any(poli(a) for a in anns if cats.get(a['category_id']) in var): desc['solo cajas'] += 1; continue
            try: bgr = cv2.imdecode(np.frombuffer(zf.read(carpeta + im['file_name']), np.uint8), 1)
            except KeyError: desc['imagen faltante'] += 1; continue
            if bgr is None: desc['imagen ilegible'] += 1; continue
            W, H = im['width'], im['height']
            if (bgr.shape[1], bgr.shape[0]) != (W, H):
                if (bgr.shape[0], bgr.shape[1]) == (W, H): desc['ancho y alto invertidos'] += 1; continue
                bgr = cv2.resize(bgr, (W, H))
            m = np.zeros((H, W), np.uint8)
            for orden in (ign, var):                         # primero ignorar, luego la varilla encima
                for a in anns:
                    if cats.get(a['category_id']) not in orden or not poli(a): continue
                    for p in a['segmentation']:
                        if len(p) >= 6: cv2.fillPoly(m, [np.array(p, np.float32).reshape(-1, 2).astype(np.int32)], 255 if orden is ign else 1)
            # negativos: la mancha de óxido queda en 255 (ignorar): a veces tapa una varilla sin etiquetar; el resto de la foto sí es 0
            f = float((m == 1).mean())
            if f > 0.8: desc['máscara casi toda la imagen'] += 1; continue
            if tiene_var and f < 0.0005: desc['máscara diminuta'] += 1; continue
            e = min(1.0, LADO / max(H, W))
            if e < 1: bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA); m = cv2.resize(m, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST)
            k = f'{fuente}__{re.sub(r"[^A-Za-z0-9_-]", "_", b)[:80]}'
            cv2.imwrite(str(O / 'img' / f'{k}.jpg'), bgr, [cv2.IMWRITE_JPEG_QUALITY, 92]); cv2.imwrite(str(O / 'mask' / f'{k}.png'), m)
            vistos.add(b); filas.append([k, fuente, uso if tiene_var else 'negativo_oxido', lic, round(f, 4)])
    print(f'{fuente}: {len(filas) - antes} imágenes', flush=True)
with open(O / 'lista.csv', 'w', newline='', encoding='utf-8') as h:
    w = csv.writer(h); w.writerow(['nombre', 'fuente', 'uso', 'licencia', 'fraccion_acero']); w.writerows(filas)
print('TOTAL', len(filas), dict(collections.Counter(r[2] for r in filas)), '· descartadas:', dict(desc))
