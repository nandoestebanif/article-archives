"""Matriz de confusión del modelo A (307 fotos, cada una predicha por el modelo que no la vio), normalizada por fila
(qué porcentaje de cada clase real se predijo como cada clase). Estilo del artículo. 22-dic-2026."""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import colors

T = np.load(r'E:\Projects\deep learning\SOCIS\Para_Colab\runs_local\elementos_var\predicciones_figuras\confusion_modeloA_total.npy').astype(float)
N = T / T.sum(1, keepdims=True)
CL = ['fondo', 'muro', 'muro ligero', 'columna', 'viga o banda', 'ventana', 'puerta']
plt.rcParams.update({'font.family': 'Arial', 'svg.fonttype': 'none'})
AZ, TXT = '#1F4E79', '#1F2937'
cmap = colors.LinearSegmentedColormap.from_list('a', ['#FFFFFF', '#DCE7F2', '#8FB1D3', '#1F4E79'])
fig, ax = plt.subplots(figsize=(100 / 25.4, 88 / 25.4))
ax.imshow(N, cmap=cmap, vmin=0, vmax=1)
for i in range(7):
    for j in range(7):
        v = N[i, j]
        if v >= 0.005:
            ax.text(j, i, f'{100 * v:.0f}', ha='center', va='center', fontsize=7, color='white' if v > 0.55 else TXT,
                    fontweight='bold' if i == j else 'normal')
ax.set_xticks(range(7)); ax.set_yticks(range(7))
ax.set_xticklabels(CL, rotation=40, ha='right', fontsize=7, color=TXT); ax.set_yticklabels(CL, fontsize=7, color=TXT)
ax.set_xlabel('Clase predicha', fontsize=7.5, color=AZ, fontweight='bold'); ax.set_ylabel('Clase real', fontsize=7.5, color=AZ, fontweight='bold')
for s in ax.spines.values(): s.set_visible(False)
ax.tick_params(length=0)
ax.set_xticks(np.arange(-.5, 7), minor=True); ax.set_yticks(np.arange(-.5, 7), minor=True)
ax.grid(which='minor', color='white', lw=1.2); ax.tick_params(which='minor', length=0)
fig.savefig(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic\Fig_confusion_modeloA.png', dpi=300, bbox_inches='tight', pad_inches=0.04)
fig.savefig(r'E:\Projects\deep learning\SOCIS\Paper\figuras\finales_22dic\Fig_confusion_modeloA.svg', bbox_inches='tight', pad_inches=0.04)
print('ok')
