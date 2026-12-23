"""Figura 7: patologías en fotos propias de cerca con la predicción de cada modelo. 22-dic-2026. Todo local.
- Grieta: DeepLabV3+ (descarga/best.pt), entrenado solo con datos públicos; la foto es de la prueba de campo del 10-sep.
- Humedad: DeepLabV3+ humedad_civil_v2 fold0.pt; la foto es de la partición 0, que ese modelo NO vio.
- Acero: promedio de las U-Net acero_v1 y acero_v2, entrenadas solo con datos públicos.
Mismos tamaños y umbrales que el servidor (grietas 1536 px / 0,5; humedad 1024 / 0,5; acero 1024 / 0,5 y mancha >= 400 px)."""
from pathlib import Path
import numpy as np, cv2, torch
import segmentation_models_pytorch as smp
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

B = Path(r'E:\Projects\deep learning\SOCIS')
PES = B / 'Data/de_5090_18dic/para_laptop_18dic/1_pesos_servidor/runs_local'
OUT = B / 'Paper/figuras/finales_22dic'
FOTOS = [('Grieta', B / '99_Archivo/Grietas_fase_anterior/prueba_campo_grietas/imagenes/G05_20260910_111713.jpg', '#D62828'),
         ('Humedad', B / 'Para_Colab/runs_local/humedad_datos/export/train/IMG_3396_jpeg.rf.45dce4032a56018d12992fb4ffe282d9.jpg', '#3A86FF'),
         ('Acero expuesto', B / 'Data/Campo_originales/celular/20260910_111805.jpg', '#F4A261')]
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
dev = 'cuda'


def tensor(x):
    return torch.from_numpy(((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())[None].to(dev)


def reducir(rgb, lado):
    e = min(1, lado / max(rgb.shape[:2])); return cv2.resize(rgb, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)


@torch.no_grad()
def grieta(rgb):
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
    m.load_state_dict(torch.load(B / 'descarga/best.pt', map_location=dev)['model']); m = m.to(dev).eval()
    x = reducir(rgb, 1536); H, W = x.shape[:2]; T, S = 512, 384
    xp = cv2.copyMakeBorder(x, 0, max(0, T - H), 0, max(0, T - W), cv2.BORDER_REFLECT_101); Hp, Wp = xp.shape[:2]
    acc = np.zeros((Hp, Wp), np.float32); n = np.zeros((Hp, Wp), np.float32)
    ys = sorted(set(list(range(0, Hp - T + 1, S)) + [Hp - T])); xs = sorted(set(list(range(0, Wp - T + 1, S)) + [Wp - T]))
    for y in ys:
        for x0 in xs:
            t = tensor(xp[y:y + T, x0:x0 + T]); p = 0
            for f in ((), (3,), (2,), (2, 3)):
                tt = torch.flip(t, f) if f else t; o = torch.sigmoid(m(tt).float()); p = p + (torch.flip(o, f) if f else o)
            acc[y:y + T, x0:x0 + T] += (p / 4)[0, 0].cpu().numpy(); n[y:y + T, x0:x0 + T] += 1
    return ((acc / n)[:H, :W] > 0.5).astype(np.uint8), x


@torch.no_grad()
def humedad(rgb):
    m = smp.DeepLabV3Plus('efficientnet-b3', encoder_weights=None, classes=1)
    m.load_state_dict(torch.load(PES / 'humedad_civil_v2/fold0.pt', map_location=dev)['model']); m = m.to(dev).eval()
    x = reducir(rgb, 1024); H, W = x.shape[:2]; t = tensor(cv2.copyMakeBorder(x, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT))
    o = torch.sigmoid(m(t).float()) + torch.sigmoid(m(torch.flip(t, (3,))).float()).flip(3)
    return ((o / 2)[0, 0, :H, :W].cpu().numpy() > 0.5).astype(np.uint8), x


@torch.no_grad()
def acero(rgb):
    ms = []
    for c in ('acero_v1', 'acero_v2'):
        m = smp.Unet('efficientnet-b3', encoder_weights=None, classes=2)
        m.load_state_dict(torch.load(PES / c / 'modelo.pt', map_location=dev, weights_only=True)['model']); ms.append(m.to(dev).eval())
    x = reducir(rgb, 1024); H, W = x.shape[:2]; t = tensor(cv2.copyMakeBorder(x, 0, (-H) % 32, 0, (-W) % 32, cv2.BORDER_REFLECT_101))
    p = sum(m(t).float().softmax(1)[0, 1] for m in ms) / len(ms)
    mk = (p[:H, :W].cpu().numpy() > 0.5).astype(np.uint8)
    nl, lab, st, _ = cv2.connectedComponentsWithStats(mk, 8)
    return np.isin(lab, [i for i in range(1, nl) if st[i, cv2.CC_STAT_AREA] >= 400]).astype(np.uint8), x


def mezcla(x, mk, hx, grosor=0):
    rgb = np.array([int(hx[k:k + 2], 16) for k in (1, 3, 5)])
    if grosor: mk = cv2.dilate(mk, np.ones((grosor, grosor), np.uint8))
    o = (x * 0.55).astype(np.uint8); o[mk > 0] = (0.2 * x[mk > 0] + 0.8 * rgb).astype(np.uint8); return o


def recorte(a, asp):
    h, w = a.shape[:2]
    if w / h > asp: nw = int(h * asp); x0 = (w - nw) // 2; return a[:, x0:x0 + nw]
    nh = int(w / asp); y0 = (h - nh) // 2; return a[y0:y0 + nh]


plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS = '#1F4E79', '#6B7280'
W_, H_, G = 53.5, 40, 2.25
fig, ax = plt.subplots(figsize=(165 * 0.03937, (2 * H_ + 16) * 0.03937)); ax.set_xlim(0, 165); ax.set_ylim(0, 2 * H_ + 16); ax.axis('off')
for j, (nombre, ruta, color) in enumerate(FOTOS):
    rgb = cv2.cvtColor(cv2.imread(str(ruta)), cv2.COLOR_BGR2RGB)
    mk, x = {'Grieta': grieta, 'Humedad': humedad, 'Acero expuesto': acero}[nombre](rgb)
    print(nombre, ruta.name, 'área marcada %.3f %%' % (100 * mk.mean()))
    if nombre == 'Humedad':   # la exportación de Roboflow quedó de costado: se endereza SOLO para mostrar; se difumina la ventana (persona)
        h, w = x.shape[:2]; y1, x0, x1 = int(0.14 * h), int(0.22 * w), int(0.92 * w)
        x = x.copy(); x[:y1, x0:x1] = cv2.GaussianBlur(x[:y1, x0:x1], (0, 0), 18)
        x, mk = np.rot90(x, -1).copy(), np.rot90(mk, -1).copy()
        h, w = x.shape[:2]; ya, xa, xb = int(0.72 * h), int(0.55 * w), int(0.70 * w)   # medidor con número: se difumina
        x[ya:, xa:xb] = cv2.GaussianBlur(x[ya:, xa:xb], (0, 0), 14)
    pred = mezcla(x, mk, color, grosor=5 if nombre == 'Grieta' else 0)
    xx = j * (W_ + G)
    ax.text(xx + W_ / 2, 2 * H_ + 12, nombre, ha='center', va='center', fontsize=8.5, fontweight='bold', color=AZ)
    for i, im in enumerate((x, pred)):
        y = H_ + 6 - i * (H_ + 2) + 2 if i == 0 else 4
        y = 2 * H_ + 6 - H_ if i == 0 else 4
        ax.imshow(recorte(im, W_ / H_), extent=(xx, xx + W_, y, y + H_), interpolation='lanczos')
        ax.add_patch(Rectangle((xx, y), W_, H_, fc='none', ec='#9CA3AF', lw=0.4))
ax.text(-1, 2 * H_ + 6 - H_ / 2, 'foto', rotation=90, ha='right', va='center', fontsize=7, color=GRIS, style='italic')
ax.text(-1, 4 + H_ / 2, 'predicción', rotation=90, ha='right', va='center', fontsize=7, color=GRIS, style='italic')
fig.savefig(OUT / 'Fig07_patologias.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(OUT / 'Fig07_patologias.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
