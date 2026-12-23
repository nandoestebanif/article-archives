# Prueba independiente: fotos del piloto del 17-dic para anotar (22-dic-2026)

**34 fotos** en `para_roboflow/` (P01 a P34). Son las fotos de fachada que llegaron al servidor el 17 y el 18 de diciembre, sin las 6 de prueba enviadas antes de la jornada y sin 2 que llegaron repetidas (el mismo archivo dos veces). La relación con el nombre original y la huella de cada archivo están en `lista_fotos.csv`.

**Este conjunto ya no se cambia.** No se agregan ni se quitan fotos y no se usa para entrenar ni para elegir umbrales. Se mide **una sola vez** cuando estén las máscaras.

## Cómo anotar

1. **Proyecto nuevo en Roboflow**, aparte del de entrenamiento: por ejemplo `prueba_independiente_17dic`. Todo va a *Train*, sin aumentos ni cambio de tamaño.
2. **No mires lo que predijo el modelo ni la app.** Anota desde la foto sola; por eso aquí no hay máscaras ni JSON del servidor.
3. **Usa las mismas reglas de la BD-1:**
   - **Clases:** muro, muro_ligero, columna, banda_concreto (viga, losa, sobrecimiento), ventana, puerta.
   - **Columnas:** todo concreto vertical con forma de columna, de unos 15 a 35 cm y recto, se marca columna aunque no confine.
   - **Puertas:** solo la hoja. Un portón que se distingue (marco, junta de hojas u otro material) es puerta.
   - **Fondo:** casas del fondo y de otros planos, pircas, muros de contención, techos, cercos, terreno y cables.
   - **ignorar / oclusión:** árboles, vehículos o personas que tapan la fachada, y zonas dudosas.
   - **Fachadas tarrajeadas o pintadas:** si la columna no se distingue del muro, va como **muro**. No inventes columnas bajo el acabado.
4. **Exporta en COCO** y pásame el zip. Yo lo convierto a máscaras igual que la BD-1, corro el modelo A una sola vez y lleno la Tabla 9.

Las fotos de casas no se suben a ningún otro servicio fuera de Roboflow.
