"""Acero expuesto para el servidor: promedio de dos U-Net (acero_v1 y acero_v2), lado mayor 1024.
Medido el 14-dic con fotos propias: detecta 14 de 14 con acero y marca en 4 de 65 sanas (mancha >= 400 px).
El tamaño mínimo se eligió mirando esas mismas fotos: es orientativo."""
from pathlib import Path
import numpy as np, cv2, torch
import segmentation_models_pytorch as smp

AQUI = Path(__file__).parent
AREA_MIN = 400                        # px de la mancha conectada, con la foto a 1024 de lado mayor
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)

def cargar(dev):
    ms = []
    for carpeta in ('acero_v1', 'acero_v2'):
        m = smp.Unet('efficientnet-b3', encoder_weights=None, classes=2)
        m.load_state_dict(torch.load(AQUI / 'runs_local' / carpeta / 'modelo.pt', map_location=dev, weights_only=True)['model'])
        ms.append(m.to(dev).eval())
    return ms

@torch.no_grad()
def acero(modelos, rgb, dev):
    """máscara 0/1 del tamaño de la foto (manchas menores que AREA_MIN fuera)"""
    e = 1024 / max(rgb.shape[:2]); x = cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
    H, W = x.shape[:2]; t = cv2.copyMakeBorder(x, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT_101)
    t = torch.from_numpy(((t.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())[None].to(dev)
    with torch.autocast('cuda', enabled=dev == 'cuda'):
        p = sum(m(t).float().softmax(1)[0, 1] for m in modelos) / len(modelos)
    mk = (p[:H, :W].cpu().numpy() > 0.5).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mk, 8)
    mk = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= AREA_MIN]).astype(np.uint8)
    return cv2.resize(mk, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
