package pe.socis.estabilizador

/**
 * Catálogo de la evaluación: TODOS los puntos de la ficha, quién los da y con qué norma.
 * Sale de Evaluacion/Evaluacion_estructural_datos_v5.xlsx (hojas Datos y Ficha_inspector), sin el índice de
 * vulnerabilidad (fuera del alcance desde el 22-oct). Los códigos de los ítems del MODELO son los mismos que
 * devuelve Para_Colab/servidor_evaluacion.py.
 *
 * Regla de diseño: al usuario solo se le pregunta lo que una persona ve y el modelo no
 * (FORMULARIO). Lo que se ve en la foto lo da el MODELO y el usuario solo lo confirma o corrige.
 * Lo que sale de una fórmula (CALCULO) no se pregunta nunca.
 */
enum class Fuente(val etiqueta: String) {
    FORMULARIO("Inspector"), MODELO("Modelo (foto)"), CALCULO("Cálculo"), SENSOR("Celular"),
}

enum class Tipo { OPCIONES, NUMERO, TEXTO, SI_NO }

/** Bloques de la ficha final, en orden. */
enum class Bloque(val titulo: String) {
    DATOS("1. Datos de la vivienda"),
    MATERIALES("2. Materiales y mano de obra"),
    ELEMENTOS("3. Elementos estructurales y confinamiento (E.070)"),
    IRREGULARIDADES("4. Irregularidades (E.030)"),
    SITIO("5. Sitio y entorno"),
    PATOLOGIAS("6. Patologías"),
    VALIDACION("7. Medidas de control con wincha (validación)"),
}

/** En qué paso de la app se pregunta (solo para FORMULARIO). */
enum class Paso { DATOS, INSPECTOR, NINGUNO }

data class Item(
    val codigo: String,
    val bloque: Bloque,
    val nombre: String,
    val fuente: Fuente,
    val norma: String = "",
    val tipo: Tipo = Tipo.TEXTO,
    val opciones: List<String> = emptyList(),
    val ayuda: String = "",
    val unidad: String = "",
    val paso: Paso = Paso.NINGUNO,
    val seccion: String = "",
    val obligatorio: Boolean = false,
    /** se muestra solo si devuelve true con las respuestas actuales */
    val visible: (Map<String, String>) -> Boolean = { true },
)

private val tarrajeada: (Map<String, String>) -> Boolean = { (it["A9"] ?: "") != "Ladrillo visto" && it["A9"] != null }

object Catalogo {
    val items: List<Item> = listOf(
        // ---------------- 1. Datos de la vivienda
        Item("A0", Bloque.DATOS, "El propietario autoriza fotografiar la vivienda", Fuente.FORMULARIO, tipo = Tipo.SI_NO, paso = Paso.DATOS,
            seccion = "Vivienda", obligatorio = true, ayuda = "Sin autorización no se toman fotos. Las caras de personas no se usan."),
        Item("A2", Bloque.DATOS, "Dirección o manzana y lote", Fuente.FORMULARIO, paso = Paso.DATOS, seccion = "Vivienda", obligatorio = true,
            ayuda = "Ej.: AA.HH. Víctor Castillo, Mz B Lt 4"),
        Item("A1", Bloque.DATOS, "Ubicación (GPS)", Fuente.SENSOR, ayuda = "Se toma del GPS del celular al crear la vivienda."),
        Item("A3", Bloque.DATOS, "Uso de la edificación", Fuente.FORMULARIO, "E.030-2026 Tabla 7 (vivienda = categoría C, U = 1,0)",
            Tipo.OPCIONES, listOf("Vivienda", "Vivienda-comercio", "Otro"), paso = Paso.DATOS, seccion = "Vivienda"),
        Item("A4", Bloque.DATOS, "Año de inicio de la construcción", Fuente.FORMULARIO, tipo = Tipo.NUMERO, paso = Paso.DATOS, seccion = "Historia",
            ayuda = "Lo que diga el propietario (aproximado)."),
        Item("A4b", Bloque.DATOS, "Número de etapas de construcción", Fuente.FORMULARIO, tipo = Tipo.NUMERO, paso = Paso.DATOS, seccion = "Historia",
            ayuda = "Cuántas veces se amplió (cada piso nuevo suele ser una etapa)."),
        Item("A5", Bloque.DATOS, "¿Quién dirigió la obra?", Fuente.FORMULARIO, "Mano de obra", Tipo.OPCIONES,
            listOf("Ingeniero", "Maestro de obra", "El propietario", "No sabe"), paso = Paso.DATOS, seccion = "Historia"),
        Item("A8", Bloque.DATOS, "Número de pisos (según el propietario)", Fuente.FORMULARIO, tipo = Tipo.NUMERO, paso = Paso.DATOS, seccion = "Vivienda",
            ayuda = "Se compara con el conteo del modelo."),
        Item("A9", Bloque.DATOS, "Acabado de la fachada", Fuente.FORMULARIO, tipo = Tipo.OPCIONES,
            opciones = listOf("Ladrillo visto", "Tarrajeada", "Parcialmente tarrajeada"), paso = Paso.DATOS, seccion = "Vivienda", obligatorio = true,
            ayuda = "Si está tarrajeada, el modelo no ve las columnas: se harán 2 preguntas más."),
        Item("A7", Bloque.DATOS, "Área en planta (m²)", Fuente.FORMULARIO, "E.070 Art. 25.b (densidad), 37", Tipo.NUMERO, unidad = "m²",
            paso = Paso.INSPECTOR, seccion = "Planta (opcional)", ayuda = "De la ortofoto del dron, del plano o de COFOPRI. Si no la tienes, déjalo vacío."),
        Item("A6", Bloque.DATOS, "Número de pisos (modelo)", Fuente.MODELO, "E.070 Art. 22.f", ayuda = "Conteo por vigas y filas de ventanas."),

        // ---------------- 2. Materiales y mano de obra
        Item("B1", Bloque.MATERIALES, "Tipo de ladrillo", Fuente.FORMULARIO, "E.070 Art. 5.3, Tabla 2", Tipo.OPCIONES,
            listOf("King Kong 18 huecos industrial", "King Kong sólido o 30 %", "King Kong artesanal", "Pandereta", "Bloque de concreto", "Otro"),
            paso = Paso.INSPECTOR, seccion = "Ladrillo", obligatorio = true, ayuda = "Mira un canto roto, un vano o un muro sin terminar."),
        Item("B2", Bloque.MATERIALES, "Marca o sello del ladrillo", Fuente.FORMULARIO, tipo = Tipo.OPCIONES,
            opciones = listOf("Lark", "Pirámide", "Otra marca", "Sin marca (artesanal)", "No se ve"), paso = Paso.INSPECTOR, seccion = "Ladrillo"),
        Item("B4", Bloque.MATERIALES, "¿Hay pandereta en muros portantes?", Fuente.FORMULARIO, "E.070 Art. 3.26 y Tabla 2", Tipo.OPCIONES,
            listOf("Sí", "No", "No se puede ver"), paso = Paso.INSPECTOR, seccion = "Ladrillo",
            ayuda = "Pandereta = huecos horizontales. No se permite en muros portantes en zona 4."),
        Item("B6h", Bloque.MATERIALES, "Alto de un ladrillo (promedio de 3)", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Medidas con wincha", ayuda = "Mide 3 ladrillos y anota el promedio (King Kong ≈ 9 cm)."),
        Item("B7", Bloque.MATERIALES, "Alto de 5 hiladas seguidas", Fuente.FORMULARIO, "E.070 Art. 10.7", Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Medidas con wincha", ayuda = "De la base de una junta a la base de la junta 5 hiladas arriba."),
        Item("B8", Bloque.MATERIALES, "Largo de 3 ladrillos seguidos con sus juntas", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Medidas con wincha",
            ayuda = "De borde de junta a borde de junta. Calibra la escala de la foto: mídelo ANTES de analizar."),
        Item("B5", Bloque.MATERIALES, "Espesor del muro portante", Fuente.FORMULARIO, "E.070 Art. 19", Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Medidas con wincha", ayuda = "En un vano o borde sin tarrajeo. Soga ≈ 13 cm, cabeza ≈ 23 cm."),
        Item("B9", Bloque.MATERIALES, "Dosificación del mortero y del concreto", Fuente.FORMULARIO, tipo = Tipo.OPCIONES,
            opciones = listOf("Conocida", "Estimada", "No sabe"), paso = Paso.INSPECTOR, seccion = "Calidad"),
        Item("B10", Bloque.MATERIALES, "Calidad del concreto visible", Fuente.FORMULARIO, "E.060 / ficha de problemas", Tipo.OPCIONES,
            listOf("Buena", "Con acero expuesto"), paso = Paso.INSPECTOR, seccion = "Calidad",
            ayuda = "Acero expuesto = varilla visible."),
        Item("B11", Bloque.MATERIALES, "Espesor de la junta horizontal", Fuente.CALCULO, "E.070-2006 4.1.2: 10 a 15 mm",
            ayuda = "(alto de 5 hiladas − 5 × alto del ladrillo) ÷ 5"),
        Item("B12", Bloque.MATERIALES, "Unidad permitida en muro portante", Fuente.CALCULO, "E.070 Art. 3.24, 3.26 y Tabla 2 (zona 4)"),

        // ---------------- 3. Elementos y confinamiento
        Item("S1", Bloque.ELEMENTOS, "Escala de la foto", Fuente.MODELO, ayuda = "Del tamaño del ladrillo (ladrillo + junta)."),
        Item("C1", Bloque.ELEMENTOS, "Columnas en la fachada", Fuente.MODELO),
        Item("C2", Bloque.ELEMENTOS, "Ancho de columnas", Fuente.MODELO, "E.070-2006 7.2.5 (peralte ≥ 15 cm)"),
        Item("C3", Bloque.ELEMENTOS, "Separación entre columnas (paño de muro)", Fuente.MODELO, "E.070-2006 7.2.1 b) (≤ 5 m y ≤ 2 veces la distancia entre vigas)"),
        Item("C4", Bloque.ELEMENTOS, "Muro confinado (columnas a los lados y viga arriba)", Fuente.MODELO, "E.070-2006 7.2.1 a)"),
        Item("C5", Bloque.ELEMENTOS, "Columnas que llegan a la viga", Fuente.MODELO, "E.070 Art. 11.2 y 22"),
        Item("C6", Bloque.ELEMENTOS, "Peralte de viga (indicativo)", Fuente.MODELO, "E.070 Art. 11.5"),
        Item("C7", Bloque.ELEMENTOS, "Altura libre de piso", Fuente.MODELO),
        Item("C8", Bloque.ELEMENTOS, "Espesor mínimo del muro (t ≥ h/20)", Fuente.CALCULO, "E.070 Art. 19"),
        Item("C9", Bloque.ELEMENTOS, "Número de pisos permitido", Fuente.CALCULO, "E.070 Art. 16 y 22.f (≤ 5 pisos; techo liviano ≤ 3)"),
        Item("C10", Bloque.ELEMENTOS, "Tipo de techo", Fuente.FORMULARIO, "E.070 Art. 16 y 37.e", Tipo.OPCIONES,
            listOf("Losa aligerada", "Losa maciza", "Calamina o eternit", "Otro"), paso = Paso.INSPECTOR, seccion = "Techo y entorno"),
        Item("C12", Bloque.ELEMENTOS, "Densidad de muros", Fuente.CALCULO, "E.070 Art. 25.b: Σ L·t / Ap ≥ Z·U·S·N / k",
            ayuda = "Solo si hay área en planta y largo de muros."),
        Item("G1", Bloque.ELEMENTOS, "Largo total de muros portantes en la dirección de la fachada", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "m",
            paso = Paso.INSPECTOR, seccion = "Planta (opcional)", ayuda = "Incluye la fachada y los muros interiores paralelos (croquis rápido)."),
        Item("G2", Bloque.ELEMENTOS, "Largo total de muros portantes en la dirección perpendicular", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "m",
            paso = Paso.INSPECTOR, seccion = "Planta (opcional)"),
        Item("T1", Bloque.ELEMENTOS, "Fachada tarrajeada: ¿cómo se verificó el confinamiento?", Fuente.FORMULARIO, tipo = Tipo.OPCIONES,
            opciones = listOf("Visto en bordes o vanos", "Esperas de acero en el techo", "Martillo de goma", "Detector de metales", "No verificado"),
            paso = Paso.INSPECTOR, seccion = "Fachada tarrajeada", visible = tarrajeada),
        Item("T2", Bloque.ELEMENTOS, "Fachada tarrajeada: número de columnas", Fuente.FORMULARIO, tipo = Tipo.NUMERO,
            paso = Paso.INSPECTOR, seccion = "Fachada tarrajeada", visible = tarrajeada),

        // ---------------- 4. Irregularidades
        Item("D1", Bloque.IRREGULARIDADES, "Piso blando (irregularidad de rigidez)", Fuente.MODELO, "E.030-2026 Tabla 11; E.070 Art. 33"),
        Item("D2", Bloque.IRREGULARIDADES, "Irregularidad geométrica vertical (volado)", Fuente.MODELO, "E.030-2026 Tabla 11"),
        Item("D3", Bloque.IRREGULARIDADES, "Discontinuidad en los sistemas resistentes", Fuente.MODELO, "E.030-2026 Tabla 11"),
        Item("D4", Bloque.IRREGULARIDADES, "Columna corta", Fuente.MODELO, "E.070 Art. 33"),
        Item("D5", Bloque.IRREGULARIDADES, "Parapeto en azotea", Fuente.MODELO, "E.070 Art. 81"),
        Item("D6", Bloque.IRREGULARIDADES, "Junta sísmica con las casas vecinas", Fuente.FORMULARIO, "E.030 (separación entre edificios)", Tipo.OPCIONES,
            listOf("Sí", "No", "Casa aislada"), paso = Paso.INSPECTOR, seccion = "Techo y entorno"),
        Item("D7", Bloque.IRREGULARIDADES, "Tabiques interiores arriostrados", Fuente.FORMULARIO, "E.070 Art. 18", Tipo.OPCIONES,
            listOf("Todos", "Algunos", "Ninguno", "No se pudo ver"), paso = Paso.INSPECTOR, seccion = "Techo y entorno"),
        Item("D8", Bloque.IRREGULARIDADES, "Parapetos con columnetas y viga solera", Fuente.FORMULARIO, "E.070 Art. 81", Tipo.OPCIONES,
            listOf("Sí", "No", "No hay parapeto"), paso = Paso.INSPECTOR, seccion = "Techo y entorno"),

        // ---------------- 5. Sitio
        Item("E1", Bloque.SITIO, "Tipo de suelo observado", Fuente.FORMULARIO, "E.030-2026 Tablas 3 y 4 (factor S)", Tipo.OPCIONES,
            listOf("Roca", "Grava", "Arena", "Relleno", "No se ve"), paso = Paso.INSPECTOR, seccion = "Sitio"),
        Item("E2", Bloque.SITIO, "¿Sobre relleno, pirca o al borde de un talud?", Fuente.FORMULARIO, tipo = Tipo.OPCIONES,
            opciones = listOf("No", "Relleno", "Pirca", "Borde de talud"), paso = Paso.INSPECTOR, seccion = "Sitio"),
        Item("E3", Bloque.SITIO, "¿Daños por sismos anteriores?", Fuente.FORMULARIO, tipo = Tipo.TEXTO, paso = Paso.INSPECTOR, seccion = "Sitio",
            ayuda = "Vacío si no hubo. Si hubo, cuáles."),

        // ---------------- 6. Patologías
        Item("F1", Bloque.PATOLOGIAS, "Grietas", Fuente.MODELO, "Ficha de problemas / criterio del ingeniero"),
        Item("F2", Bloque.PATOLOGIAS, "Humedad, salitre o eflorescencia", Fuente.MODELO),
        Item("F3", Bloque.PATOLOGIAS, "Acero expuesto", Fuente.CALCULO),
        Item("O1", Bloque.PATOLOGIAS, "Observaciones del inspector", Fuente.FORMULARIO, paso = Paso.INSPECTOR, seccion = "Observaciones"),

        // ---------------- 7. Validación con wincha (opcional)
        Item("W1", Bloque.VALIDACION, "Wincha: ancho de la columna izquierda", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Control con wincha (opcional)", ayuda = "A 1,30 m del piso, de ladrillo a ladrillo."),
        Item("W2", Bloque.VALIDACION, "Wincha: ancho de la columna derecha", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Control con wincha (opcional)"),
        Item("W3", Bloque.VALIDACION, "Wincha: largo del paño de muro", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Control con wincha (opcional)"),
        Item("W4", Bloque.VALIDACION, "Wincha: altura libre del 1er piso", Fuente.FORMULARIO, tipo = Tipo.NUMERO, unidad = "cm",
            paso = Paso.INSPECTOR, seccion = "Control con wincha (opcional)"),
    )

    val porCodigo = items.associateBy { it.codigo }
    fun delPaso(p: Paso) = items.filter { it.paso == p && it.fuente == Fuente.FORMULARIO }
    val delModelo = items.filter { it.fuente == Fuente.MODELO }
}

/** Fotos que pide la app, en orden. */
enum class Toma(val nombre: String, val instruccion: String, val obligatoria: Boolean, val analisis: String?) {
    FRENTE("Fachada de frente con la marca", "Pegue 2 marcas (cuadro negro de 20 cm) planas en el muro, una en cada extremo: con ellas se mide la escala aunque la foto salga un poco de costado. Aléjese hasta que entre TODA la fachada, techo y base, y tome la foto lo más de frente posible. Si no entra, use el zoom hacia afuera (0,5×) si su celular lo tiene.", true, "fachada"),
    REFERENCIA("Fachada con referencia", "Pegue una regla de 1 m o una hoja A4 en el muro, a la altura del pecho, y tome la foto de frente.", false, null),
    ESQUINA("Esquina o lateral", "Si se ve un costado de la casa, tómelo desde la esquina.", false, "acercamiento"),
    DANO("Acercamiento de daño (solo si hay)", "Si ve una grieta, mancha o acero expuesto, acérquese a 1–2 m. En grietas, ponga una regla o tarjeta de grietas al lado.", false, "acercamiento"),
    LADRILLO("Ladrillo (solo si la fachada está tarrajeada)", "Un canto, vano o muro sin terminar donde se vea qué ladrillo es y sus juntas.", false, null),
}
