# Regla de la prueba independiente (escrita ANTES de anotar y de medir, 21-dic-2026)

1. Fotos: las 34 de `para_roboflow/`. No se agregan ni se quitan.
2. Referencia: máscaras anotadas sin ver predicciones, con las reglas de la BD-1.
3. Modelo que se informa como resultado principal: **modelo A** = DINOv2 con bloques 9–12 ajustados y pérdida ponderada,
   promedio de las probabilidades de los 15 entrenamientos (3 semillas × 5 particiones), foto + espejo.
4. Se informa además, como comparación, el **modelo del piloto** («ajuste», sin pesos, 5 particiones, foto + espejo).
5. Se mide UNA sola vez. No se cambian umbrales, pesos ni fotos después de ver el resultado.
6. Métricas: mIoU, IoU de columna y de viga o banda, con intervalo de confianza del 95 % por remuestreo de viviendas
   (las fotos de una misma vivienda van juntas). Se informa el resultado sea cual sea.
