"""Pre-anota fotos nuevas con el modelo v13b (ensamble de 5 folds) para corregirlas después en el editor local.

Uso: python preanotar_v13c.py [plan.json] [--clave prioridad_1_una_por_rafaga]
Crea runs_local/_elem_v13c_nuevas/img/<foto>.jpg (lado largo 1600, como el dataset) y mask/<foto>.png (predicción).
Para corregir: cd auditoria_datos/editor_local ; IMG_DIR y MASK_DIR apuntando a esa carpeta (ver PLAN_SIGUIENTE.md).
"""
import sys, json, argparse
from pathlib import Path
import numpy as np, cv2

B = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument('plan', nargs='?', default=str(B / 'runs_local' / 'pruebas_v13b_sin_usar' / 'plan_anotar_v13c.json'))
ap.add_argument('--clave', default='prioridad_1_una_por_rafaga')
ap.add_argument('--pesos', default='elementos_v13b')
a = ap.parse_args()
F = B / 'fase7_local.py'
sys.argv = [str(F), '--runs', str(B / 'runs_local' / a.pesos / 'dinov2')]
g = {'__file__': str(F), '__name__': '__main__'}
exec(compile(F.read_text(encoding='utf-8'), str(F), 'exec'), g)
torch, dev = g['torch'], g['dev']
OUT = B / 'runs_local' / '_elem_v13c_nuevas'; (OUT / 'img').mkdir(parents=True, exist_ok=True); (OUT / 'mask').mkdir(exist_ok=True)
fotos = json.load(open(a.plan, encoding='utf8'))[a.clave]
ORIG = B.parent / 'Data' / 'Campo_originales'
rutas = {}
for k in fotos:
    c = [p for p in ORIG.glob(f'*/{k}.*') if p.suffix.lower() in ('.jpg', '.jpeg')]
    if c: rutas[k] = c[0]
print(len(rutas), 'fotos encontradas de', len(fotos))
for k, p in rutas.items():
    im = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
    s = 1600 / max(im.shape[:2]); im16 = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    cv2.imencode('.jpg', im16, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(str(OUT / 'img' / f'{k}.jpg'))
    e = g['LADO'] / max(im16.shape[:2]); rgb = cv2.cvtColor(cv2.resize(im16, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    g['_CACHE'][k] = (rgb, np.zeros(rgb.shape[:2], np.uint8))
Clase = g['MODELOS']['dinov2'][0]
prob = {k: 0 for k in rutas}
ds = g['Fachadas'](list(rutas), False)
for w in sorted((B / 'runs_local' / a.pesos / 'dinov2').glob('*/ep*/fold*/modelo.pt')):
    m = Clase().to(dev); ck = torch.load(w, map_location=dev, weights_only=False); m.load_state_dict(ck['model'] if 'model' in ck else ck); m.eval()
    for i, k in enumerate(rutas):
        x, _ = ds[i]; x = x[None].to(dev)
        with torch.no_grad(), torch.autocast(dev.type, enabled=dev.type == 'cuda'):
            pr = m.logits(x).float().softmax(1) + m.logits(torch.flip(x, (3,))).float().softmax(1).flip(3)
        prob[k] = prob[k] + pr[0].half().cpu().numpy()
    del m; torch.cuda.empty_cache(); print('modelo', w.parent.name, flush=True)
for k in rutas:
    h, w = g['_CACHE'][k][0].shape[:2]; pm = prob[k][:, :h, :w].astype(np.float32)
    lab = pm.argmax(0).astype(np.uint8); conf = pm.max(0) / 10.0      # 10 = 5 modelos x 2 (espejo)
    lab[conf < 0.5] = 255                                            # dudoso -> ignorar
    im16 = cv2.imdecode(np.fromfile(str(OUT / 'img' / f'{k}.jpg'), np.uint8), 1)
    lab = cv2.resize(lab, (im16.shape[1], im16.shape[0]), interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(OUT / 'mask' / f'{k}.png'), lab)
print('LISTO', len(rutas), 'pre-anotadas en', OUT)
