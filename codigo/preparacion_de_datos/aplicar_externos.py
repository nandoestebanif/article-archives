"""Aplica a las fotos del barrio los modelos entrenados con datos externos (runs_local/).

juntas: en muros de ladrillo visto, segmenta el mortero y mide
        - espesor de junta horizontal (mediana de los tramos verticales de mortero)
        - hilada (distancia entre centros de juntas horizontales)
        → junta/hilada no depende de la escala; con escala (láser o hilada de 12,6 cm) da mm.
bfdd:   en las fotos de patologías de campo, % del muro con mancha/escurrimiento (2), ampolla/pintura (3),
        tarrajeo desprendido (4), mancha oscura (5) → puntaje por foto y AUC humedad vs sanos.

Uso (.venv_gpu, desde Para_Colab):  python aplicar_externos.py juntas <carpeta_img> <carpeta_mask_elementos> <salida>
                                    python aplicar_externos.py bfdd <salida>
"""
import sys, json, csv, os
from pathlib import Path
import numpy as np, cv2, torch
import segmentation_models_pytorch as smp

AQUI = Path(__file__).parent; dev = os.environ.get('DEV', 'cuda')
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
leer = lambda p, f=1: cv2.imdecode(np.fromfile(str(p), np.uint8), f)

def cargar(nombre):
    ck = torch.load(AQUI / 'runs_local' / nombre / 'best.pt', map_location=dev)
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=ck['nc']); m.load_state_dict(ck['model'])
    return m.to(dev).eval(), ck['nc']

@torch.no_grad()
def predecir(m, nc, bgr, lado=None):
    if lado:
        e = lado / max(bgr.shape[:2]); bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB); H, W = rgb.shape[:2]
    x = cv2.copyMakeBorder(rgb, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT)
    x = torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))[None].to(dev)
    with torch.autocast('cuda', enabled=dev == 'cuda'):
        o = m(x).float() + torch.flip(m(torch.flip(x, (3,))).float(), (3,))
    o = o[0, :, :H, :W]
    return (torch.sigmoid(o[0] / 2) .cpu().numpy(), bgr) if nc == 1 else ((o / 2).softmax(0).cpu().numpy(), bgr)

def tramos(binario_1d):
    """longitudes de los tramos de 1 consecutivos"""
    d = np.diff(np.r_[0, binario_1d.astype(np.int8), 0]); ini, fin = np.where(d == 1)[0], np.where(d == -1)[0]
    return fin - ini, (ini + fin) / 2

def medir_juntas(mortero, muro):
    """espesor de junta horizontal y periodo de hilada, en px, por columnas dentro del muro"""
    H, W = mortero.shape; esp, hil = [], []
    for x in range(0, W, max(2, W // 150)):
        col = muro[:, x]
        if col.mean() < 0.3: continue
        mo = mortero[:, x] & col
        L, c = tramos(mo)
        ok = (L >= 2) & (L < H / 8)
        if ok.sum() < 3: continue
        esp += list(L[ok]); cs = c[ok]; dif = np.diff(cs)
        if len(dif): hil += list(dif[(dif > 3 * np.median(L[ok]))])
    if len(esp) < 20 or len(hil) < 10: return None
    hil = np.array(hil); med = np.median(hil); hil = hil[np.abs(hil - med) < 0.35 * med]   # quita saltos de 2 hiladas
    return dict(junta_px=float(np.median(esp)), junta_p25=float(np.percentile(esp, 25)), junta_p75=float(np.percentile(esp, 75)),
                hilada_px=float(np.median(hil)), cv_hilada=float(np.std(hil) / np.mean(hil)), n=len(esp))

if __name__ == '__main__':
    modo = sys.argv[1]
    if modo == 'juntas':
        sys.path.insert(0, str(AQUI)); from copypaste_elementos import es_ladrillo; import medidas_elementos as me
        img_dir, mk_dir, sal = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]); sal.mkdir(parents=True, exist_ok=True)
        escalas = json.load(open(sys.argv[5])) if len(sys.argv) > 5 else {}         # {foto: mm_px láser}
        m, nc = cargar('juntas'); filas = []
        for p in sorted(img_dir.glob('*.jpg')):
            bgr = leer(p); mk = cv2.imread(str(mk_dir / f'{p.stem}.png'), 0)
            if mk is None or not es_ladrillo(bgr, mk, 0.35): continue
            muro = mk == 1
            prob, _ = predecir(m, nc, bgr)
            mort = (prob > 0.5) & muro
            r = medir_juntas(mort, muro)
            if not r: continue
            col = me.ladrillo_color(bgr, muro)
            r.update(foto=p.stem, junta_sobre_hilada=round(r['junta_px'] / r['hilada_px'], 3),
                     hilada_color_px=round(col['hilada_px'], 1) if col else '')
            if p.stem in escalas:
                e = escalas[p.stem]; r.update(mm_px=round(e, 2), junta_mm=round(r['junta_px'] * e, 1), hilada_cm=round(r['hilada_px'] * e / 10, 1))
            filas.append(r)
            o = bgr.copy(); o[mort] = (0.4 * o[mort] + 0.6 * np.array((255, 255, 0))).astype(np.uint8)
            cv2.imencode('.jpg', o, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tofile(str(sal / f'{p.stem}.jpg'))
        campos = list(dict.fromkeys(k for f in filas for k in f))
        with open(sal / 'juntas.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=campos); w.writeheader(); w.writerows(filas)
        print(len(filas), 'muros de ladrillo medidos')
    else:
        sal = Path(sys.argv[2]); sal.mkdir(parents=True, exist_ok=True)
        base = AQUI.parent / 'Data' / 'Etapa3_Patologias'
        grupos = {'humedad': base / 'humedad', 'acero': base / 'oxidacion_acero_expuesto', 'sanos': base / 'sanos_y_confusores', 'grietas': base / 'grietas'}
        m, nc = cargar('bfdd'); filas = []
        COL = {1: (61, 61, 245), 2: (191, 36, 169), 3: (13, 79, 174), 4: (36, 179, 83), 5: (0, 253, 203)}
        for g, d in grupos.items():
            for p in sorted(q for q in d.rglob('*') if q.suffix.lower() in ('.jpg', '.jpeg', '.png')):
                prob, bgr = predecir(m, nc, leer(p), lado=1024)
                cls = prob.argmax(0)
                # BFDD no tiene ladrillo visto: en ladrillo rojo da falsas manchas → se excluyen esos píxeles
                hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
                rojo = (((hsv[..., 0] < 18) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 55) & (hsv[..., 2] > 50))
                rojo = cv2.morphologyEx(rojo.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)) > 0
                nr = ~rojo
                r = dict(grupo=g, foto=p.stem, **{f'c{c}': round(float((cls == c).mean()), 4) for c in range(1, 6)},
                         **{f'nr{c}': round(float(((cls == c) & nr).sum() / max(nr.sum(), 1)), 4) for c in range(1, 6)},
                         **{f'max{c}': round(float(cv2.blur(prob[c], (31, 31)).max()), 3) for c in range(1, 6)})
                filas.append(r)
                o = bgr.copy()
                for c, col in COL.items(): o[cls == c] = (0.45 * o[cls == c] + 0.55 * np.array(col)).astype(np.uint8)
                cv2.imencode('.jpg', np.hstack([bgr, o]), [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tofile(str(sal / f'{g}__{p.stem}.jpg'))
        with open(sal / 'bfdd_campo.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
        # AUC humedad vs sanos con distintos puntajes
        def auc(pos, neg):
            pos, neg = np.array(pos), np.array(neg); return float(((pos[:, None] > neg[None]) + 0.5 * (pos[:, None] == neg[None])).mean())
        H_ = [f for f in filas if f['grupo'] == 'humedad']; N_ = [f for f in filas if f['grupo'] == 'sanos']
        for nombre, fn in (('sin ladrillo 3+4+5', lambda f: f['nr3'] + f['nr4'] + f['nr5']), ('sin ladrillo 2+3+4+5', lambda f: f['nr2'] + f['nr3'] + f['nr4'] + f['nr5']),
                           ('sin ladrillo 4', lambda f: f['nr4']), ('sin ladrillo 4+5', lambda f: f['nr4'] + f['nr5']),
                           ('area 2+3+5', lambda f: f['c2'] + f['c3'] + f['c5']), ('area 5', lambda f: f['c5']), ('area 2', lambda f: f['c2']),
                           ('area 3', lambda f: f['c3']), ('max 2/3/5', lambda f: max(f['max2'], f['max3'], f['max5']))):
            sc_h = np.array([fn(f) for f in H_]); sc_n = np.array([fn(f) for f in N_]); u = np.percentile(sc_n, 90)
            print(f'AUC humedad vs sanos [{nombre}]: {auc(sc_h, sc_n):.2f} | con umbral = p90 de sanos: detecta {(sc_h > u).sum()}/{len(sc_h)} humedad, falsas alarmas {(sc_n > u).sum()}/{len(sc_n)}')
