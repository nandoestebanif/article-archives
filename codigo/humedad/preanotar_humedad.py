"""Pre-anota humedad en las imágenes generadas (E:\\Universidad\\hhh.zip) con el modelo humedad_civil_v2 (promedio de los 5 folds, en CPU).
Salida: runs_local/humedad_sinteticas/{img, pred, mask}/<nombre>.  pred = probabilidad (0-255); mask = 0 sano, 1 humedad, 255 ignorar (borrador).
Son imágenes SINTÉTICAS (Gemini): solo para entrenar, nunca para medir. Uso: python preanotar_humedad.py N1 N2 ...  (índices 0-111)
"""
import sys, zipfile
from pathlib import Path
import numpy as np, cv2, torch, segmentation_models_pytorch as smp
torch.set_num_threads(8)
A = Path(__file__).resolve().parent; O = A / 'runs_local' / 'humedad_sinteticas'
for d in ('img', 'pred', 'mask'): (O / d).mkdir(parents=True, exist_ok=True)
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
ms = []
for f in range(5):
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
    ck = torch.load(A / 'runs_local' / 'humedad_civil_v2' / f'fold{f}.pt', map_location='cpu')
    m.load_state_dict(ck['model'] if isinstance(ck, dict) and 'model' in ck else ck); ms.append(m.eval())
z = zipfile.ZipFile(r'E:\Universidad\hhh.zip'); nombres = sorted(n for n in z.namelist() if n.lower().endswith('.jpg'))
for i in map(int, sys.argv[1:]):
    n = Path(nombres[i]).stem[len('Gemini_Generated_Image_'):]; k = f'S{i:03d}_{n}'
    bgr = cv2.imdecode(np.frombuffer(z.read(nombres[i]), np.uint8), 1)
    e = 1024 / max(bgr.shape[:2]); bgr = cv2.resize(bgr, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(O / 'img' / f'{k}.jpg'), bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB); H, W = rgb.shape[:2]
    x = cv2.copyMakeBorder(rgb, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT)
    x = torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))[None]
    with torch.no_grad():
        p = sum(torch.sigmoid(m(x)) + torch.sigmoid(m(torch.flip(x, (3,)))).flip(3) for m in ms) / (2 * len(ms))
    p = p[0, 0, :H, :W].numpy()
    cv2.imwrite(str(O / 'pred' / f'{k}.png'), (p * 255).astype(np.uint8))
    cv2.imwrite(str(O / 'mask' / f'{k}.png'), (p > 0.5).astype(np.uint8))
    print(k, f'{100 * (p > 0.5).mean():.1f} % humedad', flush=True)
