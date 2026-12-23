"""Figura 1 del artículo: fases de la investigación (versión para el paper).
Reutiliza el dibujo de ../diagramas_tesis/generar_fases_tesis.py SIN modificarlo: lee su código,
cambia la lista FASES (la anotación y la partición pasan a la Fase 3, como en el esquema CRISP-DM),
quita el título interno (lo da la leyenda) y guarda aquí como F1_fases_articulo.png/.svg.
Ejecutar:  python generar_F1_fases_articulo.py
"""
from pathlib import Path
import re

AQUI = Path(__file__).parent
FUENTE = AQUI.parent / 'diagramas_tesis' / 'generar_fases_tesis.py'

FASES_ARTICULO = '''FASES = [
    dict(nombre='Planificación y contextualización del estudio', tipo='gris',
         act=['Contexto: vivienda autoconstruida de albañilería confinada en laderas',
              'Área de estudio: asentamiento de ladera en Lurigancho-Chosica (zona sísmica 4)',
              'Datos necesarios, fuentes y equipos (UAV, cámaras y estación de cómputo)',
              'Permisos y consentimiento de los propietarios',
              'Plan de vuelo del operador del UAV (mapeo RTK y fachadas)'],
         prod=['Área y alcance del estudio', 'Plan de vuelo y de captura']),
    dict(nombre='Obtención de los datos', tipo='captura',
         act=['BD-1 (estructura): fotos de fachada con UAV DJI Matrice 4E, cámara Sony α7 IV y celular',
              'BD-2 (patologías): conjuntos públicos de grietas, humedad y acero expuesto, y fotos propias de cerca',
              'BD-3 (evaluación): vuelo de mapeo RTK → ortofoto, DSM y DTM; distancia láser; croquis y ficha del inspector'],
         prod=['Tres bases de datos según su uso', 'Ortofoto y modelos de elevación']),
    dict(nombre='Desarrollo de los modelos inteligentes y cuánticos', tipo='proceso',
         act=['Preparación: anotación por píxel de 6 clases y partición agrupada por vivienda, sin fuga',
              'Modelado: CNN, transformadores y modelos fundacionales (DINOv2); DeepLabV3+ para patologías',
              'Modelo cuántico: QSVM simulado frente a clasificadores clásicos',
              'Evaluación con una regla de decisión fijada antes (IoU, mIoU, IoU de borde, Dice)',
              'Despliegue: prototipo (app y servidor) con indicadores y mapa de incertidumbre'],
         prod=['Modelos seleccionados', 'Indicadores por vivienda', 'Prototipo desplegado']),
    dict(nombre='Protocolo de evaluación de la vulnerabilidad sísmica', tipo='valida',
         act=['Índice de Benedetti–Petrini (11 parámetros) con pesos de Cervera et al. y reglas A–D según E.070 y E.030',
              'Fuente de cada parámetro: modelos, UAV, croquis o inspector',
              'Revisión del protocolo con expertos en tres etapas',
              'Experto en el bucle: confirma, corrige y completa lo que no se ve',
              'Resultado como rango: baja, media, alta o «no determinable»'],
         prod=['Protocolo de evaluación', 'Ficha por vivienda', 'Correcciones auditadas']),
    dict(nombre='Validación de la evaluación', tipo='result',
         act=['Evaluación de las viviendas con ingenieros expertos',
              'Concordancia (kappa de Cohen) por parámetro y por clase de vulnerabilidad',
              'Criterios de aceptación fijados antes del análisis'],
         prod=['Grado de acuerdo con los expertos', 'Alcances y límites del UAV en ladera']),
]
'''

src = FUENTE.read_text(encoding='utf-8')
i, j = src.index('FASES = ['), src.index('RETRO = ')
src = src[:i] + FASES_ARTICULO + src[j:]
cambios = [
    ('RETRO_DE, RETRO_A = 3, 1', 'RETRO_DE, RETRO_A = 3, 2'),
    ("ax.text(W / 2, H - 2.3, TITULO,", "0 and ax.text(W / 2, H - 2.3, TITULO,"),
    ('ARRIBA = 12.5', 'ARRIBA = 8.5'),
    ('caja(X_F, H - 8.4,', 'caja(X_F, H - 4.4,'),
    ('H - 6.6, AMBITO', 'H - 2.6, AMBITO'),
    ('H - 10.7, t,', 'H - 6.7, t,'),
    ("OUT / f'Fases_investigacion_tesis.{ext}', dpi=200", "AQUI / f'F1_fases_articulo.{ext}', dpi=300"),
    ("print('ok', OUT / 'Fases_investigacion_tesis.png'", "print('ok', AQUI / 'F1_fases_articulo.png'"),
]
for a, b in cambios:
    assert a in src, a
    src = src.replace(a, b)
exec(compile(src, str(FUENTE), 'exec'), {'__file__': str(FUENTE), 'AQUI': AQUI, '__name__': 'f1'})
