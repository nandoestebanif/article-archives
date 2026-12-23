package pe.socis.estabilizador

import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * Índice de vulnerabilidad SOCIS-IVA v4 (adaptación GNDT, 14-dic-2026).
 * Fuente: Propuesta_norma_metodo_1dic/v4_14dic/armar_metodo_v4.py. Lógica pura: sin Android.
 * Las respuestas van en el mismo mapa de la vivienda, con claves "IV_…".
 */
object Indice {
    const val LETRAS = "ABCD"
    const val CORTE_MEDIA = 15.0
    const val CORTE_ALTA = 35.0

    class Parametro(val n: Int, val nombre: String, val peso: Double, val k: IntArray, val ayuda: String, val criterios: List<String>) {
        val clave get() = "IV_P$n"
    }

    val PARAMETROS = listOf(
        Parametro(1, "Tipo y organización del sistema resistente", 1.00, intArrayOf(0, 5, 20, 45),
            "f = muro confinado en 4 bordes ÷ muro portante total del 1.er piso.",
            listOf("f ≥ 0,90, solera continua y columnas en todos los encuentros", "0,70 ≤ f < 0,90, con solera en todos los niveles",
                "0,40 ≤ f < 0,70, o falta solera en algún nivel; muros endentados", "f < 0,40, sin columnas, o muros sin amarre")),
        Parametro(2, "Calidad del sistema resistente", 0.25, intArrayOf(0, 5, 25, 45), "Unidad y juntas del muro. Tarrajeado por ambas caras: no marcar nada.",
            listOf("Ladrillo sólido industrial homogéneo, juntas 10–15 mm llenas", "Sólido artesanal homogéneo con juntas llenas; o industrial con menos del 25 % fuera de rango",
                "Unidades mezcladas, juntas > 15 mm o vacías en 25 % o más, o mortero que se desmorona", "Pandereta o hueco en muro portante, cascote o piedra suelta")),
        Parametro(3, "Resistencia convencional", 1.50, intArrayOf(0, 5, 25, 45), "Se calcula con el croquis del 1.er piso (abajo).",
            listOf("α ≥ 1", "0,6 ≤ α < 1", "0,4 ≤ α < 0,6", "α < 0,4")),
        Parametro(4, "Posición del edificio y cimentación", 0.75, intArrayOf(0, 5, 25, 45), "p = pendiente (%), Δh = diferencia de cotas de cimentación.",
            listOf("Roca con p ≤ 10; o suelo sin empuje, p ≤ 10 y Δh = 0",
                "Roca 10 < p ≤ 30; o suelo sin empuje, Δh ≤ 1 m (con cimiento p ≤ 30; sin cimiento p ≤ 20)",
                "Roca 30 < p ≤ 50; o suelo con Δh ≤ 1 m: sin empuje, con cimiento 30–50 % o sin cimiento 20–30 %; o con pirca, contención o corte, p ≤ 50 con cimiento o ≤ 30 sin",
                "p > 50; o Δh > 1 m; o sin cimiento sobre suelo con p > 30")),
        Parametro(5, "Diafragmas horizontales", 1.00, intArrayOf(0, 5, 15, 45), "Se ve la losa pero no la conexión: marcar A, B y D.",
            listOf("Losa rígida vaciada con la solera, sin desniveles", "Como A, pero con pisos a desnivel",
                "Entrepiso flexible (madera, calamina) bien conectado", "Entrepiso mal conectado: sin solera, juntas abiertas, viguetas sueltas")),
        Parametro(6, "Configuración en planta", 0.50, intArrayOf(0, 5, 25, 45), "β1 = lado menor ÷ lado mayor; β2 = entrante o saliente ÷ lado mayor (%).",
            listOf("β1 ≥ 80 y β2 ≤ 10", "60 ≤ β1 < 80 o 10 < β2 ≤ 20", "40 ≤ β1 < 60 o 20 < β2 ≤ 30", "β1 < 40 o β2 > 30")),
        Parametro(7, "Configuración en elevación", 1.00, intArrayOf(0, 5, 25, 45), "Manda el peor; variaciones menores al 10 % son nulas. Si los pisos son de materiales distintos, A o B pasan a C, y C pasa a D.",
            listOf("Sin piso abierto; masa y muros uniformes o decrecientes", "Piso abierto ≤ 10 %, o retiro/volado 10–20 %, o cuerpo alto < 10 %",
                "Piso abierto 10–20 %, o retiro/volado > 20 %, o cuerpo alto 10–40 %", "Piso abierto > 20 %, o cuerpo alto > 40 %")),
        Parametro(8, "Distancia máxima entre muros", 0.25, intArrayOf(0, 5, 25, 45), "l/s = separación entre muros transversales ÷ espesor (no entre columnas).",
            listOf("l/s ≤ 15", "15 < l/s ≤ 18", "18 < l/s ≤ 25", "l/s > 25")),
        Parametro(9, "Tipo de cubierta", 1.00, intArrayOf(0, 15, 25, 45), "Si empuja a los muros y si tiene viga solera o tirantes.",
            listOf("No empuja (losa o liviana plana), con solera o amarre", "No empuja sin amarre; o poco empujante con solera",
                "Poco empujante sin solera; o empujante con solera", "Empujante sin solera ni tirantes")),
        Parametro(10, "Elementos no estructurales", 0.25, intArrayOf(0, 0, 25, 45), "Parapetos, tanques, carteles, volados añadidos.",
            listOf("Sin parapetos, tanques ni volados añadidos", "Bien fijados; parapeto < 1 m retirado del borde 1,5 veces su altura, o arriostrado; balcones que son parte de la losa",
                "Parapetos o carteles mal fijados; parapeto sin arriostre ≤ 1 m", "Parapeto > 1 m sin arriostre, tanque sin anclaje, materiales sueltos o volados añadidos mal conectados")),
        Parametro(11, "Estado de conservación", 1.00, intArrayOf(0, 5, 25, 45), "El ancho de grieta se MIDE. Entre 1 y 2 mm: B si son locales, C si están en todo el piso.",
            listOf("Muros en buen estado, sin lesiones visibles", "Fisuras < 1 mm locales no sísmicas; humedad superficial",
                "Lesiones 2–3 mm o diagonales; humedad con pérdida de material; acero con óxido superficial",
                "Muros fuera de plomo, lesiones > 3 mm, deterioro grave o acero con pérdida de sección")),
    )

    val ADMISION = listOf(
        "IV_ADM1" to "¿La casa se usa principalmente como vivienda?",
        "IV_ADM2" to "¿Es de ladrillo con columnas y vigas (albañilería confinada)? Responda No si es adobe, madera, solo pórticos o ningún muro tiene columnas.",
        "IV_ADM3" to "¿Tiene de 1 a 3 pisos, contando desde la vereda?",
    )

    val ALERTAS = listOf(
        "IV_AL1" to "Contención, pirca o talud con desplome, grietas, abombamiento o derrumbe; o relleno sin contención",
        "IV_AL2" to "Grietas de 3 mm o más en muro portante o columna, o grietas en X en el 1.er piso",
        "IV_AL3" to "Muro o columna fuera de plomo, o asentamiento visible",
        "IV_AL4" to "Acero expuesto con pérdida de sección, o concreto desprendido en el nudo",
        "IV_AL5" to "Pandereta en muro portante del 1.er piso (vivienda de 2 o 3 pisos)",
        "IV_AL6" to "Tanque o parapeto alto sin arriostre sobre vía pública o escalera",
        "IV_AL7" to "Muro alto o largo sin arriostre, tímpano o cerco que puede volcar",
        "IV_AL8" to "Golpeteo: losas vecinas a distinto nivel sin separación suficiente",
        "IV_AL9" to "Columna corta: altura libre reducida por el desnivel del terreno o por un muro parcial",
        "IV_AL10" to "Condición crítica: P1 (sistema resistente) o P3 (resistencia) en clase D",
        "IV_AL11" to "Ladrillo artesanal en 3 pisos (la E.070 lo permite hasta 2, salvo memoria de cálculo)",
    )

    /** El inspector cambió la clase a mano (manda sobre el cálculo). */
    fun aMano(r: Map<String, String>, p: Parametro) = r[p.clave + "_M"] == "1"

    fun clases(r: Map<String, String>, p: Parametro): String {
        val s = if (aMano(r, p)) (r[p.clave] ?: "") else (Reglas.automatica(r, p.n) ?: r[p.clave] ?: "")
        return LETRAS.filter { it in s }.ifEmpty { LETRAS }       // sin dato = NV: cualquiera de las cuatro
    }

    fun categoria(ivn: Double, media: Double = CORTE_MEDIA, alta: Double = CORTE_ALTA) =
        if (ivn < media) "BAJA" else if (ivn < alta) "MEDIA" else "ALTA"

    class Resultado(
        val ivnMin: Double, val ivnMax: Double, val categoria: String?,      // null = indeterminada o fuera de alcance
        val salida: String, val pendientes: List<Parametro>, val alertas: List<String>, val alterna2040: String?,
    )

    fun calcular(r: Map<String, String>): Resultado {
        val auto = Reglas.alertasAuto(r) +
            (if (listOf(PARAMETROS[0], PARAMETROS[2]).any { clases(r, it) == "D" }) setOf("IV_AL10") else emptySet())
        val alertas = ALERTAS.filter { r[it.first] == "1" || it.first in auto }.map { it.second }
        if (ADMISION.any { r[it.first] == "No" } || Reglas.sinConfinamiento(r))
            return Resultado(0.0, 0.0, null, "Fuera de alcance", emptyList(), alertas, null)
        var lo = 0.0; var hi = 0.0
        val pend = mutableListOf<Parametro>()
        for (p in PARAMETROS) {
            val c = clases(r, p)
            val puntos = c.map { p.k[LETRAS.indexOf(it)] * p.peso }
            lo += puntos.min(); hi += puntos.max()
            if (c.length > 1) pend += p
        }
        val a = lo / 3.825; val b = hi / 3.825
        val admitida = ADMISION.all { r[it.first] == "Sí" }
        val cat = categoria(a).takeIf { admitida && it == categoria(b) }
        val salida = when {
            !admitida -> "Falta confirmar que la casa es de albañilería confinada"
            pend.isEmpty() -> "Índice completo"
            cat != null -> "Categoría robusta parcial"
            else -> "Indeterminada"
        }
        val alt = categoria(a, 20.0, 40.0).takeIf { admitida && it == categoria(b, 20.0, 40.0) }
        return Resultado(a, b, cat, salida, pend, alertas, alt)
    }

    // ---------- ayudas de cálculo (devuelven las clases admisibles, o null si faltan datos) ----------
    fun num(r: Map<String, String>, k: String) = r[k]?.trim()?.replace(',', '.')?.toDoubleOrNull()?.takeIf { it >= 0 }

    private fun claseAlfa(a: Double) = if (a >= 1) 'A' else if (a >= 0.6) 'B' else if (a >= 0.4) 'C' else 'D'

    /** τk (t/m²): de 0,35·v'm a 0,5·v'm según la unidad (E.070, Tabla 9). "Pandereta" no aporta muro resistente. */
    val UNIDADES = listOf("King Kong artesanal" to 51.0, "King Kong industrial" to 82.0, "Rejilla industrial" to 92.0, "Pandereta" to 0.0)

    /** C̄ único de referencia (v4): el del GNDT. El suelo NO entra en el índice; se informa aparte. */
    const val C_REF = 0.40

    /** α mínimo y máximo. x, y: α en cada dirección; gobierna la menor. piso: piso que manda. */
    class P3(val alfaMin: Double, val alfaMax: Double, val clases: String,
             val x: Pair<Double, Double>? = null, val y: Pair<Double, Double>? = null, val piso: Int = 1) {
        val gobierna get() = if (x == null || y == null) null else if (x.first + x.second <= y.first + y.second) "X" else "Y"
        fun detalle() = if (x == null || y == null) "" else
            "X: α %.2f a %.2f · Y: α %.2f a %.2f · gobierna %s".format(x.first, x.second, y.first, y.second, gobierna) + if (piso > 1) " · piso $piso" else ""
    }

    private fun unidadDe(u: String?) = when (Reglas.RENOMBRES[u] ?: u) {
        Reglas.U_IND -> "King Kong industrial"; Reglas.U_ART -> "King Kong artesanal"; Reglas.U_HUE -> "Pandereta"; else -> null }

    /**
     * Un piso: candidatos = (Ax, Ay) posibles; n = pisos sobre el de verificación, incluido.
     * unidad null = no identificada (NV): τk queda como intervalo entre las unidades sólidas.
     */
    private fun piso(candidatos: List<Pair<Double, Double>>, at: Double, n: Double, h: Double, unidad: String?, numero: Int, muros: Double = 0.0): P3? {
        if (unidad == "Pandereta" || candidatos.all { min(it.first, it.second) == 0.0 }) return P3(0.0, 0.0, "D", piso = numero)
        val vm = UNIDADES.filter { it.second > 0 && (unidad.isNullOrEmpty() || it.first == unidad) }.map { it.second }
        if (vm.isEmpty()) return null
        /** C en la dirección que tiene `propia` m² de muro (la otra tiene `otra`). Para la débil es la fórmula GNDT original. */
        fun c(propia: Double, otra: Double, tk: Double): Double {
            if (propia <= 0) return 0.0
            val a0 = propia / at; val g = otra / propia
            // pesan TODOS los muros del piso, también los que no resisten (decisión de Civil, 14-dic); pm = 1,8 t/m³; ps = 0,45 t/m²
            val q = max(muros, propia + otra) * h * 1.8 / at + 0.45
            return a0 * tk / (q * n) * sqrt(1 + q * n / (1.5 * a0 * tk * (1 + g)))
        }
        fun rango(dir: (Pair<Double, Double>) -> Pair<Double, Double>) = Pair(
            candidatos.minOf { dir(it).let { d -> c(d.first, d.second, 0.35 * vm.min()) } } / C_REF,
            candidatos.maxOf { dir(it).let { d -> c(d.first, d.second, 0.5 * vm.max()) } } / C_REF)
        val x = rango { it.first to it.second }
        val y = rango { it.second to it.first }
        val debil = rango { min(it.first, it.second) to max(it.first, it.second) }
        val letras = LETRAS.filter { it >= claseAlfa(debil.second) && it <= claseAlfa(debil.first) }
        return P3(debil.first, debil.second, letras, x, y, numero)
    }

    fun p3(r: Map<String, String>): P3? {
        val candidatos = Reglas.areas(r) ?: listOf((num(r, "IV_P3_AX") ?: return null) to (num(r, "IV_P3_AY") ?: return null))
        val at = num(r, "IV_P3_AT") ?: return null
        val n = num(r, "IV_P3_N") ?: return null
        val h = num(r, "IV_P3_H") ?: return null
        if (at <= 0 || n <= 0 || h <= 0) return null
        val base = piso(candidatos, at, n, h, r["IV_P3_U"]?.takeIf { it.isNotEmpty() } ?: unidadDe(r["IV_P2_U"]), 1,
            max(Reglas.areaTodos(r), num(r, "IV_P3_MT") ?: 0.0))
        // pisos superiores (típico: IV_PC_*, último: IV_PU_*) con pandereta, menos muros o sin confinar: manda el α más bajo
        var res = base ?: return null
        val extras = listOf(("IV_PC_" to (num(r, "IV_PC_PISO")?.toInt() ?: 2)), ("IV_PU_" to n.toInt()))
        for ((pref, k) in extras) {
            val declarado = listOf("AX", "AY", "MT", "U").any { !r[pref + it].isNullOrBlank() } || (pref == "IV_PC_" && !r["IV_PC_PISO"].isNullOrBlank())
            if (!declarado || k < 2 || k > n) continue
            val ax = num(r, pref + "AX"); val ay = num(r, pref + "AY")
            val alto = if (ax == null || ay == null) null else piso(listOf(ax to ay), at, n - k + 1, h, unidadDe(r[pref + "U"]), k, num(r, pref + "MT") ?: 0.0)
            if (alto == null) {          // piso declarado pero sin medir: puede ser peor que el 1.º -> no se cierra
                res = P3(0.0, res.alfaMax, LETRAS.filter { it >= claseAlfa(res.alfaMax) }, res.x, res.y, 1); continue
            }
            val lo = min(res.alfaMin, alto.alfaMin); val hi = min(res.alfaMax, alto.alfaMax)      // manda el piso más débil
            val quien = if (alto.alfaMax < res.alfaMax) alto else res
            res = P3(lo, hi, LETRAS.filter { it >= claseAlfa(hi) && it <= claseAlfa(lo) }, quien.x, quien.y, quien.piso)
        }
        return res
    }

    fun p6(r: Map<String, String>): String? {
        val menor = num(r, "IV_P6_MENOR") ?: return null
        val mayor = num(r, "IV_P6_MAYOR") ?: return null
        if (mayor <= 0 || menor <= 0) return null
        val b1 = 100 * min(menor, mayor) / max(menor, mayor)
        val c1 = if (b1 >= 80) 0 else if (b1 >= 60) 1 else if (b1 >= 40) 2 else 3
        val sal = num(r, "IV_P6_SAL") ?: return LETRAS.substring(c1)      // sin entrante medido no se supone 0
        val b2 = 100 * sal / max(menor, mayor)
        val c2 = if (b2 <= 10) 0 else if (b2 <= 20) 1 else if (b2 <= 30) 2 else 3
        return LETRAS[max(c1, c2)].toString()
    }

    fun p8(r: Map<String, String>): String? {
        val l = num(r, "IV_P8_L") ?: return null
        if (l <= 0) return null
        // espesor del muro arriostrado; si no se dio, todos los espesores del croquis son posibles
        val espesores = num(r, "IV_P8_S")?.let { listOf(it) } ?: Reglas.muros(r).map { it.espesorCm }
        val clases = espesores.filter { it > 0 }.map { s -> val x = l * 100 / s; if (x <= 15) 'A' else if (x <= 18) 'B' else if (x <= 25) 'C' else 'D' }
        return if (clases.isEmpty()) null else LETRAS.filter { it in clases }
    }
}
