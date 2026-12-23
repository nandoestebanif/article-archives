# Evaluación de vulnerabilidad sísmica en viviendas de albañilería en laderas utilizando UAV y aprendizaje profundo

Universidad Peruana Unión — Ingeniería de Sistemas e Ingeniería Civil.

Las imágenes publicadas tienen difuminados los rostros, las personas, los vehículos y los carteles, y no llevan metadatos de ubicación.

## Qué hace
1. Segmenta en fotos de fachada muros, muros ligeros, columnas, vigas, ventanas y puertas (DINOv2).
2. Detecta grietas, humedad y acero expuesto.
3. Usa el levantamiento con UAV para la planta, la cubierta y la pendiente del terreno.
4. Calcula un índice de vulnerabilidad (Benedetti–Petrini adaptado) que el ingeniero confirma o corrige.

## Contenido
| Carpeta | Qué hay |
|---|---|
| [`datos/`](datos) | tablas, particiones y la prueba independiente; las imágenes están en *Releases* |
| [`codigo/`](codigo) | entrenamiento y evaluación de cada modelo, terreno e índice, servidor, aplicación móvil y figuras |
| [`resultados/`](resultados) | métricas por partición de cada experimento y resultados del piloto |
| [`modelos/`](modelos) | qué modelo es cada archivo de *Releases* |
| [`documentos/`](documentos) | artículo, figuras y método del índice |

## Resultados principales
| Tarea | Modelo | Resultado |
|---|---|---|
| Elementos (307 fotos, validación cruzada) | DINOv2 con bloques 9–12 ajustados, 3 semillas | mIoU 0,781 |
| Elementos (20 fotos de 12 viviendas no vistas) | el mismo | mIoU 0,796 |
| Grietas (1582 imágenes) | DeepLabV3+ | Dice 0,773 (0,768 sin fotos originales compartidas) |
| Humedad (47 fotos, validación cruzada) | DINOv2 congelado | Dice 0,525 |
| Acero expuesto (100 imágenes) | DINOv2 congelado | Dice 0,850 |

Las claves, direcciones de servidor y teléfonos del código aparecen como `[TACHADO]` o `[TEL]`.
Los conjuntos de datos públicos no se incluyen: se citan en el artículo y se descargan de sus fuentes.

## Financiamiento
Universidad Peruana Unión, Proyectos de Investigación Docente (PID) 2026, código PIA-PDT 2025-05.
