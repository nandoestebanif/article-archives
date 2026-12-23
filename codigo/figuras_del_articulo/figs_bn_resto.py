"""Las demás figuras dibujadas, en grises: corre los guiones en azul cambiando la paleta y la carpeta de salida (../finales_bn/).
Fig. 5 (a) arquitecturas, Fig. 9 (mapa e histograma), Fig. 11 (confusión) y Fig. 12 (intervalos)."""
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

A = Path(__file__).parent
F = A.parent / 'finales_22dic'
OUT = A.parent / 'finales_bn'; OUT.mkdir(exist_ok=True)
GRISES = {'#1F4E79': '#1A1A1A', '#0B2545': '#000000', '#5B87B6': '#737373', '#4F79A8': '#595959', '#8FB1D3': '#A6A6A6',
          '#A9C3DE': '#BFBFBF', '#C6D8EA': '#D9D9D9', '#DCE7F2': '#E6E6E6', '#F3F7FB': '#FAFAFA', '#E3ECF6': '#F0F0F0',
          '#CCDCEC': '#E3E3E3', '#F5F8FB': '#FFFFFF', '#6B7280': '#4D4D4D', '#1F2937': '#000000', '#E5E7EB': '#EBEBEB',
          '#C7CBD1': '#BDBDBD'}


def correr(guion, cambios=()):
    s = (A / guion).read_text(encoding='utf-8')
    s = s.replace('finales_22dic', 'finales_bn')
    for a, b in GRISES.items(): s = s.replace(a, b)
    for a, b in cambios:
        assert a in s, (guion, a); s = s.replace(a, b)
    exec(compile(s, guion, 'exec'), {'__file__': str(A / guion), '__name__': '__main__'})


correr('fig_confusion.py')
correr('fig12_mapa_piloto.py')
# figs_v12: usa Fig_indice.png solo para la versión vieja del proceso (aquí ya se dibuja en figs_bn.py): se salta esa parte
correr('figs_v12.py', cambios=[("apilar([OUT / '_v12_proceso_a.png', OUT / '_v12_proceso_b.png'], OUT / 'Fig_proceso_indice.png')", 'pass'),
                                ("im = Image.open(OUT / 'Fig_indice.png')", "im = Image.open(OUT / '_fig8b.png')")])
# Fig. 5: (a) esquemas en grises + (b) modelo A en blanco y negro (hecho en figs_bn.py)
shutil.copy(OUT / '_fig5b.png', OUT / 'Fig06_arquitectura_modeloA.png')
correr('fig6_arquitecturas.py')
print('ok')
