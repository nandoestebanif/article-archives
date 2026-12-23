"""Humedad con "ajuste": igual que entrenar_humedad_dinov2.py, pero al afinar en las fotos de Civil las 4 últimas capas de
DINOv2 también aprenden (lr 1e-5). Parte de la cabeza ya preentrenada (cabeza_pre_s0.pt).

  python entrenar_humedad_ajuste.py probar
  python entrenar_humedad_ajuste.py entrenar --semilla 0 [--anot original]
Salida: runs_local/humedad_dinov2/s<semilla>_<anot>_ajuste/ (resultados.json, puntajes.csv, fold*.pt)
"""
import sys, csv, json, random
from pathlib import Path
import numpy as np, cv2, torch

AQUI = Path(__file__).resolve().parent
_op = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
MODO_A = sys.argv[1] if len(sys.argv) > 1 else 'probar'
QUE_A, SEM_A = _op('--anot', 'original'), int(_op('--semilla', 0))
# se reutilizan datos, recortes, pérdida y medición del script base, sin ejecutar sus modos
_src = (AQUI / 'entrenar_humedad_dinov2.py').read_text(encoding='utf-8').split("if MODO == 'probar':")[0]
_argv = sys.argv; sys.argv = ['x', 'probar', '--anot', QUE_A, '--semilla', str(SEM_A)]
g = {'__file__': str(AQUI / 'entrenar_humedad_dinov2.py')}; exec(_src, g); sys.argv = _argv
dev, OUT, LOTE, K = g['dev'], g['OUT'], g['LOTE'], g['K']
F = torch.nn.functional


def base_ajuste():
    b = g['base']()
    for bl in b.encoder.layer[-4:]: bl.requires_grad_(True)
    b.layernorm.requires_grad_(True)
    return b


def rasgos(b, x, con_grad):
    H, W = x.shape[-2:]; hh, ww = -(-H // 14) * 14, -(-W // 14) * 14
    if (hh, ww) != (H, W): x = F.interpolate(x, size=(hh, ww), mode='bilinear', align_corners=False)
    with torch.set_grad_enabled(con_grad), torch.autocast('cuda'):
        t = b(pixel_values=x).last_hidden_state[:, 1:]
    return t.transpose(1, 2).reshape(x.shape[0], -1, hh // 14, ww // 14).float()


def logits(b, h, x, con_grad=False):
    return F.interpolate(h(rasgos(b, x, con_grad)), size=x.shape[-2:], mode='bilinear', align_corners=False)


@torch.no_grad()
def predecir(b, h, rgb):
    H, W = rgb.shape[:2]; x = cv2.copyMakeBorder(rgb, 0, (-H) % 14, 0, (-W) % 14, cv2.BORDER_REFLECT); x = g['norm'](x)[None].to(dev)
    p = torch.sigmoid(logits(b, h, x)) + torch.sigmoid(logits(b, h, torch.flip(x, (3,)))).flip(3)
    return (p / 2)[0, 0, :H, :W].cpu().numpy()


def afinar(tr, pasos):
    b = base_ajuste(); h = g['cabeza'](); h.load_state_dict(torch.load(OUT / 'cabeza_pre_s0.pt', weights_only=True)); h.train()
    ent = [p for p in b.parameters() if p.requires_grad]
    opt = torch.optim.AdamW([dict(params=h.parameters(), lr=3e-4), dict(params=ent, lr=1e-5)], weight_decay=1e-4)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=[3e-4, 1e-5], total_steps=pasos, pct_start=0.1); esc = torch.amp.GradScaler()
    for _ in range(pasos):
        xs, ys = zip(*[g['recorte'](*random.choice(tr)[1:], escala=True) for _ in range(LOTE)])
        l = g['perdida'](logits(b, h, torch.stack(xs).to(dev), True).float(), torch.stack(ys).to(dev), 3.0)
        opt.zero_grad(); esc.scale(l).backward(); esc.step(opt); esc.update(); sch.step()
    h.eval(); return b, h


part = {r['foto']: int(r['particion']) for r in csv.DictReader(open(AQUI / 'runs_local' / 'humedad_datos' / 'particion_humedad_v3.csv', encoding='utf-8'))}
random.seed(SEM_A); np.random.seed(SEM_A); torch.manual_seed(SEM_A)
datos = g['civil'](); sn = g['sanas']()

if MODO_A == 'probar':
    b, h = afinar(datos, 8); p = predecir(b, h, datos[0][1])
    print(f'PRUEBA OK · memoria {torch.cuda.max_memory_allocated() / 1e9:.1f} GB · forma {p.shape}'); sys.exit()

S = OUT / f's{SEM_A}_{QUE_A}_ajuste'; S.mkdir(exist_ok=True)
I = U = P = T = 0; puntajes = []; pr = {}
for f in range(K):
    tr = [x for x in datos if part[x[0]] != f]; te = [x for x in datos if part[x[0]] == f]
    b, h = afinar(tr, 40 * 12)
    for n, rgb, msk in te:
        p = predecir(b, h, rgb) > 0.5; v = msk >= 0; gt = msk == 1
        I += (p & gt & v).sum(); U += ((p | gt) & v).sum(); P += (p & v).sum(); T += (gt & v).sum()
        puntajes.append(('humedad' if gt.any() else 'civil_sin_humedad', n, float((p & v).mean())))
        cv2.imencode('.jpg', cv2.cvtColor(np.where(p[..., None], (0.5 * rgb + [0, 60, 127]).astype(np.uint8), rgb), cv2.COLOR_RGB2BGR))[1].tofile(str(S / f'oof_{n}.jpg'))
    for n, rgb in sn: pr.setdefault(n, []).append(float((predecir(b, h, rgb) > 0.5).mean()))
    torch.save({'cabeza': h.state_dict(), 'codificador': {k: w for k, w in b.state_dict().items() if k.startswith(('encoder.layer.8.', 'encoder.layer.9.', 'encoder.layer.10.', 'encoder.layer.11.', 'layernorm.'))}}, S / f'fold{f}.pt')
    print(f'partición {f}: {len(te)} fotos de prueba', flush=True)
    del b, h; torch.cuda.empty_cache()
for n, v in pr.items(): puntajes.append(('sana', n, float(np.mean(v))))
pos = np.array([s for gr, _, s in puntajes if gr == 'humedad']); neg = np.array([s for gr, _, s in puntajes if gr == 'sana']); u = np.percentile(neg, 90)
res = dict(modelo='dinov2 ajuste', anotacion=QUE_A, semilla=SEM_A, dice=round(float(2 * I / max(P + T, 1)), 3), iou=round(float(I / max(U, 1)), 3),
           precision=round(float(I / max(P, 1)), 3), recall=round(float(I / max(T, 1)), 3),
           auc_foto=round(float(((pos[:, None] > neg[None]) + 0.5 * (pos[:, None] == neg[None])).mean()), 3),
           detecta=f'{int((pos > u).sum())}/{len(pos)}', falsas=f'{int((neg > u).sum())}/{len(neg)}')
json.dump(res, open(S / 'resultados.json', 'w'), indent=1)
with open(S / 'puntajes.csv', 'w', newline='', encoding='utf-8-sig') as fh: csv.writer(fh).writerows([('grupo', 'foto', 'area_humedad')] + puntajes)
print('RESULTADO fuera de partición:', json.dumps(res), flush=True)
