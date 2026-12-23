"""Figura 1 como cuadro Fase / Actividades / Productos (el de las primeras versiones), con el texto puesto al día. → ../finales_hd/"""
import sys
from pathlib import Path
A = Path(__file__).parent
sys.path.insert(0, str(A.parent / 'metodos_CEJ'))
import generar_figuras_bn_v4 as G

G.OUT = A.parent / 'finales_hd'
G.RETRO = 'correcciones y reentrenamiento (trabajo futuro)'
G.FASES = [
    dict(nombre='Planificación y contextualización del estudio',
         act=['Contexto: vivienda autoconstruida de albañilería confinada en laderas',
              'Área de estudio: asentamiento de ladera en Lurigancho-Chosica (zona sísmica 4)',
              'Datos necesarios, fuentes y equipos (UAV, cámaras y estación de cómputo)',
              'Consentimiento del presidente de la asociación de vivienda',
              'Plan de vuelo del piloto del UAV (vuelo fotogramétrico y fachadas)'],
         prod=['Área y alcance del estudio', 'Plan de vuelo y de captura']),
    dict(nombre='Obtención de los datos',
         act=['BD-1 (estructura): fotos de fachada con UAV DJI Matrice 4E, cámara Sony α7 IV, celular y tableta',
              'BD-2 (patologías): conjuntos públicos de grietas, humedad y acero expuesto, y fotos propias de cerca',
              'BD-3 (evaluación): vuelo fotogramétrico (ortofoto, MDS y MDT), distancia láser, croquis tipo y ficha del inspector',
              'Estudio de suelo: refracción sísmica, MASW, MAM y microtremor'],
         prod=['Tres bases de datos según su uso', 'Ortofoto y modelos de elevación', 'Perfil de suelo']),
    dict(nombre='Desarrollo de los modelos inteligentes',
         act=['Preparación: anotación por píxel de 6 clases y particiones por grupos de fotos de cada vivienda',
              'Elementos: DeepLabV3+, U-Net, FPN y DINOv2',
              'Patologías: DeepLabV3+ para grietas, DINOv2 para humedad y U-Net para acero expuesto',
              'Evaluación con validación cruzada o prueba fija (IoU, mIoU y Dice)',
              'Despliegue: prototipo (aplicación y servidor) con indicadores por vivienda'],
         prod=['Modelos seleccionados', 'Indicadores por vivienda', 'Prototipo desplegado']),
    dict(nombre='Protocolo de evaluación de la vulnerabilidad sísmica',
         act=['Adaptación del índice de Benedetti–Petrini (manual GNDT): 11 parámetros, pesos de Cervera et al. y reglas A–D con la E.070 y la E.030',
              "Resistencia convencional (P3) con croquis tipo y v'm de la E.070",
              'Fuente de cada parámetro: modelos, UAV, croquis o inspector',
              'Revisión del protocolo con expertos en cuatro etapas',
              'Experto en el bucle: confirma, corrige y completa lo que no se ve',
              'Resultado: baja, media o alta (cortes 15/35), parcial o «no determinable»; alertas aparte del índice'],
         prod=['Protocolo de evaluación', 'Ficha por vivienda', 'Correcciones registradas']),
    dict(nombre='Validación',
         act=['Modelos: validación cruzada por grupos de fotos y prueba de transferencia de grietas',
              'Medidas sobre la foto frente a la wincha',
              'Despliegue piloto con cinco ingenieros inspectores'],
         prod=['Desempeño de los modelos', 'Error de las medidas', 'Correcciones y fallos en campo']),
]
G.figura_f1()
