"""Prueba el modelo de elementos v13 (DINOv2, ensamble de los 5 folds) en fotos NUEVAS que nunca vio.

Uso:  python probar_modelo_v13.py CARPETA_O_FOTOS... [--modelo dinov2] [--max 12]
Ej.:  python probar_modelo_v13.py "..\\Data\\Campo_nuevas\\celular\\2026-11-01"
Salida: runs_local/pruebas_v13/<foto>_pred.jpg (foto | predicción) y resumen.csv con el % de cada clase.
"""
import sys, argparse, csv
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument('rutas', nargs='+'); ap.add_argument('--modelo', default='dinov2'); ap.add_argument('--max', type=int, default=12); ap.add_argument('--pesos', default='elementos_v13'); ap.add_argument('--salida', default='pruebas_v13'); ap.add_argument('--sin-dataset', action='store_true', help='salta fotos que ya tienen máscara v13')
a = ap.parse_args()
F = B / 'fase7_local.py'
sys.argv = [str(F), '--runs', str(B / 'runs_local' / 'elementos_v13' / a.modelo)]
g = {'__file__': str(F), '__name__': '__main__'}
exec(compile(F.read_text(encoding='utf-8'), str(F), 'exec'), g)
torch, dev = g['torch'], g['dev']
Clase = g['MODELOS'][a.modelo][0]
pesos = sorted((B / 'runs_local' / a.pesos / a.modelo).glob('*/ep*/fold*/modelo.pt'))
assert pesos, 'no hay modelos entrenados'
fotos = []
for r in a.rutas:
    p = Path(r); fotos += sorted(x for x in (p.iterdir() if p.is_dir() else [p]) if x.suffix.lower() in ('.jpg', '.jpeg', '.png'))
if a.sin_dataset:
    usadas = {f.stem for f in (B / 'runs_local' / '_elem_v13_borrador' / 'mask').glob('*.png')}
    fotos = [f for f in fotos if f.stem not in usadas]
fotos = fotos[:a.max]
OUT = B / 'runs_local' / a.salida; OUT.mkdir(parents=True, exist_ok=True)
COL = {1: (60, 80, 230), 2: (0, 230, 255), 3: (200, 60, 160), 4: (0, 140, 255), 5: (60, 200, 60), 6: (230, 120, 30)}
CL = g['CLASES']

ims = {}
for f in fotos:
    im = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
    s = g['LADO'] / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    ims[f.stem] = (im, rgb)
    g['_CACHE'][f.stem] = (rgb, np.zeros(rgb.shape[:2], np.uint8))   # máscara falsa: solo para usar el mismo preprocesado
prob = {k: 0 for k in ims}
ds = g['Fachadas'](list(ims), False)
for w in pesos:
    m = Clase().to(dev); ck = torch.load(w, map_location=dev, weights_only=False); m.load_state_dict(ck["model"] if isinstance(ck, dict) and "model" in ck else ck); m.eval()
    for i, k in enumerate(ims):
        x, _ = ds[i]; x = x[None].to(dev)
        with torch.no_grad(), torch.autocast(dev.type, enabled=dev.type == 'cuda'):
            p = m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
        prob[k] = prob[k] + p[0].cpu().numpy()
    del m; torch.cuda.empty_cache(); print('modelo listo:', w.parent.name, flush=True)

filas = []
for k, (im, _) in ims.items():
    h, w = im.shape[:2]; pr = prob[k].argmax(0)[:h, :w]
    o = im.copy()
    for c, v in COL.items(): o[pr == c] = v
    o = cv2.addWeighted(im, .5, o, .5, 0)
    cv2.imencode('.jpg', np.hstack([im, o]))[1].tofile(str(OUT / f'{k}_pred.jpg'))
    filas.append([k] + [round(100 * float((pr == c).mean()), 1) for c in range(len(CL))])
with open(OUT / 'resumen.csv', 'w', newline='', encoding='utf-8') as fh:
    wr = csv.writer(fh); wr.writerow(['foto'] + [f'%{c}' for c in CL]); wr.writerows(filas)
print('LISTO:', len(filas), 'fotos en', OUT)
