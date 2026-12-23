"""Servidor de la app de EVALUACIÓN (App_Android, sabor "evaluacion").

La app manda cada foto y recibe lo que el modelo puede decir de ella, ya ordenado por los ítems de la ficha
(los mismos códigos que App_Android/.../Catalogo.kt). Lo que el modelo NO puede ver lo llena el inspector en la app.

  GET  /                        → estado y versión de los modelos
  POST /v1/fachada              → cuerpo = JPEG de la fachada completa de frente
         elementos (v13d) + medidas por módulo de ladrillo + reglas E.030/E.070 + grietas + humedad
  POST /v1/acercamiento?tipo=grieta|humedad|acero|otro   → cuerpo = JPEG de un acercamiento
         grietas (forma, elemento, largo), humedad (% del área) y acero expuesto

Cada ítem: {"valor": texto, "estado": ok|revisar|problema|nd|info, "porque": texto}
Uso (.venv_gpu, desde Para_Colab):  python servidor_evaluacion.py [puerto]     (por defecto 8000)
Para probar sin GPU (p. ej. mientras entrena):  python servidor_evaluacion.py 8000 --cpu
"""
import re
import gzip
import io, os, sys, json, base64, threading, csv, time, hashlib
if '--cpu' in sys.argv:          # antes de importar torch; en Windows "CUDA_VISIBLE_DEVICES= python" no basta
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'; sys.argv.remove('--cpu')
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import numpy as np, cv2, torch
from PIL import Image, ImageOps
import segmentation_models_pytorch as smp

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import medir_por_ladrillo as mp, grietas_por_elemento as ge, ficha_vivienda as fv, conteo_elementos as ce, elementos_v13d as ev
import acero_app, usuarios
from hallazgos import hallazgos_de

VERSION = 'evaluacion-0.5 · elementos DINOv2 v13d (5 particiones, sin fuga) · grietas DeepLabV3+ effb3 · humedad Civil v2 (fold 0) · acero U-Net v1+v2 (promedio)'
MOD_CM = (24.5, 25.5)            # King Kong 23 cm + junta 1,5–2,5 cm (el inspector puede mandar el suyo: ?modulo=24.6)
GPU = threading.Lock()           # un análisis a la vez

print('cargando modelos en', ge.dev, '…', flush=True)
ELEM = ev.cargar()                # v13d; el híbrido v9 era mp.cargar_hibrido()
if ELEM[1] is None: VERSION = VERSION.replace('v13d (5 particiones, sin fuga)', ELEM[0].variante)
GRIETAS = ge.cargar_grietas()
ACERO = acero_app.cargar(ge.dev)
HUM = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
HUM.load_state_dict(torch.load(AQUI / 'runs_local' / 'humedad_civil_v2' / 'fold0.pt', map_location=ge.dev)['model'])
HUM = HUM.to(ge.dev).eval()
# umbral por foto = p90 del área que el modelo marca en fotos SANAS de campo (mismo criterio que la validación: 7/65 falsas alarmas)
_sanas = [float(f['area_humedad']) for f in csv.DictReader(open(AQUI / 'runs_local' / 'humedad_civil_v2' / 'puntajes.csv', encoding='utf-8-sig')) if f['grupo'] == 'sana']
UMBRAL_HUM = float(np.percentile(_sanas, 90)) if _sanas else 0.01
print('listo · umbral de humedad por foto', round(UMBRAL_HUM, 4), flush=True)

# ---------------------------------------------------------------- utilidades
def it(valor, estado, porque=''):
    return dict(valor=str(valor), estado=estado, porque=porque)

def banda(v, ok, problema, mayor_es_mejor=True):
    """tamizaje con zona intermedia: la zona dudosa la decide el inspector con wincha"""
    if mayor_es_mejor: return 'ok' if v >= ok else ('problema' if v <= problema else 'revisar')
    return 'ok' if v <= ok else ('problema' if v >= problema else 'revisar')

def regla(R, k, si, no):
    v = R.get(k)
    if v is None: return it('no determinable', 'nd', R.get(k + '_porque', ''))
    return it(si if v else no, 'problema' if v else 'ok', R.get(k + '_porque', ''))

def ladrillo_visto(bgr, seg, minimo=0.35):
    k = seg == ce.MURO
    if k.sum() < 1000: return False
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[k]
    return float((((hsv[:, 0] < 18) | (hsv[:, 0] > 165)) & (hsv[:, 1] > 55) & (hsv[:, 2] > 50)).mean()) > minimo

@torch.no_grad()
def humedad(rgb):
    e = 1024 / max(rgb.shape[:2]); x = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else rgb
    H, W = x.shape[:2]; t = cv2.copyMakeBorder(x, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT)
    t = torch.from_numpy(((t.astype(np.float32) / 255 - ge.MEAN) / ge.STD).transpose(2, 0, 1))[None].to(ge.dev)
    with torch.autocast('cuda', enabled=ge.dev == 'cuda'):
        o = torch.sigmoid(HUM(t).float()) + torch.sigmoid(HUM(torch.flip(t, (3,))).float()).flip(3)
    p = ((o / 2)[0, 0, :H, :W].cpu().numpy() > 0.5).astype(np.uint8)
    return cv2.resize(p, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)

# Umbral de la grieta. 0,70 = prudente (22/24 con grieta, 6/65 falsas). 0,50 = sensible (23/24 y 10/65 en las mismas fotos de Lima, 15-dic);
# por debajo de 0,50 no gana ninguna grieta más y suben las falsas. Cambiar sin tocar el código: variable de entorno SOCIS_GRIETAS_UMBRAL.
UMBRAL_GRIETAS = float(os.environ.get('SOCIS_GRIETAS_UMBRAL') or 0.5)

def grietas_probadas(rgb, lado=1536, area_min=0.0005):
    """1536 px, umbral 0,7 y mancha mayor >= 0,05 % de la foto. Medido 14-dic: 22/24 con grieta y 6/65 falsas
    (a 768 px: 20/24 y 11/65). El tamaño se eligió mirando esas mismas fotos."""
    e = min(1, lado / max(rgb.shape[:2])); x = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA); H, W = x.shape[:2]
    t = cv2.copyMakeBorder(x, 0, max(0, 512 - H), 0, max(0, 512 - W), cv2.BORDER_REFLECT_101)
    mk = ge.grietas(GRIETAS, t, umbral=UMBRAL_GRIETAS)[:H, :W].copy(); n, _, st, _ = cv2.connectedComponentsWithStats(mk)
    if n <= 1 or st[1:, cv2.CC_STAT_AREA].max() / mk.size < area_min: mk[:] = 0
    return mk

def leer(jpeg, lado=None):
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(jpeg))).convert('RGB'); rgb = np.array(im)
    if lado and max(rgb.shape[:2]) > lado:
        e = lado / max(rgb.shape[:2]); rgb = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    return rgb

def png64(bgr, lado=1600):
    e = lado / max(bgr.shape[:2]); o = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else bgr
    return base64.b64encode(cv2.imencode('.jpg', o, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]).decode()

def capa(bgr, seg, grietas, hum, ace=None):
    COL = {1: (80, 40, 230), 2: (0, 215, 255), 3: (230, 60, 150), 4: (0, 140, 255), 5: (60, 200, 30), 6: (230, 60, 30)}
    o = bgr.copy()
    if seg is not None:
        for k, c in COL.items(): o[seg == k] = (0.72 * o[seg == k] + 0.28 * np.array(c)).astype(np.uint8)
    if hum is not None and hum.any():
        cs, _ = cv2.findContours(hum, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(o, cs, -1, (255, 255, 0), max(2, max(o.shape[:2]) // 500))
    if ace is not None and ace.any():
        cs, _ = cv2.findContours(ace, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(o, cs, -1, (255, 255, 255), max(3, max(o.shape[:2]) // 350))
    if grietas is not None: o[cv2.dilate(grietas, np.ones((5, 5), np.uint8)) > 0] = (0, 0, 255)
    return o

def resumen_grietas(gs):
    if not gs: return it('no se detectan', 'ok', 'Modelo de grietas (1536 px, umbral 0,7). Falta validarlo con fotos nuevas.')
    from collections import Counter
    formas = ', '.join(f'{n} {f}' for f, n in Counter(g['forma'] for g in gs).most_common())
    elems = ', '.join(f'{n} en {e}' for e, n in Counter(g['elemento'] for g in gs).most_common())
    graves = [g for g in gs if g['forma'] in ('diagonal', 'escalonada', 'en X') and g['elemento'] in ('muro', 'columna', 'banda', 'encuentro columna–muro')]
    largo = sum(g.get('largo_cm', 0) for g in gs)
    txt = f'{len(gs)} grieta(s): {formas} · {elems}' + (f' · largo total ≈ {largo:.0f} cm' if largo else '')
    return it(txt, 'problema' if graves else 'revisar',
              'Diagonales, escalonadas o en X en muros/columnas sugieren esfuerzo estructural: las revisa el ingeniero.' if graves
              else 'Grietas verticales u horizontales: pueden ser del tarrajeo o del encuentro columna–muro; confirmar en campo.')

def resumen_humedad(h, region=None):
    if region is not None and region.any(): frac = float((h & region).sum() / region.sum())
    else: frac = float(h.mean())
    det = frac > UMBRAL_HUM
    return it(f'{"sí" if det else "no"} ({100 * frac:.1f} % del área)', 'revisar' if det else 'ok',
              'Modelo de humedad orientativo, entrenado con pocas fotos: se le escapan casos. Confirmar a la vista.'), frac

def resumen_acero(a, donde):
    n = cv2.connectedComponents(a)[0] - 1
    if not n:
        return it('no se detecta', 'ok', 'Modelo orientativo: las varillas finas o lejanas se le escapan. Confirmar a la vista.')
    return it(f'posible acero a la vista ({n} zona(s), contorno blanco)', 'revisar',
              'Modelo orientativo (U-Net): confirma si es varilla y si hay pérdida de sección.' + donde)

def revisar_columnas(cols, bgr):
    """17-dic (las medidas «salían raras»): marca las columnas cortadas por el borde de la foto y la de esquina que muestra
    también su costado (foto de costado). Se muestran, pero no entran en el «cumple / no cumple».
    (Probado: llevar el borde al borde más fuerte de la foto no sirve: junto a una puerta oscura salta al marco.)"""
    if not cols: return
    W = bgr.shape[1]
    for c in cols:
        if c['x0'] <= 0.01 * W or c['x1'] >= 0.99 * W: c['nota'] = 'cortada por el borde'
    # (17-dic: se quitó la regla de «esquina»: con la foto de la wincha marcaba como esquina una columna real de 45 cm)


def medir_con_marcas(d):
    """17-dic: el inspector corrige a mano las esquinas de 1 o 2 marcas en la app. d = {marcas: [[[x, y] x4], ...],
    columnas: [{x0, x1, y}]} en píxeles de la foto analizada. Devuelve el ancho de cada columna y el largo de cada paño.
    Con 2 marcas separadas: la escala horizontal (cm/px) de cada marca, con 1/escala lineal a lo largo de la foto (así cambia
    en una pared vista en perspectiva) y el largo integrado. NO la homografía completa: con esquinas puestas con el dedo
    (±2 px en una marca de 20 px) la homografía llegaba a dar 5 veces el valor; esta interpolación queda en ±15 %."""
    import marca_plano
    ms = [marca_plano._ordenar_geom(np.asarray(m, np.float64).reshape(4, 2)).astype(np.float64) for m in d['marcas']][:4]
    if not ms: raise ValueError('sin marcas')
    def escala_x(q):            # cm por px en horizontal: 20 cm / ancho promedio (borde de arriba y de abajo)
        return 20.0 / ((np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2), float(q[:, 0].mean())
    esc = sorted((escala_x(q) for q in ms), key=lambda e: e[1])
    lados = [float(np.mean([np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)])) for q in ms]
    (s1, c1), (s2, c2) = esc[0], esc[-1]
    interp = len(ms) >= 2 and (c2 - c1) >= 5 * max(lados)
    if interp:
        B = (1 / s2 - 1 / s1) / (c2 - c1); A = 1 / s1 - B * c1
    else:
        k = 20.0 / max(lados)
    def largo(x0, x1):
        if not interp: return (x1 - x0) * k
        u0, u1 = A + B * x0, A + B * x1
        if u0 <= 0 or u1 <= 0: return float('nan')                 # fuera de lo que las marcas permiten estimar
        return (x1 - x0) / u0 if abs(B) < 1e-12 else float(np.log(u1 / u0) / B)
    cols = sorted(d.get('columnas', []), key=lambda c: c['x0'])
    def cm(v): return round(float(v), 1) if np.isfinite(v) else None       # None: fuera de lo que se puede estimar
    out_c = [dict(x0=c['x0'], x1=c['x1'], cm=cm(largo(c['x0'], c['x1']))) for c in cols]
    out_m = [dict(x0=a['x1'], x1=b['x0'], cm=cm(largo(a['x1'], b['x0']))) for a, b in zip(cols, cols[1:]) if b['x0'] > a['x1']]
    modo = (f'{len(ms)} marcas: perspectiva corregida' if interp else
            '1 marca: escala única' if len(ms) == 1 else 'las marcas están muy juntas: escala de la más grande')
    return dict(ok=True, modo=modo, perspectiva=interp, columnas=out_c, muros=out_m,
                marcas=[[[round(float(x), 1), round(float(y), 1)] for x, y in q] for q in ms], lado_px=lados)


# ---------------------------------------------------------------- análisis
def fachada(jpeg, mod_cm=MOD_CM):
    t0 = time.time()
    rgb = leer(jpeg, 4000); bgr = rgb[:, :, ::-1].copy()
    with GPU:
        seg = ev.elementos(ELEM, rgb)                       # con este se calculan las reglas y medidas
        vista = ev.limpio(ELEM, rgb)                        # bordes limpios: lo que se ve y se corrige
        if vista is None: vista = seg
        mk2 = grietas_probadas(rgb); hum = humedad(rgb); ace = acero_app.acero(ACERO, rgb, ge.dev)
    mk = cv2.resize(mk2, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
    I = {}
    completa, motivo = fv.fachada_completa(seg)
    visto = ladrillo_visto(bgr, seg)
    ind = ce.indicadores(seg)
    R = fv.reglas(seg)
    res = mp.medir(bgr, seg, mod_cm) if visto else dict(modulo=None, columnas=[], muros=[])
    m = res.get('modulo'); mm_px = 10 * np.mean(mod_cm) / m['modulo_px'] if m else None
    try:                                    # escala con la marca impresa de 20 cm (marca_escala.py, 16-dic)
        import marca_escala; marca = marca_escala.escala(bgr)
    except Exception: marca = None
    ms_plano = None                         # 16-dic noche: solo cuentan las marcas con NUESTRO dibujo (descarta las viejas del 5-nov)
    try:
        import marca_plano; ms_plano = marca_plano.validas(bgr)
        if ms_plano:
            L = ms_plano[0]['lado_px']
            marca = dict(mm_px=200.0 / L, lado_px=L, centro=ms_plano[0]['centro'], n=len(ms_plano), obl=marca_plano.oblicuidad(ms_plano[0]),
                         esquinas=[[round(float(x), 1), round(float(y), 1)] for x, y in ms_plano[0]['esquinas']])
        else: marca = None
    except Exception: ms_plano = None       # sin cv2.aruco: queda marca_escala como antes
    mm_ladrillo = mm_px
    if marca and not mm_px: mm_px = marca['mm_px']      # sin ladrillo visible: la marca da la escala (alturas, vigas, grietas)
    plano = None                            # 16-dic noche: 2+ marcas en la MISMA pared -> homografía (corrige la perspectiva)
    try:
        pl = None
        if ms_plano and len(ms_plano) >= 2: pl = marca_plano.homografia(ms_plano); pl['marcas'] = ms_plano
        if pl and pl['n_marcas'] >= 2:
            ms = pl['marcas']; Lmax = ms[0]['lado_px']; Lmin = min(x['lado_px'] for x in ms)
            sep = max(np.hypot(a['centro'][0] - b['centro'][0], a['centro'][1] - b['centro'][1]) for a in ms for b in ms)
            if sep >= 5 * Lmax and pl['err_px_max'] <= max(1.5, 0.05 * Lmin): plano = pl     # separadas y en un mismo plano
    except Exception: plano = None
    if plano is not None:                   # columnas y paños con la homografía (±5 %), con o sin ladrillo visible
        try:
            cs = mp.columnas(seg); r = marca_plano.columnas_cm(plano['H'], cs)
            if r['columnas']:
                res['columnas'], res['muros'] = r['columnas'], r['muros']
                res['fila'] = int(np.median([(c['y0'] + c['y1']) / 2 for c in cs]))
            if not mm_ladrillo:
                cx, cy = np.mean([x['centro'] for x in plano['marcas']], 0); mm_px = marca_plano.mm_px_local(plano['H'], cx, cy)
        except Exception: plano = None
    if marca and plano is None and not res['columnas']:  # sin ladrillo: columnas y paños medidos con la marca (±8 %), 16-dic
        try:
            cs = mp.columnas(seg); k = marca['mm_px'] / 10
            rango = lambda px: [round(px * k * 0.92, 1), round(px * k * 1.08, 1)]
            res['columnas'] = [dict(x0=round(c['izq']), x1=round(c['der']), ancho_px=round(c['ancho']), cm=rango(c['ancho'])) for c in cs]
            res['muros'] = [dict(x0=round(a['der']), x1=round(b['izq']), px=round(b['izq'] - a['der']), cm=rango(b['izq'] - a['der'])) for a, b in zip(cs, cs[1:]) if b['izq'] - a['der'] > 0]
            if cs: res['fila'] = int(np.median([(c['y0'] + c['y1']) / 2 for c in cs]))
        except Exception: pass

    revisar_columnas(res['columnas'], bgr)      # 17-dic: columnas cortadas por el borde o de esquina fuera del veredicto
    # --- datos generales
    n_pisos = ind.get('pisos') or R['n_pisos']      # auditoría 17-dic: ind['pisos'] acierta 91 % frente a 88 % de R['n_pisos']
    I['A6'] = it(n_pisos, 'info', 'Conteo por vigas y filas de ventanas.') if completa \
        else it('no determinable', 'nd', f'La foto no muestra la fachada completa ({motivo}): toma otra con techo y base.')
    I['A9'] = it('ladrillo visto' if visto else 'tarrajeada / pintada', 'info',
                 'Por color del muro detectado. Si está tarrajeada, el confinamiento y las columnas los confirma el inspector.')
    # --- escala
    if marca or plano is not None:
        if plano is not None:
            I['S1'] = it(f"{plano['n_marcas']} marcas de 20 cm: perspectiva corregida" + (f" · por ladrillo: {mm_ladrillo:.2f} mm/px" if mm_ladrillo else ''),
                         'info', 'Columnas y paños medidos sobre el plano de la pared que forman las marcas.')
        else:
         I['S1'] = it(f"marca de 20 cm: {marca['lado_px']:.0f} px → {marca['mm_px']:.2f} mm/px" + (f" · por ladrillo: {mm_ladrillo:.2f} mm/px" if mm_ladrillo else ''),
                     'info', 'Con la marca más grande de la foto' + (f" ({marca['n']} marcas encontradas)" if marca['n'] > 1 else '') + '. Vale en el plano de la marca.')
         if marca.get('obl', 1.0) > 1.10:      # foto de costado (>~20°, antes 1,16): con una sola marca las columnas lejanas salen mal
            I['S1'] = it(I['S1']['valor'], 'revisar',
                         'Foto tomada de costado: toma la foto más de frente o pega una 2.ª marca en el otro extremo de la pared.')
    else:
     I['S1'] = it(f"{m['modulo_px']:.0f} px por ladrillo+junta ({m['n_juntas']} juntas) → {mm_px:.2f} mm/px", 'info',
                 f'Módulo {np.mean(mod_cm):.1f} cm') if m else \
        it('sin escala', 'nd', 'Sin ladrillo visto no hay escala: agrega la foto con regla de 1 m o A4, o mide con wincha.')
    # --- elementos y confinamiento
    I['C1'] = it(f"{ind['ejes_columna']} ejes", 'info', 'Ejes de columna en la fachada principal (acierta 7 de 11 con columnas visibles): confirmar.')
    if res['columnas']:
        validas = [c for c in res['columnas'] if not c.get('nota')]
        txt = ' · '.join(f"≈ {np.mean(c['cm']):.0f}" + (f" ({c['nota']})" if c.get('nota') else '') for c in res['columnas']) + ' cm'
        if validas:
            peor = min(float(np.mean(c['cm'])) for c in validas)
            raras = [c for c in validas if not 12 <= float(np.mean(c['cm'])) <= 60]
            if raras:      # 17-dic: < 12 cm o > 60 cm no son anchos de columna de estas casas: la escala o el contorno fallaron
                I['C2'] = it(txt, 'revisar', 'Medida dudosa: algún ancho salió fuera de lo posible (12 a 60 cm). Mida una columna con wincha.')
            else:
                I['C2'] = it(txt, banda(peor, 18, 12), 'E.070 (D.S. 011-2006) 7.2.5: peralte mínimo 15 cm. Tamizaje (error ±3 cm): ≥ 18 cumple · 13–17 dudoso · ≤ 12 no cumple.')
        else:
            I['C2'] = it(txt, 'revisar', 'Solo se ven columnas cortadas por el borde o de esquina: mida una con wincha.')
    else:
        I['C2'] = it('no determinable', 'nd', 'Sin escala o sin columnas visibles: medir con wincha.')
    if res['muros']:
        L = max(float(np.mean(mu['cm'])) for mu in res['muros'])
        I['C3'] = it(' · '.join(f"{mu['cm'][0] / 100:.2f}–{mu['cm'][1] / 100:.2f}" for mu in res['muros']) + ' m', banda(L, 450, 550, False),
                     'E.070 (D.S. 011-2006) 7.2.1 b): columnas a no más de 5 m ni de 2 veces la distancia entre vigas. Tamizaje: ≤ 4,5 m cumple · 4,6–5,4 dudoso · ≥ 5,5 no cumple.')
    else:
        I['C3'] = it('no determinable', 'nd', 'Hace falta escala y dos columnas visibles.')
    # auditoría 17-dic: la regla del % confinado daba 0 % en casi todas las casas (también confinadas) y la de columnas sin viga
    # daba alarmas falsas (la columna sale en pedazos): ya no se juzgan solas; la app las saca del paso a paso (columnas + vigas)
    I['C4'] = it('no determinable', 'nd', 'Se revisa en el paso a paso de Elementos: columnas a los dos lados y viga arriba.')
    if completa and R.get('columna_sin_viga') is not None:
        I['C5'] = it('posible columna que no llega a la viga' if R['columna_sin_viga'] else 'todas llegan a una viga', 'info', R.get('columna_sin_viga_porque', ''))
    else:
        I['C5'] = it('no determinable', 'nd', 'Se revisa en el paso a paso de Elementos (vigas por piso).')
    lv = fv.niveles(fv.fachada_principal(seg))
    if mm_px and lv:
        pe = float(np.median([b - a for a, b in lv])) * mm_px / 10
        I['C6'] = it(f'≈ {pe:.0f} cm', 'info', 'Espesor visible de la banda (viga o losa). Solo indicativo.')
    else:
        I['C6'] = it('no determinable', 'nd', 'Sin escala o sin vigas visibles.')
    h = [p['alto'] * mm_px / 1000 for p in R['pisos']] if (mm_px and R.get('pisos')) else []
    if completa and h and all(1.8 <= x <= 3.6 for x in h):          # auditoría 17-dic: solo alturas posibles y con la fachada completa
        I['C7'] = it(' · '.join(f'P{i} {x:.2f}' for i, x in enumerate(h, 1)) + ' m (libre)', 'info', 'Altura libre por piso entre vigas.')
    elif h:
        I['C7'] = it('no determinable', 'nd', 'La altura salió fuera de lo posible o la foto no muestra la fachada completa: mídala con wincha.')
    else:
        I['C7'] = it('no determinable', 'nd', 'Sin escala o sin límites de pisos visibles.')
    # --- irregularidades
    I['D1'] = regla(R, 'piso_blando', 'posible piso blando', 'no se observa')
    I['D2'] = regla(R, 'volado', 'posible piso superior más ancho', 'no se observa')
    if I['D2']['estado'] == 'problema': I['D2']['estado'] = 'revisar'     # auditoría 17-dic: cercos y laderas daban volados falsos
    I['D3'] = regla(R, 'discontinuidad', 'columnas sin continuidad abajo', 'no se observa')
    I['D4'] = regla(R, 'columna_corta', 'posible columna corta', 'no se observa')
    if R.get('parapeto'):
        I['D5'] = it('parapeto ' + ('con columnetas' if R.get('parapeto_arriostrado') else 'sin columnetas visibles'),
                     'ok' if R.get('parapeto_arriostrado') else 'revisar', R.get('parapeto_porque', '') + ' · E.070 9.3.7')   # el muro bajo una calamina se confundía
    else:
        I['D5'] = it('no se observa parapeto', 'info', R.get('parapeto_porque', ''))
    if not completa:      # auditoría 17-dic: con la foto cortada salían volados y pisos blandos falsos
        for k in ('D1', 'D2', 'D3', 'D4', 'D5'):
            I[k] = it('no determinable', 'nd', f'La foto no muestra la fachada completa ({motivo}).')
    # --- patologías
    gs = ge.analizar(mk2, cv2.resize(seg, (mk2.shape[1], mk2.shape[0]), interpolation=cv2.INTER_NEAREST),
                     mm_px * max(rgb.shape[:2]) / max(mk2.shape[:2]) if mm_px else None)
    I['F1'] = resumen_grietas(gs)
    I['F2'], frac_h = resumen_humedad(hum)   # % de TODA la foto, como se fijó el umbral
    I['F3'] = resumen_acero(ace, ' En la fachada completa las varillas se ven muy chicas: toma un acercamiento.')
    print(f'fachada analizada en {time.time() - t0:.0f} s · {len(gs)} grietas · pisos {n_pisos}', flush=True)
    e = min(1.0, 1600 / max(seg.shape[:2]))
    seg_ver = vista
    chica = cv2.resize(seg_ver.astype(np.uint8), None, fx=e, fy=e, interpolation=cv2.INTER_NEAREST) if e < 1 else seg_ver.astype(np.uint8)
    mascara = dict(w=int(chica.shape[1]), h=int(chica.shape[0]), gz=base64.b64encode(gzip.compress(np.ascontiguousarray(chica).tobytes())).decode())
    return dict(version=VERSION, tipo='fachada', imagen=png64(capa(bgr, vista, mk, hum, ace)), base=png64(bgr), hallazgos=hallazgos_de(gs, mk, hum, ace), mascara=mascara, items=I,
                fachada_completa=completa, motivo=motivo, grietas=gs, humedad_frac=frac_h,
                medidas=dict(mm_px=mm_px, columnas=res['columnas'], muros=res['muros'], ancho=int(rgb.shape[1]), alto=int(rgb.shape[0]), fila=res.get('fila'),   # 16-dic: la app dibuja
                             marca=dict(centro=[int(marca['centro'][0]), int(marca['centro'][1])], lado_px=float(marca['lado_px']), mm_px=float(marca['mm_px']),
                                            esquinas=marca.get('esquinas')) if marca else None),   # lo medido sobre la foto
                aviso='Borrador automático: cada valor lo confirma o corrige el inspector en la app.')

def acercamiento(jpeg, tipo):
    t0 = time.time()
    grande = leer(jpeg, 1600)        # el acero se mide a 1024; lo demás a 768, como se probó
    rgb = leer(jpeg, 768); bgr = rgb[:, :, ::-1].copy()
    with GPU:
        seg = ev.elementos(ELEM, rgb); mk = cv2.resize(grietas_probadas(grande), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
        hum = humedad(rgb); ace = acero_app.acero(ACERO, grande, ge.dev)
    ace = cv2.resize(ace, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
    gs = ge.analizar(mk, seg, None)
    I = {'F1': resumen_grietas(gs)}
    I['F2'], frac_h = resumen_humedad(hum)
    I['F3'] = resumen_acero(ace, '')
    print(f'acercamiento ({tipo}) en {time.time() - t0:.0f} s · {len(gs)} grietas', flush=True)
    return dict(version=VERSION, tipo=tipo, imagen=png64(capa(bgr, None, mk, hum, ace)), base=png64(bgr), hallazgos=hallazgos_de(gs, mk, hum, ace), items=I, grietas=gs, humedad_frac=frac_h)

# ---------------------------------------------------------------- HTTP
# Claves para exponer el servidor por internet: Para_Colab/clave.txt, UNA POR LÍNEA (letras y números), una por ingeniero.
# Se relee en cada pedido: borrar una línea corta a esa persona sin reiniciar. Si el archivo existe, toda ruta empieza con /<clave>/
# (en la app: servidor = https://direccion/<clave>). Archivo vacío = no entra nadie. Sin archivo: red local, sin clave.
_F_CLAVES = AQUI / 'clave.txt'
def claves():
    if not _F_CLAVES.exists(): return None
    return {re.sub(r'[^A-Za-z0-9]', '', l) for l in _F_CLAVES.read_text(encoding='utf-8-sig').splitlines()} - {''}

MAX_CUERPO = 40_000_000

# Cada foto analizada se conserva (para medir y, después, reentrenar). Son fotos de casas: se quedan en esta PC.
CARPETA_FOTOS = Path(os.environ.get('SOCIS_FOTOS') or AQUI / 'fotos_recibidas')

def guardar_foto(jpeg, idfoto, usuario, ruta, consulta):
    """guarda la foto ANTES de analizarla (así no se pierde si el análisis falla); la misma foto no se duplica"""
    try:
        idfoto = re.sub(r'[^A-Za-z0-9_-]', '', idfoto)[:80] or 'sin_id'
        d = CARPETA_FOTOS / time.strftime('%Y-%m-%d'); d.mkdir(parents=True, exist_ok=True)
        base = d / f'{idfoto}_{hashlib.sha1(jpeg).hexdigest()[:8]}'
        base.with_suffix('.jpg').write_bytes(jpeg)
        dato = dict(id=idfoto, usuario=usuario or '', hora=time.strftime('%Y-%m-%d %H:%M:%S'), ruta=ruta,
                    consulta={k: v[0] for k, v in consulta.items()})
        base.with_suffix('.json').write_text(json.dumps(dato, ensure_ascii=False, indent=1), encoding='utf-8')
        return base, dato
    except Exception:
        import traceback; traceback.print_exc(); return None, None

def guardar_respuesta(base, dato, out):
    """añade lo que contestó el modelo (sin la imagen pintada); la máscara sirve para comparar con la corregida"""
    if base is None: return
    try:
        dato['respuesta'] = {k: v for k, v in out.items() if k != 'imagen'}
        base.with_suffix('.json').write_text(json.dumps(dato, ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    except Exception:
        import traceback; traceback.print_exc()

class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        out = json.dumps(obj, ensure_ascii=False, default=float).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)

    def _ruta(self):
        u = urlparse(self.path); ruta = u.path; validas = claves(); self.usuario = None
        if validas is None and usuarios.leer() is None: return ruta, parse_qs(u.query)     # red local, sin control
        _, clave, *resto = ruta.split('/', 2) if ruta.startswith('/') else ('', '')
        if validas and clave in validas: return '/' + (resto[0] if resto else ''), parse_qs(u.query)
        cab = self.headers.get('Authorization', '')
        if cab.startswith('Basic '):
            try:
                nombre, _, contra = base64.b64decode(cab[6:]).decode('utf-8').partition(':')
                if usuarios.valido(nombre, contra):
                    self.usuario = nombre.strip().lower(); return ruta, parse_qs(u.query)
            except (ValueError, UnicodeDecodeError): pass
        time.sleep(1.0)                                     # frena el probar contraseñas al azar
        return None, {}

    def log_message(self, formato, *args):          # el registro no guarda las claves
        texto = formato % args
        for c in claves() or (): texto = texto.replace(c, c[:2] + '***')
        sys.stderr.write(f'{self.address_string()} {getattr(self, "usuario", None) or "-"} [{self.log_date_time_string()}] {texto}\n')

    def do_GET(self):
        ruta, q = self._ruta()
        if ruta is None: self._json(dict(error='usuario o contraseña incorrectos'), 403); return
        if ruta == '/v1/yo':                                        # quién soy (la app muestra "Usuarios" al administrador)
            self._json(dict(usuario=self.usuario, admin=usuarios.es_admin(self.usuario))); return
        if ruta == '/v1/usuarios':
            if not usuarios.es_admin(self.usuario): self._json(dict(error='solo el administrador'), 403); return
            self._json(dict(usuarios=usuarios.lista())); return
        if ruta == '/editor':                                          # editor para corregir las casas de la ortofoto (abrir como https://…/<CLAVE>/editor)
            ph = AQUI / 'editor_huellas.html'
            if not ph.exists(): self._json(dict(error='falta editor_huellas.html'), 404); return
            cuerpo = ph.read_bytes(); self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(cuerpo))); self.end_headers(); self.wfile.write(cuerpo); return
        if ruta in ('/v1/terreno', '/v1/ortofoto', '/v1/mapa', '/v1/zona'):      # DTM, ortofoto y mapa de calor (terreno.py)
            import terreno
            try:
                if ruta == '/v1/mapa': self._json(terreno.mapa())
                elif ruta == '/v1/zona': self._json(terreno.zona())
                elif ruta == '/v1/ortofoto': self._json(terreno.recorte(float(q['lat'][0]), float(q['lon'][0]), float(q.get('lado', ['50'])[0])))
                else: self._json(terreno.consulta(float(q['lat'][0]), float(q['lon'][0])))
            except (FileNotFoundError, ValueError, KeyError) as ex: self._json(dict(error=str(ex)), 404)
            except Exception as ex:
                import traceback; traceback.print_exc(); self._json(dict(error=str(ex)), 500)
            return
        self._json(dict(estado='listo', version=VERSION, dispositivo=ge.dev))

    def do_POST(self):
        ruta, q = self._ruta()
        if ruta is None: self._json(dict(error='usuario o contraseña incorrectos'), 403); return
        n = int(self.headers.get('Content-Length', 0))
        if not 0 < n <= MAX_CUERPO: self._json(dict(error='foto vacía o demasiado grande'), 413); return
        jpeg = self.rfile.read(n)
        try:
            if ruta == '/v1/usuarios':            # el administrador crea, cambia contraseñas y quita
                if not usuarios.es_admin(self.usuario): self._json(dict(error='solo el administrador'), 403); return
                try:
                    d = json.loads(jpeg.decode('utf-8'))
                    if d['accion'] == 'agregar': usuarios.agregar(d['nombre'], d['contrasena'])
                    elif d['accion'] == 'quitar':
                        if d['nombre'].strip().lower() == self.usuario: raise ValueError('no puedes quitarte a ti mismo')
                        usuarios.quitar(d['nombre'])
                    else: raise ValueError('acción desconocida')
                except (ValueError, KeyError, AttributeError) as ex: self._json(dict(error=str(ex)), 400); return
                print(f'usuarios: {self.usuario} hizo "{d["accion"]}" sobre {d["nombre"]}', flush=True)
                self._json(dict(ok=True, usuarios=usuarios.lista())); return
            if ruta == '/v1/correccion':          # máscara corregida por el inspector (ancho, alto, gzip)
                nombre = re.sub(r'[^A-Za-z0-9_-]', '', q.get('id', [''])[0])[:80]
                if not nombre or not 8 < n < 5_000_000: self._json(dict(error='pedido no válido'), 400); return
                d = AQUI / 'correcciones_app'; d.mkdir(exist_ok=True)
                (d / f'{nombre}_{time.strftime("%Y%m%d_%H%M%S")}.bin').write_bytes(jpeg)
                self._json(dict(ok=True)); return
            if ruta == '/v1/huellas':               # casas corregidas a mano en el editor (solo el administrador)
                if not usuarios.es_admin(self.usuario): self._json(dict(error='solo el administrador'), 403); return
                import terreno
                try: self._json(terreno.guardar_huellas(json.loads(jpeg.decode('utf-8')), self.usuario or '')); return
                except (ValueError, KeyError, TypeError) as ex: self._json(dict(error=str(ex)), 400); return
            if ruta == '/v1/unir':                  # 2 a 4 fotos de una fachada en partes -> una sola imagen (unir.py, 16-dic)
                import unir
                try: self._json(unir.unir(json.loads(jpeg.decode('utf-8'))['fotos'])); return
                except (ValueError, KeyError, TypeError) as ex: self._json(dict(error=str(ex)), 400); return
            if ruta == '/v1/medir':                 # 17-dic: marcas corregidas a mano (1 o 2) -> columnas y paños con la perspectiva
                try: self._json(medir_con_marcas(json.loads(jpeg.decode('utf-8')))); return
                except (ValueError, KeyError, TypeError, IndexError) as ex: self._json(dict(error=str(ex)), 400); return
            if ruta == '/v1/evaluacion':            # resultado de una vivienda, para el mapa de calor
                import terreno
                self._json(terreno.guardar_evaluacion(json.loads(jpeg.decode('utf-8')))); return
            base = dato = None
            if ruta in ('/v1/fachada', '/v1/acercamiento'):
                base, dato = guardar_foto(jpeg, q.get('id', [''])[0], self.usuario, ruta, q)
            if ruta == '/v1/fachada':
                mod = float(q['modulo'][0]) if 'modulo' in q else None
                out = fachada(jpeg, (mod - 0.5, mod + 0.5) if mod else MOD_CM)
            elif ruta == '/v1/acercamiento':
                out = acercamiento(jpeg, q.get('tipo', ['otro'])[0])
            else:
                self._json(dict(error='ruta desconocida'), 404); return
            guardar_respuesta(base, dato, out)
            self._json(out)
        except Exception as ex:
            import traceback; traceback.print_exc()
            self._json(dict(error=str(ex)), 500)

if __name__ == '__main__':
    local = '--local' in sys.argv          # solo 127.0.0.1 (con Tailscale Funnel no hace falta escuchar en la red)
    args = [x for x in sys.argv[1:] if x != '--local']
    puerto = int(args[0]) if args else 8000
    n = claves()
    print(f'escuchando en el puerto {puerto} ({"solo esta PC" if local else "todas las interfaces"}) · '
          f'{"sin claves" if n is None else f"claves en la ruta: {len(n)}"} · usuarios: {len(usuarios.leer() or {})}', flush=True)
    ThreadingHTTPServer(('127.0.0.1' if local else '0.0.0.0', puerto), H).serve_forever()
