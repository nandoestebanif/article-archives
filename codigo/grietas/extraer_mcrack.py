"""Prepara MCrack1300 (Roboflow, mampostería; descargado como ZIP en formato COCO Segmentation) para entrenar grietas.
  python extraer_mcrack.py "<ruta al zip>" [--salida runs_local/grietas_externos] [--clases crack]
- Una máscara binaria de grieta por foto (clases cuyo nombre contenga 'crack' y NO 'brick'); polígonos de Roboflow, a 1024 px de lado mayor.
- Fotos CON grieta (>= 0,1 % de la imagen): <salida>/img + mask + filas nuevas en lista.csv (fuente MCrack1300, uso entrenar).
- Fotos SIN grieta (ladrillos y juntas, 'negativos duros'): runs_local/grietas_negativos_mcrack/img + lista.csv (nombre,repetir), para --negativos.
- No toca lo que ya existe: un nombre repetido se salta. Opciones: --salida, --negativos, --clases. Imprime un resumen. Revisar a ojo 20 fotos al azar antes de entrenar (ver <salida>/revision_mcrack/).
"""
import sys, json, zipfile, re, csv, random
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent
a = sys.argv[1:]
def op(n, d):
    return a[a.index(n) + 1] if n in a else d
ZIP = Path(a[0]); SAL = Path(op('--salida', str(B / 'runs_local' / 'grietas_externos'))); PAT = op('--clases', 'crack').lower()
NEG = Path(op('--negativos', str(B / 'runs_local' / 'grietas_negativos_mcrack'))); LADO = 1024; MIN = 0.001
for d in (SAL / 'img', SAL / 'mask', NEG / 'img', SAL / 'revision_mcrack'): d.mkdir(parents=True, exist_ok=True)
zf = zipfile.ZipFile(ZIP); jsons = [n for n in zf.namelist() if n.endswith('_annotations.coco.json')]
print('anotaciones:', jsons)
lista = SAL / 'lista.csv'; filas = list(csv.reader(open(lista, encoding='utf-8'))) if lista.exists() else [['nombre', 'fuente', 'uso', 'licencia', 'fraccion_grieta']]
ya = {f[0] for f in filas[1:]}; nuevas, negs, saltadas = [], [], 0
for jn in jsons:
    J = json.loads(zf.read(jn)); carpeta = jn.rsplit('/', 1)[0] + '/' if '/' in jn else ''
    cls = {c['id']: c['name'] for c in J['categories']}
    ids = {i for i, n in cls.items() if PAT in n.lower() and 'brick' not in n.lower()}
    print(jn, 'clases:', cls, '-> grieta =', [cls[i] for i in ids])
    por_img = {}
    for an in J['annotations']:
        if an['category_id'] in ids: por_img.setdefault(an['image_id'], []).append(an)
    for im in J['images']:
        base = re.sub(r'_(jpe?g|png)\.rf\..*$', '', Path(im['file_name']).stem, flags=re.I)
        nombre = 'MCRACK__' + base
        if nombre in ya: saltadas += 1; continue
        try: raw = zf.read(carpeta + im['file_name'])
        except KeyError: continue
        foto = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
        if foto is None: continue
        h, w = foto.shape[:2]; m = np.zeros((h, w), np.uint8)
        for an in por_img.get(im['id'], []):
            seg = an.get('segmentation')
            if isinstance(seg, list):
                for poli in seg:
                    if len(poli) >= 6: cv2.fillPoly(m, [np.array(poli, np.float32).reshape(-1, 2).round().astype(np.int32)], 1)
        e = LADO / max(h, w)
        if e != 1: foto = cv2.resize(foto, None, fx=e, fy=e, interpolation=cv2.INTER_CUBIC if e > 1 else cv2.INTER_AREA); m = cv2.resize(m, (foto.shape[1], foto.shape[0]), interpolation=cv2.INTER_NEAREST)
        fr = float(m.mean())
        if fr >= MIN:
            cv2.imencode('.jpg', foto, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(SAL / 'img' / (nombre + '.jpg')))
            cv2.imencode('.png', m)[1].tofile(str(SAL / 'mask' / (nombre + '.png')))
            filas.append([nombre, 'MCrack1300', 'entrenar', 'ver Roboflow (citar a Ye et al. 2024)', f'{fr:.4f}']); nuevas.append((nombre, foto, m)); ya.add(nombre)
        elif not por_img.get(im['id']):
            cv2.imencode('.jpg', foto, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(NEG / 'img' / (nombre + '.jpg'))); negs.append(nombre); ya.add(nombre)
with open(lista, 'w', newline='', encoding='utf-8') as f: csv.writer(f).writerows(filas)
with open(NEG / 'lista.csv', 'w', newline='', encoding='utf-8') as f: w_ = csv.writer(f); w_.writerow(['nombre', 'repetir']); [w_.writerow([n, 1]) for n in negs]
for nombre, foto, m in random.Random(0).sample(nuevas, min(20, len(nuevas))):
    ov = foto.copy(); ov[m > 0] = (0, 0, 255); cv2.imencode('.jpg', np.hstack([foto, ov]))[1].tofile(str(SAL / 'revision_mcrack' / (nombre + '.jpg')))
print(f'listo: {len(nuevas)} fotos con grieta nuevas · {len(negs)} negativos duros · {saltadas} ya estaban · revisar {SAL / "revision_mcrack"}')
