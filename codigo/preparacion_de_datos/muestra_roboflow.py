"""Hoja de muestras de un zip de Roboflow (COCO), sin descomprimirlo, para revisar las máscaras a ojo.
Uso: python muestra_roboflow.py ZIP SALIDA.jpg [--clases A,B,...] [--n 12] [--semilla 0] [--solo-con-clase]
- Dibuja los polígonos de las clases pedidas (o de todas) con color por clase y una leyenda.
- Con --solo-con-clase elige solo imágenes que tengan alguna de esas clases.
- Imprime el README (licencia y enlace) y cuántas imágenes tienen cada clase pedida.
"""
import sys, json, zipfile, random, re, argparse
import numpy as np, cv2

a = argparse.ArgumentParser(); a.add_argument('zip'); a.add_argument('salida')
a.add_argument('--clases', default=''); a.add_argument('--n', type=int, default=12); a.add_argument('--semilla', type=int, default=0)
a.add_argument('--solo-con-clase', action='store_true'); a = a.parse_args()
zf = zipfile.ZipFile(a.zip)
for n in zf.namelist():
    if n.lower().endswith('readme.roboflow.txt'):
        t = zf.read(n).decode('utf-8', 'ignore'); print('\n'.join(l for l in t.splitlines() if l.strip())[:900]); break
pedidas = [c.strip() for c in a.clases.split(',') if c.strip()]
items = []
for n in zf.namelist():
    if not n.endswith('_annotations.coco.json'): continue
    carpeta = n.rsplit('/', 1)[0] + '/' if '/' in n else ''
    d = json.loads(zf.read(n)); cats = {c['id']: c['name'] for c in d['categories']}
    por = {}
    for an in d['annotations']: por.setdefault(an['image_id'], []).append(an)
    for im in d['images']:
        anns = [(cats.get(x['category_id'], '?'), x) for x in por.get(im['id'], [])]
        if pedidas: anns_p = [(c, x) for c, x in anns if c in pedidas]
        else: anns_p = anns
        if a.solo_con_clase and not anns_p: continue
        items.append((carpeta + im['file_name'], im['width'], im['height'], anns_p, [c for c, _ in anns]))
if pedidas:
    for c in pedidas: print(f'imágenes con {c}: {sum(any(k == c for k, _ in it[3]) for it in items)}')
print('imágenes elegibles:', len(items))
random.seed(a.semilla); sel = random.sample(items, min(a.n, len(items)))
paleta = [(255, 200, 0), (0, 0, 255), (0, 220, 0), (255, 0, 255), (0, 165, 255), (255, 255, 0), (128, 0, 255), (0, 255, 255)]
nombres = sorted({c for it in sel for c, _ in it[3]}); color = {c: paleta[i % len(paleta)] for i, c in enumerate(nombres)}
T = []
for ruta, W, H, anns, todas in sel:
    try: im = cv2.imdecode(np.frombuffer(zf.read(ruta), np.uint8), 1)
    except KeyError: continue
    if im is None: continue
    if (im.shape[1], im.shape[0]) != (W, H): im = cv2.resize(im, (W, H))
    capa = im.copy()
    for c, x in anns:
        s = x.get('segmentation')
        if isinstance(s, list) and s and any(len(p) >= 6 for p in s):
            for p in s:
                if len(p) >= 6: cv2.fillPoly(capa, [np.array(p, np.float32).reshape(-1, 2).astype(np.int32)], color[c])
        else:
            bx, by, bw, bh = map(int, x['bbox']); cv2.rectangle(capa, (bx, by), (bx + bw, by + bh), color[c], max(2, W // 300))
    o = cv2.addWeighted(im, 0.5, capa, 0.5, 0)
    t = np.hstack([im, o]); e = 900 / t.shape[1]; t = cv2.resize(t, None, fx=e, fy=e)
    txt = ruta.split('/')[-1][:40] + ' | ' + ','.join(sorted(set(todas)))[:70]
    cv2.rectangle(t, (0, 0), (900, 18), (0, 0, 0), -1); cv2.putText(t, txt, (3, 13), 0, 0.42, (255, 255, 255), 1)
    T.append(cv2.copyMakeBorder(t, 0, 4, 0, 0, 0, value=(255, 255, 255)))
ley = np.full((26 * max(1, len(nombres)), 900, 3), 255, np.uint8)
for i, c in enumerate(nombres):
    cv2.rectangle(ley, (5, 26 * i + 5), (25, 26 * i + 21), color[c], -1); cv2.putText(ley, c, (32, 26 * i + 19), 0, 0.55, (0, 0, 0), 1)
mitad = (len(T) + 1) // 2
col = lambda L: np.vstack(L) if L else np.full((10, 900, 3), 255, np.uint8)
A, Bc = col(T[:mitad]), col(T[mitad:]); h = max(len(A), len(Bc))
pad = lambda x: cv2.copyMakeBorder(x, 0, h - len(x), 0, 8, 0, value=(255, 255, 255))
hoja = np.vstack([np.hstack([pad(A), pad(Bc)]), cv2.copyMakeBorder(ley, 0, 0, 0, 2 * (900 + 8) - 900, 0, value=(255, 255, 255))])
e = min(1.0, 2400 / hoja.shape[0]); hoja = cv2.resize(hoja, None, fx=e, fy=e)
cv2.imwrite(a.salida, hoja, [cv2.IMWRITE_JPEG_QUALITY, 82]); print('hoja:', a.salida)
