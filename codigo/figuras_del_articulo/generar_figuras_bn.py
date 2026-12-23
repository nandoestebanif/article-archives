"""Figuras de Materiales y Métodos en blanco y negro, estilo de revista (manuscrito CEJ).

Se dibujan al TAMAÑO FINAL del artículo (165 mm de ancho = ancho de texto de la plantilla), así que la letra
que se ve aquí es la que sale impresa: Times New Roman de 7 a 7,5 pt, líneas de 0,6 pt, cajas rectas, sin colores
(solo grises para las cabeceras). Las fotos de ejemplo se dejan a color.
No reemplaza a generar_figuras_metodos.py (versión a color): escribe en la carpeta bn/.

Ejecutar con un Python que tenga matplotlib y Pillow:   python generar_figuras_bn.py [f1 m1 m2 m3 m4 m5]
Los textos y las cifras se cambian en los diccionarios de cada figura (CIFRAS, T1...T5, FASES), no en la imagen.
Fotos: solo sin rostros ni carteles políticos.
"""
from pathlib import Path
import sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).parent))
from iconos_bn import ICONOS   # íconos de línea dibujados con matplotlib (sin archivos externos)

OUT = Path(__file__).parent / 'bn'
OUT.mkdir(exist_ok=True)
DATA = Path(r'E:/Projects/deep learning/SOCIS/Data')
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman'], 'mathtext.fontset': 'stix',
                     'svg.fonttype': 'none', 'font.size': 7})

ANCHO = 165.0          # mm, ancho de texto del artículo
FS, FST = 7.0, 7.5     # pt: texto y títulos de caja
LW = 0.6               # pt: bordes
LWF = 0.7              # pt: flechas
GRIS_CAB = '#D9D9D9'   # cabeceras
GRIS_SUAVE = '#F2F2F2' # datos / fondos
NEGRO = 'black'
DPI = 600
PT_MM = 25.4 / 72      # 1 pt en mm
INTERLINEA = 1.22


# ------------------------------------------------------------------------------------------------ utilidades
def lienzo(h, w=ANCHO):
    fig = plt.figure(figsize=(w / 25.4, h / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis('off')
    return fig, ax


def _ancho_mm(ax, s, fp):
    r = ax.figure.canvas.get_renderer()
    w, _, _ = r.get_text_width_height_descent(s, fp, ismath=False)
    return w / ax.figure.dpi * 25.4


def _fp(fs, negrita=False, cursiva=False):
    return FontProperties(family='serif', size=fs, weight='bold' if negrita else 'normal',
                          style='italic' if cursiva else 'normal')


def envolver(ax, texto, ancho, fs=FS, negrita=False, cursiva=False):
    """Parte el texto en líneas que caben en `ancho` mm (mide con la fuente real). '\n' fuerza salto."""
    fp = _fp(fs, negrita, cursiva); lineas = []
    for parrafo in texto.split('\n'):
        actual = ''
        for palabra in parrafo.split(' '):
            prueba = (actual + ' ' + palabra).strip()
            if actual and _ancho_mm(ax, prueba, fp) > ancho:
                lineas.append(actual); actual = palabra
            else:
                actual = prueba
        lineas.append(actual)
    return lineas


def alto_linea(fs):
    return fs * INTERLINEA * PT_MM


def bloque_texto(ax, x, ytop, lineas, fs=FS, negrita=False, cursiva=False, ha='center', color=NEGRO):
    """Dibuja líneas una por una desde ytop hacia abajo; devuelve el y final."""
    lh = alto_linea(fs)
    for i, s in enumerate(lineas):
        ax.text(x, ytop - (i + 0.5) * lh, s, ha=ha, va='center_baseline', fontsize=fs, color=color,
                fontweight='bold' if negrita else 'normal', fontstyle='italic' if cursiva else 'normal')
    return ytop - len(lineas) * lh


AVISOS = []


def caja(ax, x, y, w, h, titulo='', texto='', relleno='white', ls='-', lw=LW, fs=FS, fst=FST, ha='center',
         cursiva=False, pad=1.5, borde=NEGRO, icono=None, ipos='izq', isz=7.0):
    """Caja recta con título en negrita y texto debajo, centrados verticalmente como un solo bloque.
    icono: nombre de iconos_bn.ICONOS; ipos='izq' (a la izquierda del texto) o 'arriba' (encima del título)."""
    ax.add_patch(Rectangle((x, y), w, h, fc=relleno, ec=borde, lw=lw, ls=ls, zorder=1, joinstyle='miter'))
    xt, wt = x, w
    if icono and ipos == 'izq':
        ICONOS[icono](ax, x + 1.6, y + h / 2 - isz / 2, isz)
        xt, wt = x + isz + 2.2, w - isz - 2.2
    lt = envolver(ax, titulo, wt - 2 * pad, fst, negrita=True) if titulo else []
    lx = envolver(ax, texto, wt - 2 * pad, fs, cursiva=cursiva) if texto else []
    hueco = 0.7 if (lt and lx) else 0
    hi = isz + 1.3 if (icono and ipos == 'arriba') else 0
    total = hi + len(lt) * alto_linea(fst) + hueco + len(lx) * alto_linea(fs)
    if total > h - 1.2:
        AVISOS.append(f'no cabe ({total:.1f} > {h - 1.2:.1f} mm): {(titulo or texto)[:40]!r}')
    ytop = y + h / 2 + total / 2
    if hi:
        ICONOS[icono](ax, x + w / 2 - isz / 2, ytop - isz, isz)
        ytop -= hi
    xc = xt + wt / 2 if ha == 'center' else xt + pad
    if lt:
        ytop = bloque_texto(ax, xc, ytop, lt, fst, negrita=True, ha=ha) - hueco
    if lx:
        bloque_texto(ax, xc, ytop, lx, fs, cursiva=cursiva, ha=ha)
    return (x, y, w, h)


def alto_necesario(ax, w, titulo='', texto='', fs=FS, fst=FST, pad=1.5, icono=None, ipos='izq', isz=7.0):
    if icono and ipos == 'izq':
        w = w - isz - 2.2
    lt = envolver(ax, titulo, w - 2 * pad, fst, negrita=True) if titulo else []
    lx = envolver(ax, texto, w - 2 * pad, fs) if texto else []
    hi = isz + 1.3 if (icono and ipos == 'arriba') else 0
    return hi + len(lt) * alto_linea(fst) + (0.7 if lt and lx else 0) + len(lx) * alto_linea(fs) + 2 * pad


def vinetas(ax, x, ytop, w, items, fs=FS, sangria=2.2):
    """Lista con viñetas y sangría francesa; devuelve el alto usado."""
    lh = alto_linea(fs); y = ytop
    for it in items:
        ls = envolver(ax, it, w - sangria, fs)
        ax.text(x, y - 0.5 * lh, '•', ha='left', va='center_baseline', fontsize=fs)
        y = bloque_texto(ax, x + sangria, y, ls, fs, ha='left')
    return ytop - y


def alto_vinetas(ax, w, items, fs=FS, sangria=2.2):
    return sum(len(envolver(ax, it, w - sangria, fs)) for it in items) * alto_linea(fs)


def flecha(ax, *pts, ls='-', lw=LWF, color=NEGRO, texto='', fs=6.5, lado='arriba', cabeza=True):
    """Flecha recta o en codo: pts = (x0, y0), (x1, y1), ...  La punta va en el último punto."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, solid_joinstyle='miter', dash_joinstyle='miter',
                solid_capstyle='butt', zorder=3)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle='-|>' if cabeza else '-', mutation_scale=6.5, lw=lw,
                                 color=color, ls=ls, shrinkA=0, shrinkB=0, zorder=3, joinstyle='miter'))
    if texto:
        (xa, ya), (xb, yb) = pts[-2], pts[-1]
        dy = 1.0 if lado == 'arriba' else -1.0
        ax.text((xa + xb) / 2, (ya + yb) / 2 + dy, texto, ha='center', va='bottom' if dy > 0 else 'top',
                fontsize=fs, fontstyle='italic')


def foto(ax, ruta, x, y, w, h, etiqueta='', fs=6.5):
    """Pega una foto recortada al rectángulo (x, y, w, h) con marco negro fino y etiqueta debajo."""
    im = Image.open(ruta).convert('RGB')
    W, H = im.size; r = w / h
    if W / H > r:
        nw = int(H * r); im = im.crop(((W - nw) // 2, 0, (W - nw) // 2 + nw, H))
    else:
        nh = int(W / r); im = im.crop((0, (H - nh) // 2, W, (H - nh) // 2 + nh))
    px = int(w / 25.4 * DPI)
    im = im.resize((px, int(px / r)), Image.LANCZOS)
    ax.imshow(im, extent=(x, x + w, y, y + h), zorder=2, interpolation='none')
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=NEGRO, lw=0.5, zorder=3))
    if etiqueta:
        bloque_texto(ax, x + w / 2, y - 0.6, envolver(ax, etiqueta, w, fs), fs)


def separador(ax, y, x0=0.3, x1=ANCHO - 0.3):
    ax.plot([x0, x1], [y, y], color='#8C8C8C', lw=0.4, ls=(0, (4, 3)), zorder=0)


def guardar(fig, nombre):
    for ext in ('png', 'svg'):
        fig.savefig(OUT / f'{nombre}.{ext}', dpi=DPI)
    plt.close(fig)
    # recorta solo arriba y abajo: el ancho queda en 165 mm para que la letra salga al tamaño elegido
    im = Image.open(OUT / f'{nombre}.png').convert('RGB')
    bb = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    if bb:
        m = int(1.2 / 25.4 * DPI)
        im.crop((0, max(0, bb[1] - m), im.width, min(im.height, bb[3] + m))).save(OUT / f'{nombre}.png', dpi=(DPI, DPI))
    print('ok', nombre, *('| AVISO ' + a for a in AVISOS))
    AVISOS.clear()


# ===================================================================================================== F1
# Fases de la investigación (Figura 1 del artículo)
FASES = [
    dict(nombre='Planificación y contextualización del estudio',
         act=['Contexto: vivienda autoconstruida de albañilería confinada en laderas',
              'Área de estudio: asentamiento de ladera en Lurigancho-Chosica (zona sísmica 4)',
              'Datos necesarios, fuentes y equipos (UAV, cámaras y estación de cómputo)',
              'Permisos y consentimiento de los propietarios',
              'Plan de vuelo del operador del UAV (mapeo RTK y fachadas)'],
         prod=['Área y alcance del estudio', 'Plan de vuelo y de captura']),
    dict(nombre='Obtención de los datos',
         act=['BD-1 (estructura): fotos de fachada con UAV DJI Matrice 4E, cámara Sony α7 IV y celular',
              'BD-2 (patologías): conjuntos públicos de grietas, humedad y acero expuesto, y fotos propias de cerca',
              'BD-3 (evaluación): vuelo de mapeo RTK (ortofoto, DSM y DTM), distancia láser, croquis y ficha del inspector'],
         prod=['Tres bases de datos según su uso', 'Ortofoto y modelos de elevación']),
    dict(nombre='Desarrollo de los modelos inteligentes y cuánticos',
         act=['Preparación: anotación por píxel de 6 clases y partición agrupada por vivienda, sin fuga',
              'Modelado: CNN, transformadores y modelos fundacionales (DINOv2); DeepLabV3+ para patologías',
              'Modelo cuántico: QSVM simulado frente a clasificadores clásicos',
              'Evaluación con una regla de decisión fijada antes (IoU, mIoU, IoU de borde y Dice)',
              'Despliegue: prototipo (aplicación y servidor) con indicadores por vivienda'],
         prod=['Modelos seleccionados', 'Indicadores por vivienda', 'Prototipo desplegado']),
    dict(nombre='Protocolo de evaluación de la vulnerabilidad sísmica',
         act=['Índice de Benedetti–Petrini (11 parámetros) con pesos de Cervera et al. y clases A–D según E.070 y E.030',
              'Fuente de cada parámetro: modelos, UAV, croquis o inspector',
              'Revisión del protocolo con expertos en tres etapas',
              'Experto en el bucle: confirma, corrige y completa lo que no se ve',
              'Resultado como rango: baja, media, alta o «no determinable»'],
         prod=['Protocolo de evaluación', 'Ficha por vivienda', 'Correcciones registradas']),
    dict(nombre='Validación de la evaluación',
         act=['Evaluación de las viviendas con ingenieros expertos',
              'Concordancia (kappa de Cohen) por parámetro y por clase de vulnerabilidad',
              'Criterios de aceptación fijados antes del análisis'],
         prod=['Grado de acuerdo con los expertos', 'Alcances y límites del UAV en ladera']),
]
RETRO = 'correcciones del experto y reentrenamiento'
RETRO_DE, RETRO_A = 3, 2
ICONOS_FASE = ('mapa', 'dron', 'red_neuronal', 'ficha', 'personas')


def figura_f1():
    # columnas (mm)
    XF, WF = 0.3, 29.0
    XA, WA = XF + WF + 5.0, 83.0
    XP, WP = XA + WA + 5.0, 33.5
    XR = XP + WP + 4.0
    GAP, PAD, CAB = 4.2, 1.6, 6.0
    fig, ax = lienzo(300)   # alto provisional para medir
    altos = []
    for f, ic in zip(FASES, ICONOS_FASE):
        ha_ = alto_vinetas(ax, WA - 2 * PAD, f['act'])
        hp = alto_vinetas(ax, WP - 2 * PAD, f['prod'])
        hf = alto_necesario(ax, WF, 'Fase 0', f['nombre'], fs=FST, fst=FS, icono=ic, ipos='arriba', isz=7.5)
        altos.append(max(ha_, hp) + 2 * PAD if max(ha_, hp) + 2 * PAD > hf else hf)
    plt.close(fig)
    H = CAB + sum(altos) + GAP * (len(FASES) - 1) + 0.6
    fig, ax = lienzo(H)
    for x, w, t in ((XF, WF, 'Fase'), (XA, WA, 'Actividades'), (XP, WP, 'Productos')):
        ax.text(x + w / 2, H - CAB / 2, t, ha='center', va='center', fontsize=FST, fontweight='bold')
    ax.plot([XF, XP + WP], [H - CAB + 1.0] * 2, color=NEGRO, lw=LW)
    y = H - CAB
    centros = []
    for i, (f, h) in enumerate(zip(FASES, altos)):
        y0 = y - h; ym = y0 + h / 2
        # fase: cabecera gris con «Fase n» y el nombre
        caja(ax, XF, y0, WF, h, f'Fase {i + 1}', f['nombre'], relleno=GRIS_CAB, fs=FST, fst=FS,
             icono=ICONOS_FASE[i], ipos='arriba', isz=7.5)
        # actividades
        ax.add_patch(Rectangle((XA, y0), WA, h, fc='white', ec=NEGRO, lw=LW, zorder=1))
        hv = alto_vinetas(ax, WA - 2 * PAD, f['act'])
        vinetas(ax, XA + PAD, ym + hv / 2, WA - 2 * PAD, f['act'])
        # productos
        ax.add_patch(Rectangle((XP, y0), WP, h, fc=GRIS_SUAVE, ec=NEGRO, lw=LW, zorder=1))
        hv = alto_vinetas(ax, WP - 2 * PAD, f['prod'])
        vinetas(ax, XP + PAD, ym + hv / 2, WP - 2 * PAD, f['prod'])
        flecha(ax, (XF + WF, ym), (XA, ym))
        flecha(ax, (XA + WA, ym), (XP, ym))
        if i < len(FASES) - 1:
            flecha(ax, (XF + WF / 2, y0), (XF + WF / 2, y0 - GAP))
        centros.append(ym)
        y = y0 - GAP
    # retroalimentación (línea discontinua por la derecha)
    y1, y2 = centros[RETRO_DE], centros[RETRO_A]
    flecha(ax, (XP + WP, y1), (XR, y1), (XR, y2), (XP + WP, y2), ls=(0, (3, 2)))
    ax.text(XR + 1.6, (y1 + y2) / 2, RETRO, rotation=90, ha='center', va='center', fontsize=6.5, fontstyle='italic')
    guardar(fig, 'F1_fases_articulo_bn')


# ===================================================================================================== M1
F = dict(
    dron=DATA / 'Etapa2_Elementos/para_anotar/dron/DJI_20260910104731_0048_V.jpg',
    sony=DATA / 'Etapa2_Elementos/para_anotar/sony/E014_DSC00738.jpg',
    celular=DATA / 'Etapa2_Elementos/para_anotar/celular/20260910_103651.jpg',
    ladera=DATA / 'Etapa4_Emplazamiento_y_Cubiertas/cubiertas_vista_aerea/DJI_20260910101527_0046_V.jpg',
    cubierta=DATA / 'Etapa4_Emplazamiento_y_Cubiertas/cubiertas_vista_aerea/DJI_20260910101707_0056_V.jpg',
    grieta=DATA / 'Etapa3_Patologias/grietas/muros_y_columnas/20260910_104824.jpg',
    humedad=DATA / 'Etapa3_Patologias/humedad/20260910_103947.jpg',
    acero=DATA / 'Etapa3_Patologias/oxidacion_acero_expuesto/20260910_111809.jpg',
)
CIFRAS = dict(n_fotos=232, n_grupos=39, n_uav=83, n_suelo=149)
T1 = dict(
    area=('Área de estudio', 'Asentamiento de ladera en Lurigancho-Chosica (Lima Este), zona sísmica 4'),
    bd1=('BD-1: elementos estructurales', 'Fotos de fachada anotadas por píxel: {n_fotos} fotos en {n_grupos} grupos '
                                         '({n_uav} del UAV y {n_suelo} desde el suelo)'),
    bd2=('BD-2: patologías', 'Grietas, humedad y acero expuesto: conjuntos públicos y fotos propias'),
    bd3=('BD-3: evaluación', 'Ortofoto, DSM y DTM, distancia láser, croquis y ficha del inspector'),
    publicos=('Conjuntos públicos', 'Grietas: Dais, CrackSeg9k, CUBIT y MCrack1300\nHumedad: BFDD\n'
                                    'Acero: dacl10k, RC2119 y CODEBRIM'),
    mapeo=('Vuelo de mapeo RTK', 'Agisoft Metashape: ortofoto de 5 mm, DSM y DTM de 5 cm'),
    campo=('Visita de campo', 'Croquis con wincha y medidor láser; ficha del inspector: ladrillo, espesor y uso'),
    fotos=('UAV DJI Matrice 4E (telefoto de 168 mm y telémetro láser)', 'Cámara Sony α7 IV (desde la calle)',
           'Celular Galaxy S24 Ultra'),
)


def figura_m1():
    H = 132.0
    fig, ax = lienzo(H)
    XB, WB = 124.0, ANCHO - 124.0 - 0.3      # columna de bases de datos
    XS = 0.3                                  # fuentes
    # cabeceras de columna
    ax.text(XS, H - 2.0, '(a) Fuentes', ha='left', va='center', fontsize=FST, fontweight='bold')
    ax.text(XB, H - 2.0, '(b) Bases de datos', ha='left', va='center', fontsize=FST, fontweight='bold')
    # área de estudio
    ya, ha = H - 21.0, 16.0
    ax.add_patch(Rectangle((XS, ya), XB - 6 - XS, ha, fc=GRIS_SUAVE, ec=NEGRO, lw=LW, zorder=1))
    foto(ax, F['ladera'], XS + 1.5, ya + 1.5, 32, ha - 3)
    t, x = T1['area']
    ax.text(XS + 37, ya + ha / 2 + 2.0, t, ha='left', va='center', fontsize=FST, fontweight='bold')
    bloque_texto(ax, XS + 37, ya + ha / 2 + 0.2, envolver(ax, x, XB - 6 - XS - 39), FS, ha='left')
    separador(ax, ya - 2.5)
    # --- fila 1: BD-1
    y1, h1 = ya - 27.0, 22.0
    foto(ax, F['dron'], XS, y1, 37, h1, T1['fotos'][0])
    foto(ax, F['sony'], XS + 41, y1, 37, h1, T1['fotos'][1])
    foto(ax, F['celular'], XS + 82, y1, 17, h1, T1['fotos'][2])
    caja(ax, XB, y1, WB, h1, T1['bd1'][0], T1['bd1'][1].format(**CIFRAS), relleno=GRIS_CAB, icono='base_datos', isz=8)
    flecha(ax, (XS + 101, y1 + h1 / 2), (XB, y1 + h1 / 2))
    separador(ax, y1 - 9.0)
    # --- fila 2: BD-2
    y2, h2 = y1 - 38.0, 22.0
    ax.text(XS + 31, y2 + h2 + 2.2, 'Fotos propias de cerca', ha='center', va='center', fontsize=FS, fontstyle='italic')
    for k, (n, et) in enumerate((('grieta', 'grieta'), ('humedad', 'humedad'), ('acero', 'acero expuesto'))):
        foto(ax, F[n], XS + k * 21.5, y2, 19, h2, et)
    caja(ax, XS + 66, y2, 52, h2, *T1['publicos'], ha='left', icono='grieta', isz=8)
    caja(ax, XB, y2, WB, h2, *T1['bd2'], relleno=GRIS_CAB, icono='base_datos', isz=8)
    flecha(ax, (XS + 118, y2 + h2 / 2), (XB, y2 + h2 / 2))
    separador(ax, y2 - 6.5)
    # --- fila 3: BD-3
    y3, h3 = y2 - 33.0, 22.0
    foto(ax, F['cubierta'], XS, y3, 30, h3, 'UAV: vista cenital')
    caja(ax, XS + 34, y3, 40, h3, *T1['mapeo'], icono='dron', isz=8)
    caja(ax, XS + 78, y3, 40, h3, *T1['campo'], icono='ficha', isz=8)
    caja(ax, XB, y3, WB, h3, *T1['bd3'], relleno=GRIS_CAB, icono='base_datos', isz=8)
    flecha(ax, (XS + 118, y3 + h3 / 2), (XB, y3 + h3 / 2))
    guardar(fig, 'M1_obtencion_datos_bn')


# ===================================================================================================== M2
T2 = dict(
    etapas=('1. Preparación de los datos', '2. Modelado', '3. Evaluación', '4. Despliegue'),
    pistas=(('Estructura', '(BD-1)', 'casa'), ('Patologías', '(BD-2)', 'grieta'), ('Cuántico', '(BD-1 y BD-2)', 'cuantico')),
    celdas=(
        ('Máscaras de 6 clases y 255 («no cuenta»); particiones agrupadas por vivienda',
         'SegFormer-B2, Mask2Former, DeepLabV3+ y DINOv2 (B y L); 5 particiones × 3 semillas',
         'IoU, mIoU e IoU de borde con una regla fijada antes',
         'Modelo A (DINOv2-B congelado y cabeza multicapa): pisos, ejes y confinamiento'),
        ('Grietas: 14 861 imágenes públicas, MCrack1300 y negativos; humedad: BFDD y 47 fotos',
         'DeepLabV3+ con EfficientNet-B3; pérdida BCE + Dice',
         'Dice, IoU, precisión y exhaustividad en prueba agrupada y de campo',
         'Patologías por elemento (muro, columna y viga)'),
        ('Recortes de la salida del modelo de elementos, descritos con rasgos de DINOv2',
         'QSVM simulado (kernel cuántico) frente a SVM, ResNet-18 y CNN',
         'F1 macro con la misma partición que los modelos clásicos',
         'Revisor de zonas de duda solo si supera al modelo clásico'),
    ),
    retro='si el candidato no cumple la regla, se vuelve a preparar los datos o a modelar',
    equipo=('Entorno de cómputo:', 'GPU NVIDIA GeForce RTX 5090 (32 GB), CPU Intel Core i9 de 14.ª generación, '
                                   '128 GB de RAM; Python y PyTorch con precisión mixta'),
)


def figura_m2():
    XL, WL = 0.3, 22.0
    X0, G = XL + WL + 3.0, 3.6
    WC = (ANCHO - 0.3 - X0 - 3 * G) / 4
    xs = [X0 + k * (WC + G) for k in range(4)]
    HC, GR = 8.6, 2.6
    fig, ax = lienzo(200)
    altos = [max([alto_necesario(ax, WC, texto=t) for t in fila] +
                 [alto_necesario(ax, WL, nom, bd, icono=ic, ipos='arriba', isz=8)])
             for fila, (nom, bd, ic) in zip(T2['celdas'], T2['pistas'])]
    plt.close(fig)
    H = 1 + HC + 2.6 + sum(altos) + 2 * GR + 9 + 9.6
    fig, ax = lienzo(H)
    yh = H - 1 - HC
    for k, (x, et) in enumerate(zip(xs, T2['etapas'])):
        caja(ax, x, yh, WC, HC, et, relleno=GRIS_CAB)
        if k < 3:
            flecha(ax, (x + WC, yh + HC / 2), (x + WC + G, yh + HC / 2))
    y = yh - 2.6
    for (nom, bd, ic), fila, h in zip(T2['pistas'], T2['celdas'], altos):
        y -= h
        caja(ax, XL, y, WL, h, nom, bd, relleno=GRIS_SUAVE, icono=ic, ipos='arriba', isz=8)
        for x, txt in zip(xs, fila):
            caja(ax, x, y, WC, h, texto=txt)
        y -= GR
    yb = y + GR
    # retroalimentación: de Evaluación a Preparación, por debajo
    yr = yb - 4.0
    flecha(ax, (xs[2] + WC / 2, yb), (xs[2] + WC / 2, yr), (xs[0] + WC / 2, yr), (xs[0] + WC / 2, yb), ls=(0, (3, 2)))
    ax.text((xs[0] + xs[2] + WC) / 2, yr - 0.8, T2['retro'], ha='center', va='top', fontsize=6.5, fontstyle='italic')
    # entorno de cómputo
    ye, he = 0.5, 8.6
    ax.add_patch(Rectangle((XL, ye), ANCHO - 0.6, he, fc='white', ec=NEGRO, lw=LW, zorder=1))
    ICONOS['computadora'](ax, XL + 1.4, ye + 0.8, he - 1.6)
    ax.text(XL + 10.0, ye + he / 2, T2['equipo'][0], ha='left', va='center', fontsize=FS, fontweight='bold')
    bloque_texto(ax, XL + 34, ye + he / 2 + alto_linea(FS), envolver(ax, T2['equipo'][1], ANCHO - 37), FS, ha='left')
    guardar(fig, 'M2_fase3_modelos_bn')


# ===================================================================================================== M3
T3 = dict(
    etapas=(('Etapa 1', 'Presentación a los expertos',
             'Versión inicial: método simplificado de densidad de muros y cortante (Mosqueira y Tarque)'),
            ('Etapa 2', 'Presentación con las observaciones corregidas',
             'Índice de Benedetti–Petrini con pesos de Cervera et al., E.070, E.030 y AIS 410-23'),
            ('Etapa 3', 'Protocolo final',
             '11 parámetros, cada uno con su fuente (UAV, modelo o inspector); resultado como rango y '
             'experto en el bucle (Figura 10)')),
    obs=('Observación: el método simplificado está desactualizado',
         'Observación: no se ve la relación con los datos del UAV'),
    accion='se corrige',
)


def figura_m3():
    WE, WO = 35.0, 21.5
    G = (ANCHO - 0.6 - 3 * WE - 2 * WO) / 4
    xs = [0.3, 0.3 + WE + 2 * G + WO, 0.3 + 2 * (WE + 2 * G + WO)]
    HCAB, HE = 15.0, 41.0
    H = HE + 2.0
    fig, ax = lienzo(H)
    y0 = 1.0
    for k, (x, (et, nom, txt)) in enumerate(zip(xs, T3['etapas'])):
        caja(ax, x, y0, WE, HE - HCAB, texto=txt)
        caja(ax, x, y0 + HE - HCAB, WE, HCAB, et, nom, relleno=GRIS_CAB, fs=FS, fst=FST,
             icono=('personas', 'personas', 'ficha')[k], isz=8)
    ym = y0 + (HE - HCAB) / 2
    for k, o in enumerate(T3['obs']):
        xo = xs[k] + WE + G
        caja(ax, xo, ym - 8, WO, 16, texto=o, ls=(0, (3, 2)), cursiva=True, fs=6.8)
        flecha(ax, (xs[k] + WE, ym), (xo, ym))
        flecha(ax, (xo + WO, ym), (xs[k + 1], ym))
        ax.text(xo + WO / 2, ym - 9.0, T3['accion'], ha='center', va='top', fontsize=6.5, fontstyle='italic')
    guardar(fig, 'M3_protocolo_tres_etapas_bn')


# ===================================================================================================== M4
T4 = dict(
    fila1=(('Fotos de fachada', 'UAV (telefoto y telémetro láser) y desde el suelo'),
           ('Modelos de la Fase 3', 'Segmentación de elementos y de patologías'),
           ('Indicadores', 'Pisos, ejes de columna, confinamiento, medidas en cm y patologías por elemento')),
    fila2=(('Experto en el bucle', 'Revisa primero las zonas de duda, corrige las máscaras y completa lo que no se ve'),
           ('Índice de vulnerabilidad', '11 parámetros con clase A–D, peso W y puntaje K; rango si falta un dato'),
           ('Resultado', 'Baja (< 20), media (20–40), alta (≥ 40) o «no determinable»')),
    bd3=('BD-3', 'Ortofoto, DSM y DTM, croquis y ficha del inspector'),
)


def figura_m4():
    WB, HB = 44.0, 19.0
    G = (ANCHO - 0.6 - 3 * WB) / 2
    xs = [0.3, 0.3 + WB + G, 0.3 + 2 * (WB + G)]
    H = 65.0
    y1, y2 = H - 1 - HB, 1.0
    fig, ax = lienzo(H)
    for fila, y, rel, ics in ((T4['fila1'], y1, ('white', 'white', 'white'), ('dron', 'red_neuronal', 'casa')),
                              (T4['fila2'], y2, (GRIS_SUAVE, 'white', GRIS_CAB), ('persona', 'indicador', 'niveles'))):
        for x, (t, txt), r, ic in zip(xs, fila, rel, ics):
            caja(ax, x, y, WB, HB, t, txt, relleno=r, icono=ic, isz=8.5)
        for k in range(2):
            flecha(ax, (xs[k] + WB, y + HB / 2), (xs[k + 1], y + HB / 2))
    # de Indicadores al Experto: baja, cruza a la izquierda y baja
    yl = y1 - 4.0
    flecha(ax, (xs[2] + WB / 2, y1), (xs[2] + WB / 2, yl), (xs[0] + WB / 2, yl), (xs[0] + WB / 2, y2 + HB))
    # BD-3 entra al índice
    wb3, hb3 = 40.0, 14.5
    xb3, yb3 = xs[1] + (WB - wb3) / 2, y2 + HB + 4.5
    caja(ax, xb3, yb3, wb3, hb3, *T4['bd3'], relleno=GRIS_SUAVE, fs=6.8, icono='base_datos', isz=8)
    flecha(ax, (xb3 + wb3 / 2, yb3), (xb3 + wb3 / 2, y2 + HB))
    guardar(fig, 'M4_proceso_final_evaluacion_bn')


# ===================================================================================================== M5
T5 = dict(
    casas=('{n} viviendas', 'De la zona de estudio, visitadas con los ingenieros expertos'),
    expertos=('Ingenieros expertos', 'Evalúan cada vivienda con la ficha sin ver la salida del sistema (a ciegas)'),
    sistema=('Sistema propuesto', 'Protocolo final con el modelo que no vio esa vivienda'),
    compara=('Comparación', 'Kappa de Cohen con IC 95 % por remuestreo de grupos; 11 ítems y clase global'),
    criterio=('Criterio fijado antes', 'Acuerdo suficiente si el límite inferior del IC es ≥ 0,40; el sistema pasa '
                                       'si su kappa no queda más de 0,10 bajo el de los expertos'),
    n=45,
)


def figura_m5():
    H, YC = 48.0, 24.0                     # YC: eje horizontal de la figura
    HX = 21.0                              # alto de expertos, sistema y comparación
    fig, ax = lienzo(H)
    c = T5['casas']
    caja(ax, 0.3, YC - 12.5, 27, 25, c[0].format(n=T5['n']), c[1], relleno=GRIS_SUAVE, icono='casas', ipos='arriba', isz=9)
    ye, ys = H - 1 - HX, 1.0
    caja(ax, 36.5, ye, 36, HX, *T5['expertos'], icono='personas', isz=8.5)
    caja(ax, 36.5, ys, 36, HX, *T5['sistema'], icono='computadora', isz=8.5)
    caja(ax, 81.5, YC - HX / 2, 36, HX, *T5['compara'], icono='balanza', isz=8.5)
    caja(ax, 124.0, YC - 12.75, ANCHO - 124.3, 25.5, *T5['criterio'], relleno=GRIS_CAB, icono='check', isz=8)
    xm, xm2 = (27.3 + 36.5) / 2, (72.5 + 81.5) / 2
    yE, yS = ye + HX / 2, ys + HX / 2
    flecha(ax, (27.3, YC), (xm, YC), (xm, yE), (36.5, yE))
    flecha(ax, (xm, YC), (xm, yS), (36.5, yS))
    flecha(ax, (72.5, yE), (xm2, yE), (xm2, YC), (81.5, YC))
    ax.plot([72.5, xm2, xm2], [yS, yS, YC], color=NEGRO, lw=LWF, solid_joinstyle='miter', zorder=3)
    flecha(ax, (117.5, YC), (124.0, YC))
    guardar(fig, 'M5_validacion_evaluacion_bn')


if __name__ == '__main__':
    import sys
    for n in sys.argv[1:] or ['f1', 'm1', 'm2', 'm3', 'm4', 'm5']:
        globals()[f'figura_{n}']()
