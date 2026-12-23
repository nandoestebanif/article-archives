"""Figura 6 combinada (22-dic): (a) esquemas de las arquitecturas comparadas con la misma partición (DeepLabV3+, U-Net,
FPN, SegFormer-B2) con su mIoU; (b) el modelo A (panel ya hecho en Fig06_arquitectura_modeloA.png). Estilo del artículo."""
import json, glob
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon, FancyArrowPatch
from PIL import Image

OUT = Path(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic')
RUNS = Path(r'E:\Projects\deep learning\SOCIS\Para_Colab\runs_local\elementos_var')
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, GRIS, TXT = '#1F4E79', '#6B7280', '#1F2937'
C1, C2, C3 = '#DCE7F2', '#8FB1D3', '#1F4E79'


def miou(nombre):
    fs = sorted(glob.glob(str(RUNS / nombre / 'fold*' / 'confusion_todo.npy')))
    if len(fs) < 5: return None
    C = sum(np.load(f).astype(float) for f in fs); v = np.diag(C) / (C.sum(0) + C.sum(1) - np.diag(C)); return v.mean()


def r(ax, x, y, w, h, c): ax.add_patch(Rectangle((x, y), w, h, fc=c, ec='white', lw=0.6))
def fl(ax, a, b, c=GRIS, ls='-'): ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=5, color=c, lw=0.7, ls=ls))


def unet(ax, x0, y0):
    # U real: codificador baja por la izquierda, decodificador sube por la derecha, atajos horizontales
    niv = [(16, 15.5), (11.5, 11), (7.5, 7), (3.5, 3.5)]          # (y de la columna, alto)
    for i, (yy, h) in enumerate(niv[:3]):
        r(ax, x0 + i * 3.2, y0 + yy - h * 0.25, 2.2, h * 0.25 + 1.2, C2)
        r(ax, x0 + 26.8 - i * 3.2, y0 + yy - h * 0.25, 2.2, h * 0.25 + 1.2, C3 if i == 0 else C2)
        fl(ax, (x0 + i * 3.2 + 2.6, y0 + yy - 0.6), (x0 + 26.8 - i * 3.2 - 0.4, y0 + yy - 0.6), ls=(0, (2, 1.5)))
        fl(ax, (x0 + i * 3.2 + 1.1, y0 + yy - h * 0.25 - 0.2), (x0 + (i + 1) * 3.2 + 1.1, y0 + niv[i + 1][0] + 1.3), c=AZ)
        fl(ax, (x0 + 26.8 - (i + 1) * 3.2 + 1.1, y0 + niv[i + 1][0] + 1.3), (x0 + 26.8 - i * 3.2 + 1.1, y0 + yy - h * 0.25 - 0.2), c=AZ)
    r(ax, x0 + 10.5, y0 + 1.2, 8, 2.2, AZ)


def deeplab(ax, x0, y0):
    ax.add_patch(Polygon([(x0, y0 + 7), (x0, y0 + 17), (x0 + 8, y0 + 14.5), (x0 + 8, y0 + 9.5)], fc=C2, ec='white'))
    for k in range(4): r(ax, x0 + 10.5, y0 + 9 + k * 2.1, 3.5, 1.7, AZ)
    fl(ax, (x0 + 8.2, y0 + 12), (x0 + 10.3, y0 + 12))
    ax.text(x0 + 12.25, y0 + 17.6, 'ASPP', ha='center', fontsize=5, color=GRIS)
    r(ax, x0 + 17, y0 + 10.5, 3, 3, C2); fl(ax, (x0 + 14.2, y0 + 12), (x0 + 16.8, y0 + 12))
    # decodificador: une con los rasgos finos del inicio
    fl(ax, (x0 + 3, y0 + 6.8), (x0 + 3, y0 + 3.2), c=AZ, ls=(0, (2, 1.5))); fl(ax, (x0 + 3, y0 + 2.4), (x0 + 17, y0 + 2.4), c=AZ, ls=(0, (2, 1.5)))
    fl(ax, (x0 + 18.5, y0 + 10.3), (x0 + 18.5, y0 + 4.3))
    r(ax, x0 + 17, y0 + 0.8, 3, 3.3, C3); fl(ax, (x0 + 20.2, y0 + 2.4), (x0 + 23, y0 + 2.4))
    ax.add_patch(Polygon([(x0 + 23.2, y0 + 1.6), (x0 + 23.2, y0 + 3.2), (x0 + 29, y0 + 6), (x0 + 29, y0 - 1.2)], fc=C3, ec='white'))


def fpn(ax, x0, y0):
    ws = [12, 9, 6, 3]
    for i, w in enumerate(ws):
        r(ax, x0 + (12 - w) / 2, y0 + 1 + i * 4, w, 3, C2)
        r(ax, x0 + 18 + (12 - w) / 2, y0 + 1 + i * 4, w, 3, C3)
        fl(ax, (x0 + 6 + w / 2 + 0.3, y0 + 2.5 + i * 4), (x0 + 24 - w / 2 - 0.3, y0 + 2.5 + i * 4), ls=(0, (2, 1.5)))
        if i < 3:
            fl(ax, (x0 + 6, y0 + 4.1 + i * 4), (x0 + 6, y0 + 4.9 + i * 4), c=AZ)
            fl(ax, (x0 + 24, y0 + 4.9 + i * 4), (x0 + 24, y0 + 4.1 + i * 4), c=AZ)


def segformer(ax, x0, y0):
    for i in range(4):
        h = 12 - i * 2.8; xb = x0 + i * 4.6
        r(ax, xb, y0 + 4, 3.6, h, C2)
        ax.plot([xb + 1.8, xb + 1.8], [y0 + 3.9, y0 + 1.6], color=GRIS, lw=0.7)
    ax.plot([x0 + 1.8, x0 + 20], [y0 + 1.6, y0 + 1.6], color=GRIS, lw=0.7); fl(ax, (x0 + 19.8, y0 + 1.6), (x0 + 22.3, y0 + 1.6))
    ax.text(x0 + 8.5, y0 + 17, 'transformador', ha='center', fontsize=5, color=GRIS)
    r(ax, x0 + 22.5, y0 + 0, 6.5, 16, C3); ax.text(x0 + 25.75, y0 + 8, 'MLP', ha='center', va='center', fontsize=5.5, color='white', fontweight='bold')


ARQ = [('DeepLabV3+', 'EfficientNet-B3', deeplab, 'deeplab_effb3'), ('U-Net', 'EfficientNet-B3', unet, 'unet_effb3'),
       ('FPN', 'EfficientNet-B3', fpn, 'fpn_effb3'), ('SegFormer-B2', 'MiT-B2', segformer, 'segformer_b2')]
fig, ax = plt.subplots(figsize=(165 / 25.4, 44 / 25.4)); ax.set_xlim(0, 165); ax.set_ylim(0, 44); ax.axis('off')
ax.text(0, 42, '(a) Arquitecturas comparadas (misma partición, mismas 307 fotos)', fontsize=7.5, fontweight='bold', color=AZ, va='center')
ARQ = [q for q in ARQ if miou(q[3])]          # solo las que ya tienen las 5 particiones
w = 39.5; m0 = (165 - len(ARQ) * w - (len(ARQ) - 1) * 2.33) / 2
for i, (n, cod, dib, carpeta) in enumerate(ARQ):
    x = m0 + i * (w + 2.33)
    ax.add_patch(FancyBboxPatch((x, 1), w, 36, boxstyle='round,pad=0,rounding_size=1.3', fc='#F5F8FB', ec='none'))
    ax.text(x + w / 2, 33.5, n, ha='center', va='center', fontsize=8, fontweight='bold', color=AZ)
    ax.text(x + w / 2, 29.5, cod, ha='center', va='center', fontsize=6.5, color=GRIS, style='italic')
    dib(ax, x + 5, 8.5)
    m = miou(carpeta)
    ax.text(x + w / 2, 4.5, f'mIoU {m:.3f}'.replace('.', ',') if m else 'mIoU [Pendiente]', ha='center', va='center', fontsize=7, color=TXT,
            fontweight='bold')
fig.savefig(OUT / '_fig6a_arquitecturas.png', dpi=300, bbox_inches='tight', pad_inches=0.02); plt.close(fig)

# unir (a) con el panel del modelo A
a = Image.open(OUT / '_fig6a_arquitecturas.png').convert('RGB'); b = Image.open(OUT / 'Fig06_arquitectura_modeloA.png').convert('RGB')
W = max(a.width, b.width); b2 = b.resize((W, int(b.height * W / b.width))); a2 = a.resize((W, int(a.height * W / a.width)))
etq = plt.figure(figsize=(165 / 25.4, 6 / 25.4)); axe = etq.add_axes([0, 0, 1, 1]); axe.axis('off'); axe.set_xlim(0, 165); axe.set_ylim(0, 6)
axe.text(0, 3, '(b) Modelo A: DINOv2 ajustado, promedio de tres semillas (mIoU 0,781)', fontsize=7.5, fontweight='bold', color=AZ, va='center')
etq.savefig(OUT / '_fig6b_titulo.png', dpi=300, pad_inches=0); plt.close(etq)
t = Image.open(OUT / '_fig6b_titulo.png').convert('RGB'); t = t.resize((W, int(t.height * W / t.width)))
c = Image.new('RGB', (W, a2.height + t.height + b2.height + 40), 'white'); c.paste(a2, (0, 0)); c.paste(t, (0, a2.height + 30)); c.paste(b2, (0, a2.height + 30 + t.height))
c.save(OUT / 'Fig06_arquitecturas_y_modeloA.png'); print('ok', c.size)
