"""Figuras de Materiales y Métodos (manuscrito CEJ). PNG 300 dpi + SVG.
Ejecutar con un Python que tenga matplotlib y Pillow:  python generar_figuras_metodos.py
Los textos y cifras se cambian en los diccionarios de cada figura, no en la imagen.
Fotos: solo fotos sin rostros (columna «personas» vacía en Data/indice_fotos.csv) y sin carteles políticos.
"""
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from PIL import Image

OUT = Path(__file__).parent
TITULOS = False  # True = dibuja el título dentro de la imagen (para diapositivas)
DATA = Path(r'E:/Projects/deep learning/SOCIS/Data')
plt.rcParams.update({'font.family': 'DejaVu Sans', 'svg.fonttype': 'none'})
C = dict(captura=('#E3EEF9', '#2F6DB5'), proceso=('#E2F3EE', '#1D7A60'), valida=('#FBF0DC', '#A4690F'),
         result=('#EAF3DE', '#3B6D11'), datos=('#EEEDFE', '#534AB7'), gris=('#F1EFE8', '#5F5E5A'),
         rojo=('#FBE7E5', '#A33A2C'))


def lienzo(w, h):
    fig, ax = plt.subplots(figsize=(w / 10, h / 10)); ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis('off')
    return fig, ax


def caja(ax, x, y, w, h, tipo='proceso', titulo='', texto='', fs=8.2, lleno=False, ls='-', lw=1.1, ta='center'):
    f, e = C[tipo]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.15,rounding_size=0.9',
                                fc=e if lleno else f, ec=e, lw=lw, ls=ls))
    col_t, col_x = ('white', 'white') if lleno else (e, '#222')
    if titulo and texto:
        ax.text(x + w / 2, y + h - 1.6, titulo, ha='center', va='top', fontsize=fs + 0.8, fontweight='bold', color=col_t)
        xx = x + w / 2 if ta == 'center' else x + 1.0
        ax.text(xx, y + h - 4.4, texto, ha=ta, va='top', fontsize=fs, color=col_x, linespacing=1.3)
    elif titulo:
        ax.text(x + w / 2, y + h / 2, titulo, ha='center', va='center', fontsize=fs + 0.8, fontweight='bold', color=col_t,
                linespacing=1.2)
    return (x, y, w, h)


def foto(ax, ruta, x, y, w, h, etiqueta='', tipo='captura'):
    """Pega una foto recortada al rectángulo (x, y, w, h) en coordenadas del lienzo."""
    im = Image.open(ruta).convert('RGB')
    W, H = im.size; r = w / h
    if W / H > r:
        nw = int(H * r); im = im.crop(((W - nw) // 2, 0, (W - nw) // 2 + nw, H))
    else:
        nh = int(W / r); im = im.crop((0, (H - nh) // 2, W, (H - nh) // 2 + nh))
    im.thumbnail((900, 900))
    ax.imshow(im, extent=(x, x + w, y, y + h), zorder=2, interpolation='lanczos')
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=C[tipo][1], lw=1.2, zorder=3))
    if etiqueta:
        ax.text(x + w / 2, y - 0.8, etiqueta, ha='center', va='top', fontsize=7.4, color='#222', linespacing=1.2)


def flecha(ax, a, b, color='#555', ls='-', lw=1.2, rad=0.0, texto='', fs=7.2):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=10, lw=lw, color=color, ls=ls,
                                 connectionstyle=f'arc3,rad={rad}', shrinkA=1, shrinkB=1, zorder=4))
    if texto:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.9, texto, ha='center', va='bottom', fontsize=fs, color=color,
                style='italic')


def guardar(fig, nombre):
    fig.subplots_adjust(0.003, 0.003, 0.997, 0.997)
    for ext in ('png', 'svg'):
        fig.savefig(OUT / f'{nombre}.{ext}', dpi=300)
    plt.close(fig)
    # recorta el borde blanco del PNG (queda un margen de 24 px)
    from PIL import ImageChops
    im = Image.open(OUT / f'{nombre}.png').convert('RGB')
    caja_util = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    if caja_util:
        x0, y0, x1, y1 = caja_util
        im.crop((max(0, x0 - 24), max(0, y0 - 24), min(im.width, x1 + 24), min(im.height, y1 + 24))).save(OUT / f'{nombre}.png', dpi=(300, 300))
    print('ok', nombre)


# =====================================================================================================
# Figura M1: obtención de los datos (tres bases de datos según su uso), con fotos reales
# =====================================================================================================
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
T1 = dict(  # textos de la figura M1 (cifras a confirmar en la ficha técnica)
    titulo='Obtención de los datos: tres bases de datos según su uso',
    area='Área de estudio: asentamiento de ladera en\nLurigancho-Chosica (Lima Este), zona sísmica 4',
    bd1=('BD-1 · Elementos estructurales', 'fotos de fachada anotadas\n{n_fotos} fotos · {n_grupos} grupos\n({n_uav} UAV · {n_suelo} desde el suelo)'),
    bd2=('BD-2 · Patologías', 'grietas, humedad y\nacero expuesto: datos\npúblicos + fotos propias'),
    bd3=('BD-3 · Evaluación', 'ortofoto, DSM y DTM,\ndistancia láser, croquis\ny ficha del inspector'),
    publicos=('Datos públicos', 'grietas: Dais, CrackSeg9k,\nCUBIT, MCrack1300\nhumedad: BFDD\nacero: dacl10k, RC2119,\nCODEBRIM y otros'),
    mapeo=('Vuelo de mapeo RTK', '15-oct-2025\nAgisoft Metashape:\nortofoto de 5 mm,\nDSM y DTM de 5 cm'),
    campo=('Visita de campo', 'croquis con medidas\n(wincha y medidor láser)\nficha del inspector:\nladrillo, espesor, uso'),
)
CIFRAS = dict(n_fotos=232, n_grupos=39, n_uav=83, n_suelo=149)


def bloque(ax, x, y, w, h, tipo, par, fs=7.4):
    caja(ax, x, y, w, h, tipo)
    ax.text(x + w / 2, y + h - 1.4, par[0], ha='center', va='top', fontsize=fs + 0.8, color=C[tipo][1], fontweight='bold')
    ax.text(x + w / 2, y + h - 4.6, par[1], ha='center', va='top', fontsize=fs, color='#222', linespacing=1.28)


def figura_m1():
    W, H = 132, 92
    fig, ax = lienzo(W, H)
    TITULOS and ax.text(W / 2, H - 2.2, T1['titulo'], ha='center', va='center', fontsize=11, fontweight='bold', color='#222')
    # área de estudio con foto de la ladera
    caja(ax, 2, H - 14.5, W - 4, 10.2, 'gris')
    foto(ax, F['ladera'], 3.2, H - 13.6, 21, 8.4, tipo='gris')
    ax.text(28, H - 9.4, T1['area'], ha='left', va='center', fontsize=8.6, color='#333', fontweight='bold', linespacing=1.3)
    ax.text(3, H - 17.3, 'Fuentes', fontsize=8.8, fontweight='bold', color='#555', va='center')
    ax.text(97, H - 17.3, 'Bases de datos', fontsize=8.8, fontweight='bold', color='#555', va='center')
    XB, WB = 97, 33
    # --- fila 1: estructura
    y1 = 52
    foto(ax, F['dron'], 3, y1, 27, 18, 'UAV DJI Matrice 4E\n(telefoto 168 mm y telémetro láser)')
    foto(ax, F['sony'], 33, y1, 27, 18, 'Cámara Sony α7 IV\n(desde la calle)')
    foto(ax, F['celular'], 63, y1, 13.5, 18, 'Celular\nGalaxy S24 Ultra')
    caja(ax, XB, y1 + 1, WB, 16, 'captura', titulo=T1['bd1'][0], texto=T1['bd1'][1].format(**CIFRAS))
    flecha(ax, (78, y1 + 9), (XB - 0.6, y1 + 9), color=C['captura'][1], lw=1.6)
    # --- fila 2: patologías
    y2 = 27.5
    for k, (n, et) in enumerate((('grieta', 'grieta'), ('humedad', 'humedad'), ('acero', 'acero expuesto'))):
        foto(ax, F[n], 3 + k * 15, y2, 13, 16, et, tipo='rojo')
    ax.text(23.5, y2 + 17.1, 'Fotos propias de cerca', ha='center', fontsize=7.6, color=C['rojo'][1], fontweight='bold')
    bloque(ax, 50, y2 - 1.2, 26, 19, 'datos', T1['publicos'])
    caja(ax, XB, y2, WB, 16, 'rojo', titulo=T1['bd2'][0], texto=T1['bd2'][1])
    flecha(ax, (78, y2 + 8), (XB - 0.6, y2 + 8), color=C['rojo'][1], lw=1.6)
    # --- fila 3: evaluación
    y3 = 3.5
    foto(ax, F['cubierta'], 3, y3 + 2, 21, 14, 'UAV: vista superior (cubierta)')
    bloque(ax, 27, y3, 23, 17, 'captura', T1['mapeo'])
    bloque(ax, 53, y3, 23, 17, 'valida', T1['campo'])
    caja(ax, XB, y3 + 0.5, WB, 16, 'valida', titulo=T1['bd3'][0], texto=T1['bd3'][1])
    flecha(ax, (78, y3 + 8.5), (XB - 0.6, y3 + 8.5), color=C['valida'][1], lw=1.6)
    for yy in (y1 - 5.4, y2 - 3.2):
        ax.plot([2, W - 2], [yy, yy], color='#CCC', lw=0.8, ls=(0, (3, 3)))
    guardar(fig, 'M1_obtencion_datos')


# =====================================================================================================
# Figura M2: esquema interno de la Fase 3 (adaptado de CRISP-DM, sin «comprensión del negocio»)
# =====================================================================================================
T2 = dict(
    titulo='Fase 3: desarrollo de los modelos (esquema adaptado de CRISP-DM)',
    etapas=('1 · Preparación\nde los datos', '2 · Modelado', '3 · Evaluación', '4 · Despliegue\n(prototipo)'),
    pistas=(('Estructura', 'BD-1', 'captura'), ('Patologías', 'BD-2', 'rojo'), ('Cuántico', 'BD-1/BD-2', 'datos')),
    celdas=(
        ('anotación de máscaras:\n6 clases + 255 «no cuenta»\nparticiones agrupadas\npor vivienda (sin fuga)',
         'SegFormer-B2, Mask2Former,\nDeepLabV3+, DINOv2 (B y L)\nvalidación cruzada:\n5 particiones × 3 semillas',
         'IoU, mIoU e IoU de borde\nregla fijada antes:\n(IoU col. + IoU banda)/2\nmejora en ≥4 de 5, ≥+0,01',
         'modelo seleccionado:\nDINOv2-B congelado +\ncabeza multicapa\n→ pisos, ejes, confinamiento'),
        ('grietas: 14 861 imágenes\npúblicas + MCrack1300 y\nnegativos de mampostería\nhumedad: BFDD + 47 fotos',
         'DeepLabV3+\n(EfficientNet-B3)\ngrietas: Dice + BCE\nhumedad: preentrenado\nen BFDD y afinado',
         'Dice, IoU, precisión y\nexhaustividad en prueba\nagrupada; prueba de campo\ncon muros sanos',
         'patologías por elemento\n(muro, columna, viga)\nen la ficha de\nla vivienda'),
        ('recortes de la salida\ndel modelo de elementos\ncaracterísticas DINOv2\nreducidas a 8',
         'QSVM simulado\n(kernel cuántico)\nfrente a SVM clásico,\nResNet-18 y CNN',
         'F1 macro por recorte\ncon la misma partición\nque los modelos\nclásicos',
         'revisor de las zonas\nde duda solo si mejora\nal modelo clásico'),
    ),
    retro='si el candidato no cumple la regla: se vuelve a preparar los datos o a modelar',
    equipo=('Entorno de cómputo', 'GPU NVIDIA GeForce RTX 5090 (32 GB) · CPU Intel Core i9 de 14.ª generación · '
                                  '128 GB de RAM · Python y PyTorch con precisión mixta'),
)


def figura_m2():
    W, H = 132, 82
    fig, ax = lienzo(W, H)
    TITULOS and ax.text(W / 2, H - 2.4, T2['titulo'], ha='center', va='center', fontsize=11, fontweight='bold', color='#222')
    X0, WC, G = 21, 26.3, 1.6
    xs = [X0 + k * (WC + G) for k in range(4)]
    yh, hh = H - 12.5, 7.5
    for k, (x, et) in enumerate(zip(xs, T2['etapas'])):
        caja(ax, x, yh, WC, hh, 'proceso', titulo=et, lleno=True, fs=8.2)
        if k < 3:
            flecha(ax, (x + WC + 0.1, yh + hh / 2), (x + WC + G - 0.1, yh + hh / 2), color=C['proceso'][1], lw=1.4)
    HR, GR = 16.0, 2.4
    for i, ((nom, bd, tipo), fila) in enumerate(zip(T2['pistas'], T2['celdas'])):
        y = yh - 2.4 - (i + 1) * HR - i * GR
        caja(ax, 2, y, 17, HR, tipo, lleno=True, titulo=f'{nom}\n({bd})', fs=8.4)
        for x, txt in zip(xs, fila):
            caja(ax, x, y, WC, HR, tipo)
            ax.text(x + WC / 2, y + HR / 2, txt, ha='center', va='center', fontsize=8.3, color='#222', linespacing=1.34)
    yb = yh - 2.4 - 3 * HR - 2 * GR
    # retroalimentación: de Evaluación hacia Preparación
    yr = yb - 3.2
    ax.add_patch(FancyArrowPatch((xs[2] + WC / 2, yb - 0.3), (xs[0] + WC / 2, yb - 0.3), arrowstyle='-|>',
                                 mutation_scale=10, lw=1.2, color=C['valida'][1], ls=(0, (4, 2)),
                                 connectionstyle='bar,fraction=-0.08', zorder=4))
    ax.text((xs[0] + xs[2] + WC) / 2, yr - 0.4, T2['retro'], ha='center', va='top', fontsize=7.4,
            color=C['valida'][1], style='italic')
    caja(ax, 2, 1.5, W - 4, 6.6, 'gris')
    ax.text(4, 4.8, T2['equipo'][0] + ':', ha='left', va='center', fontsize=8.2, fontweight='bold', color=C['gris'][1])
    ax.text(20.5, 4.8, T2['equipo'][1], ha='left', va='center', fontsize=8.2, color='#222')
    guardar(fig, 'M2_fase3_modelos')


# =====================================================================================================
# Figura M3: validación del protocolo con expertos en tres etapas
# =====================================================================================================
T3 = dict(
    titulo='Protocolo de evaluación: revisión con expertos en tres etapas',
    etapas=(
        ('Etapa 1', 'Presentación a los expertos',
         'versión inicial:\nmétodo simplificado de\ndensidad de muros y\ncortante (Mosqueira–Tarque)'),
        ('Etapa 2', 'Presentación con las\nobservaciones corregidas',
         'índice de vulnerabilidad\nde Benedetti–Petrini con\npesos de Cervera et al.\n+ E.070, E.030 y AIS 410'),
        ('Etapa 3', 'Protocolo final',
         '11 parámetros; cada uno\nindica su fuente (UAV,\nmodelo o inspector),\nrango de clases y experto\nen el bucle (Figura 10)'),
    ),
    obs=('Observación: el método\nsimplificado está\ndesactualizado',
         'Observación: no se ve\nla relación con los\ndatos del UAV'),
    accion='se corrige',
)


def figura_m3():
    W, H = 132, 50
    fig, ax = lienzo(W, H)
    TITULOS and ax.text(W / 2, H - 2.4, T3['titulo'], ha='center', va='center', fontsize=11, fontweight='bold', color='#222')
    WE, G = 30, 19.5
    xs = [2.5, 2.5 + WE + G, 2.5 + 2 * (WE + G)]
    yE, hE = 4, 37
    tipos = ('captura', 'captura', 'result')
    for k, (x, (et, nom, txt)) in enumerate(zip(xs, T3['etapas'])):
        caja(ax, x, yE, WE, hE, tipos[k])
        caja(ax, x, yE + hE - 10, WE, 10, tipos[k], titulo=f'{et}\n{nom}', lleno=True, fs=8.4)
        ax.text(x + WE / 2, yE + (hE - 10) / 2, txt, ha='center', va='center', fontsize=8.2, color='#222',
                linespacing=1.35)
    ym = yE + (hE - 10) / 2
    for k, o in enumerate(T3['obs']):
        x0 = xs[k] + WE
        xo, wo = x0 + 2.2, G - 4.4
        caja(ax, xo, ym - 8, wo, 16, 'valida')
        ax.text(xo + wo / 2, ym, o, ha='center', va='center', fontsize=7.4, color=C['valida'][1], linespacing=1.3,
                style='italic')
        flecha(ax, (x0 + 0.2, ym), (xo - 0.1, ym), color=C['valida'][1], lw=1.4)
        flecha(ax, (xo + wo + 0.1, ym), (xs[k + 1] - 0.2, ym), color=C['captura'][1], lw=1.6)
        ax.text(xo + wo / 2, ym - 9.2, T3['accion'], ha='center', va='top', fontsize=7.6, color=C['captura'][1],
                style='italic')
    guardar(fig, 'M3_protocolo_tres_etapas')


# =====================================================================================================
# Figura M4: proceso final de evaluación (protocolo con experto en el bucle)
# =====================================================================================================
T4 = dict(
    titulo='Proceso final de evaluación de la vivienda',
    fila1=(('Fotos de fachada', 'UAV (telefoto y láser)\ny desde el suelo', 'captura'),
           ('Modelos', 'segmentación de elementos\ny de patologías\n(Fase 3)', 'proceso'),
           ('Indicadores', 'pisos, ejes de columna,\nconfinamiento, patologías\npor elemento, medidas en cm', 'proceso')),
    fila2=(('Experto en el bucle', 'revisa primero las zonas de\nduda, corrige las máscaras y\ncompleta lo que no se ve', 'valida'),
           ('Índice de vulnerabilidad', '11 parámetros con clase\nA–D; peso W y puntaje K\nrango si falta un dato', 'datos'),
           ('Resultado', 'baja (< 20) · media (20–40)\nalta (≥ 40)\no «no determinable»', 'result')),
    bd3=('BD-3 · datos de evaluación', 'ortofoto, DSM y DTM · croquis\nficha del inspector'),
)


def figura_m4():
    W, H = 132, 64
    fig, ax = lienzo(W, H)
    TITULOS and ax.text(W / 2, H - 2.4, T4['titulo'], ha='center', va='center', fontsize=11, fontweight='bold', color='#222')
    WB, HB, G = 36, 16, 9
    xs = [3, 3 + WB + G, 3 + 2 * (WB + G)]
    y1, y2 = 41, 4
    for fila, y in ((T4['fila1'], y1), (T4['fila2'], y2)):
        for x, (t, txt, tipo) in zip(xs, fila):
            bloque(ax, x, y, WB, HB, tipo, (t, txt), fs=8.0)
    for k in range(2):
        flecha(ax, (xs[k] + WB + 0.3, y1 + HB / 2), (xs[k + 1] - 0.3, y1 + HB / 2), lw=1.6)
        flecha(ax, (xs[k] + WB + 0.3, y2 + HB / 2), (xs[k + 1] - 0.3, y2 + HB / 2), lw=1.6)
    # de Indicadores (arriba derecha) al Experto (abajo izquierda): baja, cruza y vuelve a bajar
    yl = y1 - 3.2
    xa, xb = xs[2] + WB / 2, xs[0] + WB / 2
    ax.plot([xa, xa, xb], [y1 - 0.3, yl, yl], color='#555', lw=1.6, zorder=4, solid_joinstyle='miter')
    flecha(ax, (xb, yl), (xb, y2 + HB + 0.3), lw=1.6)
    # BD-3 entra al índice
    wb3, hb3 = WB - 6, 10.5
    xb3, yb3 = xs[1] + 3, y2 + HB + 3.2
    caja(ax, xb3, yb3, wb3, hb3, 'valida')
    ax.text(xb3 + wb3 / 2, yb3 + hb3 - 1.3, T4['bd3'][0], ha='center', va='top', fontsize=8.2,
            fontweight='bold', color=C['valida'][1])
    ax.text(xb3 + wb3 / 2, yb3 + hb3 - 4.4, T4['bd3'][1], ha='center', va='top', fontsize=7.4,
            color='#222', linespacing=1.25)
    flecha(ax, (xb3 + wb3 / 2, yb3 - 0.2), (xb3 + wb3 / 2, y2 + HB + 0.3), color=C['valida'][1], lw=1.4)
    guardar(fig, 'M4_proceso_final_evaluacion')


# =====================================================================================================
# Figura M5: validación de la evaluación (comparación a ciegas con los expertos)
# =====================================================================================================
T5 = dict(
    titulo='Validación de la evaluación',
    casas=('{n} viviendas', 'de la zona de estudio\nvisitadas con los\ningenieros expertos'),
    expertos=('Ingenieros expertos', 'evalúan cada vivienda con\nla ficha, sin ver la salida\ndel sistema (a ciegas)'),
    sistema=('Sistema propuesto', 'protocolo final con el\nmodelo que no vio\nesa vivienda'),
    compara=('Comparación', 'kappa de Cohen con IC 95 %\npor remuestreo de grupos\n11 ítems + clase global'),
    criterio=('Criterio fijado antes', 'acuerdo suficiente si el IC\ninferior es ≥ 0,40; el sistema\npasa si su kappa no queda\n> 0,10 bajo el de los expertos'),
    n=45,
)


def figura_m5():
    W, H = 132, 40
    fig, ax = lienzo(W, H)
    TITULOS and ax.text(W / 2, H - 2.4, T5['titulo'], ha='center', va='center', fontsize=11, fontweight='bold', color='#222')
    c = T5['casas']
    bloque(ax, 3, 11, 25, 17, 'captura', (c[0].format(n=T5['n']), c[1]), fs=8.0)
    bloque(ax, 38, 21, 28, 13.5, 'valida', T5['expertos'], fs=7.8)
    bloque(ax, 38, 2.5, 28, 13.5, 'proceso', T5['sistema'], fs=7.8)
    bloque(ax, 76, 11, 26, 17, 'datos', T5['compara'], fs=7.8)
    bloque(ax, 105, 9, 25, 21, 'result', T5['criterio'], fs=7.6)
    flecha(ax, (28.3, 22), (37.7, 27.5), lw=1.5)
    flecha(ax, (28.3, 17), (37.7, 9.5), lw=1.5)
    flecha(ax, (66.3, 27.5), (75.7, 22), lw=1.5)
    flecha(ax, (66.3, 9.5), (75.7, 17), lw=1.5)
    flecha(ax, (102.3, 19.5), (104.7, 19.5), lw=1.5)
    guardar(fig, 'M5_validacion_evaluacion')


if __name__ == '__main__':
    import sys
    pedidas = sys.argv[1:] or ['m1', 'm2', 'm3', 'm4', 'm5']
    for n in pedidas:
        globals()[f'figura_{n}']()
