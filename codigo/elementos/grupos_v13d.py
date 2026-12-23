"""Quita la fuga de v13c: una foto nueva no puede entrenar en un fold que prueba otra foto de su misma casa.
Vecinas = originales de la misma cámara tomadas a <=180 s, o la misma casa confirmada a ojo (lista CASA, sobre las 5 más parecidas según DINOv2, vec2.json).
Escribe en particion_v10.json: fold (mayoría de las vecinas) y 'excluir' {foto: [folds en los que no entrena]}."""
import json, sys, collections
from pathlib import Path
B = Path(__file__).resolve().parent / 'runs_local'; V = B / '_elem_v13_borrador'; N = B / '_elem_v13c_nuevas'
P = json.load(open(V / 'particion_v10.json', encoding='utf-8'))
v = json.load(open(N / 'vecinas_v13d.json', encoding='utf-8'))
new, hora, top = v['new'], v['hora'], v['top']
CASA = {0: [0,1,2], 11: [0,1], 12: [0,3], 16: [1,3], 17: [0,1,2,3], 21: [0,1], 29: [0,2], 30: [0,1], 36: [0], 42: [0], 51: [0,1,2,4],
        52: [1,4], 54: [0], 55: [0,1], 56: [0,1,4], 62: [0,1,2,3,4], 63: [0], 67: [0,1], 73: [0,1]}
vec = {n: set(hora[n]) | {top[n][j] for j in CASA.get(i, [])} for i, n in enumerate(new)}
vec[new[50]] |= {top[new[51]][j] for j in CASA[51]}      # casa verde, otra ráfaga
vec[new[60]] |= {top[new[52]][0]}                        # casa blanca vista de dron
g = collections.defaultdict(list)
for n in new: g[P['grupo'][n]].append(n)
excl = {}
for fotos in g.values():                                  # toda la ráfaga comparte vecinas
    c = collections.Counter(P['fold'][o] for n in fotos for o in vec[n])
    if not c: continue
    f = c.most_common(1)[0][0]
    for n in fotos:
        P['fold'][n] = f; e = sorted(set(c) - {f})
        if e: excl[n] = e
P['excluir'] = excl
json.dump(P, open(V / 'particion_v10.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
for f in range(5):
    print('fold', f, 'nuevas que entrenan:', sum(P['fold'][n] != f and f not in excl.get(n, []) for n in new), 'de', len(new))
