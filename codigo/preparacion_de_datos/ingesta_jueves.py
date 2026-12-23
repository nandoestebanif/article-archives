"""Ingesta y congelamiento de las fotos de la salida a campo (jueves 17-dic). Esas fotos son un TEST INDEPENDIENTE: primero se miden, después se entrena.
  python ingesta_jueves.py <carpeta con fotos (p. ej. fotos_recibidas)> [--salida <carpeta>] [--congelar] [--solo-con-usuario]
Qué hace (no modifica ni borra los originales):
  - Calcula el SHA-256 de cada foto y descarta duplicados exactos (por contenido).
  - Marca fotos borrosas (varianza del Laplaciano) y casi duplicadas (hash perceptual) SIN descartarlas: solo avisa.
  - Agrupa por casa (el id de la app es <casa>_<foto>; si no hay id, se usa la carpeta), copia a <salida>/<casa>/ y escribe registro.csv
    (foto, casa, usuario, hora, sha256, borrosa, casi_duplicada_de, original).
  - Con --congelar: marca las copias como solo lectura y escribe TEST_CONGELADO.txt con la fecha y el hash del registro.
Reglas del tribunal (15-dic): nada de estas fotos entra a entrenar ni a elegir umbrales hasta medir UNA vez; las máscaras de referencia se hacen SIN mirar las predicciones.
"""
import sys, csv, json, hashlib, shutil, time, os, stat, re
from pathlib import Path
import numpy as np, cv2

a = sys.argv[1:]
def op(n, d): return a[a.index(n) + 1] if n in a else d
ENT = Path(a[0]); SAL = Path(op('--salida', str(Path(__file__).resolve().parent.parent / 'Data' / 'Test_jueves_17dic'))); CONGELAR = '--congelar' in a
SOLO_USUARIO = '--solo-con-usuario' in a  # descarta pruebas del emulador/ensayo (sin usuario)
EXT = {'.jpg', '.jpeg', '.png'}; UMBRAL_BORROSA = 60.0
SAL.mkdir(parents=True, exist_ok=True)

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def gris(p):
    im = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_GRAYSCALE); return im

def borrosa(g):
    e = 1024 / max(g.shape); g = cv2.resize(g, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else g
    return float(cv2.Laplacian(g, cv2.CV_64F).var())

def dhash(g):
    return (cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)[:, 1:] > cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)[:, :-1]).flatten()

fotos = sorted(p for p in ENT.rglob('*') if p.suffix.lower() in EXT and SAL not in p.parents)
vistos, filas, hashes = {}, [], []
for p in fotos:
    s = sha(p)
    if s in vistos: print('duplicada exacta, se omite:', p.name, '=', vistos[s]); continue
    meta = {}
    if p.with_suffix('.json').exists():
        try: meta = json.loads(p.with_suffix('.json').read_text(encoding='utf-8'))
        except Exception: pass
    if SOLO_USUARIO and not meta.get('usuario'): print('sin usuario (prueba), se omite:', p.name); continue
    idf = str(meta.get('id') or ''); casa = re.sub(r'[^A-Za-z0-9_-]', '', idf.rsplit('_', 1)[0] if '_' in idf else (idf or p.parent.name)) or 'sin_casa'
    g = gris(p)
    if g is None: print('no se pudo leer:', p); continue
    dh = dhash(g); par = next((n for n, h in hashes if (dh != h).sum() <= 4), '')
    hashes.append((p.name, dh)); vistos[s] = p.name
    dest = SAL / casa / p.name; dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists(): shutil.copy2(p, dest)
    filas.append(dict(foto=p.name, casa=casa, usuario=meta.get('usuario', ''), hora=meta.get('hora', ''), sha256=s, borrosa_laplaciano=round(borrosa(g), 1),
                      borrosa='sí' if borrosa(g) < UMBRAL_BORROSA else '', casi_duplicada_de=par, original=str(p)))
reg = SAL / 'registro.csv'
with open(reg, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0].keys()) if filas else ['foto']); w.writeheader(); w.writerows(filas)
casas = sorted({f['casa'] for f in filas}); usuarios = {}
for f in filas: usuarios[f['usuario']] = usuarios.get(f['usuario'], 0) + 1
print(f'{len(filas)} fotos únicas · {len(casas)} casas · borrosas: {sum(1 for f in filas if f["borrosa"])} · casi duplicadas: {sum(1 for f in filas if f["casi_duplicada_de"])}')
print('por usuario:', usuarios); print('registro:', reg)
if CONGELAR:
    for d in SAL.rglob('*'):
        if d.is_file() and d.suffix.lower() in EXT: os.chmod(d, stat.S_IREAD)
    os.chmod(reg, stat.S_IREAD)
    (SAL / 'TEST_CONGELADO.txt').write_text(f'Congelado el {time.strftime("%Y-%m-%d %H:%M")} · {len(filas)} fotos · {len(casas)} casas\nSHA-256 del registro: {sha(reg)}\n'
        'NO usar para entrenar ni para elegir umbrales hasta medir una sola vez. Mascaras de referencia: hacerlas sin mirar las predicciones del modelo.\n', encoding='utf-8')
    print('CONGELADO: solo lectura + TEST_CONGELADO.txt')
