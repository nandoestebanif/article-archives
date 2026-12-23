"""Todas las figuras a 600 ppp en ../finales_hd/ (los guiones originales, cambiando solo resolución y carpeta). Todo local."""
import sys, shutil, re
from pathlib import Path
import matplotlib.pyplot as plt

A = Path(__file__).parent
OUT = A.parent / 'finales_hd'; OUT.mkdir(exist_ok=True)
GR = (A / 'figs_bn_resto.py').read_text(encoding='utf-8')
GR = eval(GR[GR.index('GRISES = {') + 9:GR.index('}\n', GR.index('GRISES = {')) + 1])


def correr(guion, cambios=(), grises=False):
    s = (A / guion).read_text(encoding='utf-8')
    s = s.replace('finales_22dic', 'finales_hd').replace('finales_bn', 'finales_hd')
    s = s.replace('dpi=300', 'dpi=600').replace('dpi=(300, 300)', 'dpi=(600, 600)').replace('/ 300', '/ 600')
    if grises:
        for a, b in GR.items(): s = s.replace(a, b)
    for a, b in cambios:
        assert a in s, (guion, a); s = s.replace(a, b)
    exec(compile(s, guion, 'exec'), {'__file__': str(A / guion), '__name__': '__main__'})
    plt.close('all'); print('hecho', guion, flush=True)


for g in ('fig2_ubicacion.py', 'fig5_anotacion.py', 'fig7_patologias.py', 'fig8_indicadores.py', 'fig13_segmentacion.py', 'figs_bn.py'):
    correr(g)
correr('fig_confusion.py', grises=True)
correr('fig12_mapa_piloto.py', grises=True)
correr('figs_v12.py', grises=True, cambios=[("apilar([OUT / '_v12_proceso_a.png', OUT / '_v12_proceso_b.png'], OUT / 'Fig_proceso_indice.png')", 'pass'),
                                              ("im = Image.open(OUT / 'Fig_indice.png')", "im = Image.open(OUT / '_fig8b.png')")])
shutil.copy(OUT / '_fig5b.png', OUT / 'Fig06_arquitectura_modeloA.png')
correr('fig6_arquitecturas.py', grises=True)
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
for p in sorted(OUT.glob('Fig*.png')): print(p.name, Image.open(p).size)
