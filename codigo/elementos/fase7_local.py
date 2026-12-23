"""Corre en la laptop las MISMAS celdas de Fase7_Elementos_Comparar_Modelos.ipynb (sin Colab).

Lee el código del notebook y lo ejecuta tal cual, cambiando solo:
  - la celda 1 (Drive/Colab) por rutas locales,
  - num_workers=0 (en Windows los procesos hijos no comparten la caché de fotos),
  - la lista CORRIDAS (argumento --corridas).

Uso:
  python fase7_local.py --corridas mask2former:3 mask2former:4
  python fase7_local.py --solo-particiones          # imprime los tamaños de partición (para comparar con Colab)
  python fase7_local.py --ensamble                  # celda 6b (requiere los 10 modelo.pt en RUNS)
"""
import argparse, json, re, zipfile, shutil, unicodedata, random, time, hashlib, sys
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np, cv2, torch, pandas as pd
import torch.nn as nn, torch.nn.functional as F
import segmentation_models_pytorch as smp
from torch.utils.data import Dataset, DataLoader

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument('--corridas', nargs='*', default=[])
ap.add_argument('--solo-particiones', action='store_true')
ap.add_argument('--ensamble', action='store_true')
ap.add_argument('--escala', type=float, default=0.5, help='ESCALA_EPOCAS del notebook: 0.5 = 20 épocas, 1 = 40 (final)')
ap.add_argument('--runs', default=str(AQUI / 'runs_local' / 'elementos_modelos_v9'))
args = ap.parse_args()

nb = json.load(open(AQUI / 'Fase7_Elementos_Comparar_Modelos.ipynb', encoding='utf-8'))
celdas = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
# 0 Colab · 1 polígonos · 2 giros · 3 partición · 4 datos · 5 modelos · 6 corridas · 7 diagnóstico · 8 tabla · 9 ensamble · 10 ver

# --- reemplazo de la celda de Colab
ZIP = AQUI / 'elementos_coco_v9.zip'
RUNS = Path(args.runs); RUNS.mkdir(parents=True, exist_ok=True)
TMP = AQUI / 'runs_local' / '_elem_v9'; RAW = TMP / 'raw'; DS = TMP / 'ds'
SALIDA = RUNS
MARCA = TMP / 'zip_usado.txt'
if not (DS / 'img').exists() or not MARCA.exists() or MARCA.read_text() != f'{ZIP.name}|{ZIP.stat().st_size}':
    shutil.rmtree(TMP, ignore_errors=True)
    with zipfile.ZipFile(ZIP) as z: z.extractall(RAW)
    TMP.mkdir(parents=True, exist_ok=True); MARCA.write_text(f'{ZIP.name}|{ZIP.stat().st_size}')
    print('zip extraído:', ZIP.name)
dev = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print('GPU:', torch.cuda.get_device_name(0) if dev.type == 'cuda' else 'NO HAY GPU')
display = print

def correr_celda(i, cambios=()):
    src = celdas[i]
    for a, b in cambios:
        assert a in src, f'no encontré {a!r} en la celda {i}'
        src = src.replace(a, b)
    exec(compile(src, f'<celda {i}>', 'exec'), globals())

for i in (1, 2, 3):
    correr_celda(i)
if args.solo_particiones:
    sys.exit()
correr_celda(4); correr_celda(5)

# celda de corridas: solo las definiciones (el bucle final se corre aquí con nuestra lista)
src6 = celdas[6].split('\nfor nombre, fold in CORRIDAS:')[0]
celdas[6] = src6
correr_celda(6, [('num_workers=2', 'num_workers=0'), ('ESCALA_EPOCAS = 0.5', f'ESCALA_EPOCAS = {args.escala}')])
for c in args.corridas:
    nombre, fold = c.split(':')
    correr(nombre, int(fold))

if args.ensamble:
    ep = max(5, int(round(40 * args.escala)))
    correr_celda(8); correr_celda(9, [("ENS = [('dinov2', 20), ('mask2former', 20)]", f"ENS = [('dinov2', {ep}), ('mask2former', {ep})]"),
                                      ("E.to_csv(RUNS / 'ensamble_y_bordes.csv')", f"E.to_csv(RUNS / 'ensamble_y_bordes_ep{ep}.csv')")])
