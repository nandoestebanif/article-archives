"""¿Las 156+154 de albañilería tienen recortes del mismo muro en el entrenamiento? ORB contra las candidatas más parecidas."""
import csv, random, json, collections, numpy as np, cv2
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1); V = Path('99_Archivo/Grietas_fase_anterior')
N = [(f['filename'], f['group_id'], e, f['src_image']) for e in ('mcrack', 'negativos') for f in csv.DictReader(open(V / f'dataset_{e}/manifest.csv', encoding='utf-8'))]
g = sorted({x[1] for x in N}); random.Random(42).shuffle(g); a, b = int(len(g) * .08), int(len(g) * .12); ev = set(g[a:a + b])
print('imagenes', len(N), 'grupos', len(g), 'fuera', sum(x[1] in ev for x in N)); print(N[0], N[1281], N[-1])
def car(x):
    i = cv2.imread(str(V / f'dataset_{x[2]}/images' / x[0]), 0); i = cv2.resize(i, (512, 512)); return cv2.ORB_create(500).detectAndCompute(i, None)
with ThreadPoolExecutor(8) as ex: D = list(ex.map(car, N))
P = [cv2.KeyPoint_convert(k) for k, _ in D]; tr = [i for i, x in enumerate(N) if x[1] not in ev]; te = [i for i, x in enumerate(N) if x[1] in ev]
def mejor(i):
    m = cv2.BFMatcher(cv2.NORM_HAMMING); r = (0, None)
    if D[i][1] is None: return r
    for j in tr:
        if D[j][1] is None or len(D[j][1]) < 10: continue
        q = [u for u, w in (z for z in m.knnMatch(D[i][1], D[j][1], k=2) if len(z) == 2) if u.distance < .7 * w.distance]
        if len(q) > max(11, r[0]):
            H, M = cv2.findHomography(P[i][[u.queryIdx for u in q]], P[j][[u.trainIdx for u in q]], cv2.RANSAC, 4)
            if M is not None and M.sum() > r[0]: r = (int(M.sum()), N[j][0])
    return r
with ThreadPoolExecutor(12) as ex: R = list(ex.map(mejor, te))
for u in (12, 20, 30): print('>=', u, 'puntos:', collections.Counter(N[i][2] for i, r in zip(te, R) if r[0] >= u))
json.dump({N[i][0]: r for i, r in zip(te, R)}, open(Path(__file__).parent / 'parecidas.json', 'w'))
print(sorted(((r[0], N[i][0], r[1]) for i, r in zip(te, R)), reverse=True)[:12])
