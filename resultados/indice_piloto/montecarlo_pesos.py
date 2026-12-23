"""Sensibilidad del índice a los pesos W (±20 %, uniforme, 10 000 réplicas) en las fichas con los 11 parámetros. 23-dic-2026."""
import json, sys, numpy as np
K = {1: [0, 5, 20, 45], 2: [0, 5, 25, 45], 3: [0, 5, 25, 45], 4: [0, 5, 25, 45], 5: [0, 5, 15, 45], 6: [0, 5, 25, 45], 7: [0, 5, 25, 45],
     8: [0, 5, 25, 45], 9: [0, 15, 25, 45], 10: [0, 0, 25, 45], 11: [0, 5, 25, 45]}
W = np.array([1, .25, 1.5, .75, 1, .5, 1, .25, 1, .25, 1])
J = json.load(open('fichas_pdf_extraidas.json', encoding='utf-8'))
excluir = sys.argv[1:]
def clase(v): return np.where(v < 15, 0, np.where(v < 35, 1, 2))
rng = np.random.default_rng(0); n = 10000
Wr = W * rng.uniform(0.8, 1.2, (n, 11))
tot = []
for k, r in J.items():
    if len(r['P']) < 11 or k[-6:] in excluir: continue
    kv = np.array([K[i]['ABCD'.index(r['P'][str(i)])] for i in range(1, 12)])
    iv0 = kv @ W / (45 * W.sum()) * 100; ivr = (Wr * kv).sum(1) / (45 * Wr.sum(1)) * 100
    cambia = (clase(ivr) != clase(np.array(iv0))).mean()
    tot.append(cambia)
    print(f'{k}  Iv {iv0:5.1f} (ficha {r["indice"]})  p5–p95 {np.percentile(ivr,5):5.1f}–{np.percentile(ivr,95):5.1f}  cambia de clase {cambia*100:4.1f} %')
print('fichas completas:', len(tot), '| promedio de réplicas que cambian de clase:', f'{np.mean(tot)*100:.1f} %')
