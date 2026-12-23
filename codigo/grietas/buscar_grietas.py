"""Barre todas las fotos de campo con el modelo de grietas (mosaicos a 2048 px) y guarda, por foto:
largo de grieta detectado, máscara (para pseudo-etiquetas) y una miniatura con la grieta en rojo.
Sirve para ENCONTRAR fotos con grietas sin tenerlas ubicadas, y para juntar falsas alarmas (negativos difíciles).

Uso (.venv_gpu, desde Para_Colab):  python buscar_grietas.py <carpeta raíz de fotos> <salida>
"""
import sys, csv
from pathlib import Path
import numpy as np, cv2
from skimage.morphology import skeletonize
from grietas_por_elemento import cargar_grietas, grietas

ent, sal = Path(sys.argv[1]), Path(sys.argv[2]); (sal / 'mascaras').mkdir(parents=True, exist_ok=True); (sal / 'mini').mkdir(exist_ok=True)
m = cargar_grietas(); filas = []
fotos = sorted(q for q in ent.rglob('*') if q.suffix.lower() in ('.jpg', '.jpeg'))
for i, p in enumerate(fotos):
    bgr = cv2.imdecode(np.fromfile(str(p), np.uint8), 1)
    e = 2048 / max(bgr.shape[:2]); bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else bgr
    mk = grietas(m, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    largo = int(skeletonize(mk > 0).sum()); n = cv2.connectedComponents(mk)[0] - 1
    nombre = f'{p.parent.name}__{p.stem}'
    cv2.imwrite(str(sal / 'mascaras' / f'{nombre}.png'), mk * 255)
    o = bgr.copy(); o[cv2.dilate(mk, np.ones((5, 5), np.uint8)) > 0] = (0, 0, 255)
    cv2.imwrite(str(sal / 'mini' / f'{nombre}.jpg'), cv2.resize(o, None, fx=0.4, fy=0.4, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 70])
    filas.append(dict(foto=nombre, ruta=str(p), largo_px=largo, trozos=n))
    if i % 25 == 0: print(i, '/', len(fotos), flush=True)
filas.sort(key=lambda f: -f['largo_px'])
with open(sal / 'ranking.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
print('listo', len(filas), 'fotos;', sum(f['largo_px'] > 300 for f in filas), 'con más de 300 px de grieta')
