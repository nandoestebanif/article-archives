package pe.socis.estabilizador

import kotlin.math.max

/**
 * Datos que pide el método SOCIS-IVA v4 y las reglas que convierten esos datos en la clase de cada parámetro.
 * Lógica pura (sin Android). Si un dato falta, la regla devuelve todas las clases posibles (NV) o null si no hay ningún dato.
 */
object Reglas {
    enum class Tipo { NUMERO, OPCIONES, MUROS, VARIAS }   // VARIAS = se marcan todas las que apliquen (lista separada por comas)

    class Dato(val clave: String, val etiqueta: String, val tipo: Tipo, val opciones: List<String> = emptyList(),
               val unidad: String = "", val ayuda: String = "")

    class Seccion(val titulo: String, val parametros: List<Int>, val datos: List<Dato>, val nota: String = "")

    private val SN = listOf("Sí", "No")
    /** Texto de «no se puede saber» (antes «No se ve»; se cambió el 16-dic por uno más preciso). */
    const val NO_OBS = "No se puede observar desde afuera"
    // 17-dic (observación de un ingeniero): un muro puede estar confinado en sus 4 lados o solo en 2 o 3
    const val ENC_TODOS = "Sí, en todos"
    const val ENC_ALGUNOS = "En algunos (muros confinados solo por 2 o 3 lados)"
    const val ENC_NINGUNO = "En ninguno"
    private val SNV = listOf("Sí", "No", NO_OBS)

    // Nombres de la unidad según E.070 Tabla 2 (antes: Industrial sólido / Artesanal sólido / Pandereta o hueco)
    const val U_IND = "Sólido industrial"
    const val U_ART = "Sólido artesanal"
    const val U_HUE = "Hueca o tubular (pandereta)"
    private val UNIDADES = listOf(U_IND, U_ART, U_HUE, NO_OBS)

    /** Respuestas guardadas con los nombres viejos → nombres nuevos (se aplica al leer cada vivienda). */
    val RENOMBRES = mapOf("No se ve" to NO_OBS, "Industrial sólido" to U_IND, "Artesanal sólido" to U_ART, "Pandereta o hueco" to U_HUE)

    val SECCIONES = listOf(
        Seccion("Planta del 1.er piso: densidad de muros", listOf(1, 3, 8), listOf(
            Dato("IV_MUROS", "Todos los muros del 1.er piso", Tipo.MUROS, ayuda = "Uno por muro, medido con wincha o medidor láser. X = paralelo a la fachada."),
            Dato("IV_P3_MT", "Área de todos los muros, si no anota el croquis", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_P3_AT", "Área techada del 1.er piso", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_P3_N", "Número de pisos", Tipo.NUMERO),
            Dato("IV_P3_H", "h · Altura de entrepiso (de piso a piso)", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P8_L", "L · Distancia máxima entre muros transversales (arriostre), de eje a eje", Tipo.NUMERO, unidad = "m", ayuda = "Mida L como en el dibujo: entre los ejes de dos muros que cruzan, no entre columnas."),
            Dato("IV_P8_S", "s · Espesor del muro largo en ese tramo", Tipo.NUMERO, unidad = "cm", ayuda = "El espesor s del dibujo. Soga ≈ 13 cm, cabeza ≈ 23 cm."),
            Dato("IV_P1_SOLERA", "¿Viga solera continua en todos los niveles?", Tipo.OPCIONES, SNV),
            Dato("IV_P1_ENC", "¿Columnas de confinamiento en los encuentros y extremos de muros?", Tipo.OPCIONES,
                listOf(ENC_TODOS, ENC_ALGUNOS, ENC_NINGUNO, NO_OBS)),
            Dato("IV_P1_AMARRE", "Conexión muro–columna: ¿endentada o con mechas (chicotes)?", Tipo.OPCIONES, SNV),
        ), "Sin croquis, P1, P3 y P8 quedan sin dato y el índice casi nunca se puede cerrar."),
        Seccion("Pisos superiores (típico y último)", listOf(3), listOf(
            Dato("IV_PC_PISO", "Piso típico: número del primero de ellos", Tipo.NUMERO, ayuda = "Normalmente 2. El piso típico es el que se repite entre el primero y el último."),
            Dato("IV_PC_AX", "Piso típico: área de muros confinados en X", Tipo.NUMERO, unidad = "m²", ayuda = "Σ largo × espesor. Sin contar pandereta."),
            Dato("IV_PC_AY", "Piso típico: área de muros confinados en Y", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_PC_MT", "Piso típico: área de TODOS los muros (resistan o no)", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_PC_U", "Piso típico: ladrillo de los muros", Tipo.OPCIONES, UNIDADES),
            Dato("IV_PU_AX", "Último piso: área de muros confinados en X", Tipo.NUMERO, unidad = "m²", ayuda = "Σ largo × espesor. Sin contar pandereta."),
            Dato("IV_PU_AY", "Último piso: área de muros confinados en Y", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_PU_MT", "Último piso: área de TODOS los muros (resistan o no)", Tipo.NUMERO, unidad = "m²"),
            Dato("IV_PU_U", "Último piso: ladrillo de los muros", Tipo.OPCIONES, UNIDADES),
        ), "Llénelo si el piso típico o el último tienen pandereta, menos muros o muros sin confinar. Si son iguales al primero, déjelo vacío. Manda el piso más débil."),
        Seccion("Material de los muros", listOf(2), listOf(
            Dato("IV_P2_U", "Unidad de los muros portantes (E.070, Tabla 2)", Tipo.OPCIONES, listOf(U_IND, U_ART, U_HUE, "Mezcladas", NO_OBS),
                ayuda = "Hueca o tubular: TODOS los portantes. Si son solo algunos, marque Mezcladas y no los anote en el croquis."),
            Dato("IV_P2_J", "Juntas y mortero", Tipo.OPCIONES, listOf("10–15 mm, llenas", "Fuera de rango en menos del 25 %", "Más de 15 mm o vacías en 25 % o más", "Mortero se desmorona al rayarlo", NO_OBS)),
        )),
        Seccion("Terreno", listOf(4), listOf(
            Dato("IV_P4_TERRENO", "Terreno de apoyo", Tipo.OPCIONES, listOf("Roca", "Suelo", "No se sabe")),
            Dato("IV_P4_P", "Pendiente del terreno", Tipo.NUMERO, unidad = "%", ayuda = "Perpendicular a las curvas de nivel. Se puede traer del mapa."),
            Dato("IV_P4_DH", "Diferencia de cotas de cimentación (Δh)", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P4_CIM", "¿La vivienda cuenta con cimiento?", Tipo.OPCIONES, SNV),
            Dato("IV_P4_EMP", "¿Pirca, muro de contención o corte que empuja?", Tipo.OPCIONES, SN),
        )),
        Seccion("Entrepiso y techo", listOf(5, 9), listOf(
            Dato("IV_P5_TIPO", "Entrepiso (o techo si es de 1 piso)", Tipo.OPCIONES, listOf("Losa de concreto", "Madera o calamina sobre vigas")),
            Dato("IV_P5_CON", "¿Vaciado junto con la viga solera / bien conectado?", Tipo.OPCIONES, SNV),
            Dato("IV_P5_DES", "Discontinuidad del diafragma: ¿losas a distinto nivel o medios niveles?", Tipo.OPCIONES, SN),
            Dato("IV_P9_CUB", "Tipo de techo", Tipo.OPCIONES, listOf("Losa de concreto", "Liviana plana", "Liviana inclinada sobre vigas", "Tijerales con tirante", "Tijerales o bóveda sin tirante")),
            Dato("IV_P9_SOL", "¿Cubierta con viga solera o amarre perimetral?", Tipo.OPCIONES, SNV),
        )),
        Seccion("Configuración en planta y en elevación", listOf(6, 7), listOf(
            Dato("IV_P6_MENOR", "a · Lado menor de la planta", Tipo.NUMERO, unidad = "m", ayuda = "Del cuerpo principal (croquis u ortofoto)."),
            Dato("IV_P6_MAYOR", "b · Lado mayor de la planta", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P6_SAL", "c · Esquinas entrantes: cuánto se mete la planta en una esquina", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P7_AB_A", "Piso blando: ancho del 1.er piso sin muros (cochera, tienda)", Tipo.NUMERO, unidad = "m", ayuda = "0 si no hay. La app calcula el % del área."),
            Dato("IV_P7_AB_F", "Piso blando: fondo del 1.er piso sin muros", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P7_RET", "d · Irregularidad geométrica vertical: cuántos metros se mete (retiro) o sobresale (volado) un piso", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P7_T", "Cuerpo alto sobre el resto (torre): altura T del cuerpo que sobresale", Tipo.NUMERO, unidad = "m", ayuda = "0 si no hay. La app calcula T ÷ H."),
            Dato("IV_P7_HT", "Altura total H de la casa", Tipo.NUMERO, unidad = "m"),
            Dato("IV_P7_MAT", "Discontinuidad en los sistemas resistentes: ¿muros de otro material que los de abajo? (sólido abajo, pandereta arriba)", Tipo.OPCIONES, SN),
        )),
        Seccion("Parapetos y tanques", listOf(10), listOf(
            Dato("IV_P10_PAR", "Parapeto", Tipo.OPCIONES, listOf("No hay", "Menor a 1 m, retirado o arriostrado", "Mayor a 1 m arriostrado", "Hasta 1 m sin arriostre", "Mayor a 1 m sin arriostre")),
            Dato("IV_P10_TAN", "Tanque elevado", Tipo.OPCIONES, listOf("No hay", "Anclado", "Sin anclaje")),
            Dato("IV_P10_SUE", "¿Materiales sueltos en el techo o volados añadidos mal conectados?", Tipo.OPCIONES, SN),
        )),
        // 16-dic: se quitó «Riesgos aparte del índice» (no cambian el índice; pedido del usuario)
        Seccion("Daños (del análisis de la foto)", listOf(11), listOf(
            Dato("IV_P11_ANCHO", "Ancho de la grieta más grande", Tipo.NUMERO, unidad = "mm", ayuda = "Elija la referencia de abajo (cabello, tarjeta, moneda, lápiz) o escriba los mm si los midió. Sin grietas: 0."),
            Dato("IV_P11_DIF", "¿Las grietas están en todo el piso (difundidas)?", Tipo.OPCIONES, SN),
            Dato("IV_P11_TIPOS", "¿Qué grietas hay en los muros? Marque todas las que vea", Tipo.VARIAS, listOf("Vertical", "Horizontal", "Diagonal", "En X", "Ninguna"),
                ayuda = "El sistema cuenta si hay diagonales o en X (lo que pide el método)."),
            Dato("IV_P11_PLOMO", "¿Muro o columna fuera de plomo?", Tipo.OPCIONES, SN),
            Dato("IV_P11_HUM", "Humedad", Tipo.OPCIONES, listOf("No", "Superficial", "Con pérdida de material")),
            Dato("IV_P11_ACE", "Acero expuesto", Tipo.OPCIONES, listOf("No", "Óxido superficial", "Con pérdida de sección")),
        )),
    )

    val TODOS = SECCIONES.flatMap { it.datos }

    /** 17-dic (los ingenieros: «el cuestionario es muy largo»): datos de detalle que van plegados en «Más detalle (opcional)».
     *  Solo los que NO bloquean el índice: si faltan, el parámetro sale como rango (se prueban todos sus valores) o se ignora. */
    private val EXTRA = setOf("IV_P3_MT", "IV_P8_S", "IV_PC_PISO", "IV_PC_AX", "IV_PC_AY", "IV_PC_MT", "IV_PC_U",
        "IV_PU_AX", "IV_PU_AY", "IV_PU_MT", "IV_PU_U", "IV_P4_DH", "IV_P5_DES", "IV_P9_SOL", "IV_P6_SAL", "IV_P7_HT",
        "IV_P10_SUE", "IV_P11_DIF", "IV_P11_PLOMO")
    /** la altura total H solo hace falta si hay una torre (T > 0) */
    fun esExtra(k: String, r: Map<String, String>) = k in EXTRA && !(k == "IV_P7_HT" && (n(r, "IV_P7_T") ?: 0.0) > 0)
    fun principales(s: Seccion, r: Map<String, String>) = s.datos.filter { !esExtra(it.clave, r) }
    fun totalPrincipales(r: Map<String, String>) = SECCIONES.sumOf { principales(it, r).size }
    fun respondidosPrincipales(r: Map<String, String>) = SECCIONES.sumOf { s -> principales(s, r).count { !r[it.clave].isNullOrBlank() } }

    // ------------------------------------------------------------- croquis
    class Muro(val dir: String, val largo: Double, val espesorCm: Double, val confinado: String) {
        fun texto() = "$dir;$largo;$espesorCm;$confinado"
    }

    fun muros(r: Map<String, String>): List<Muro> = (r["IV_MUROS"] ?: "").lines().mapNotNull { l ->
        val p = l.split(';')
        if (p.size < 4) null else {
            val L = p[1].replace(',', '.').toDoubleOrNull(); val t = p[2].replace(',', '.').toDoubleOrNull()
            if (L == null || t == null || L <= 0 || t <= 0) null else Muro(p[0], L, t, p[3])
        }
    }

    fun murosTexto(m: List<Muro>) = m.joinToString("\n") { it.texto() }

    /** Área en planta (m²) de todos los muros del croquis, resistan o no: es la que pesa. */
    fun areaTodos(r: Map<String, String>) = muros(r).sumOf { it.largo * it.espesorCm / 100 }

    /** Albañilería sin confinamiento CONFIRMADA: hay croquis y ningún muro está confinado ni en duda -> fuera de alcance. */
    fun sinConfinamiento(r: Map<String, String>) = muros(r).let { m -> m.isNotEmpty() && m.all { it.confinado == "No" } }

    /** Áreas de muro (m²) por dirección: (mínimo, máximo) según los muros de confinamiento desconocido. Solo muros ≥ 1,20 m (E.070). */
    fun areas(r: Map<String, String>): List<Pair<Double, Double>>? {
        val m = muros(r).filter { it.largo >= 1.2 }
        if (m.isEmpty()) return null
        fun a(dir: String, incluirDudosos: Boolean) = m.filter { it.dir == dir && (it.confinado == "Sí" || (incluirDudosos && it.confinado != "No")) }
            .sumOf { it.largo * it.espesorCm / 100 }
        val xs = listOf(a("X", false), a("X", true)); val ys = listOf(a("Y", false), a("Y", true))
        return xs.flatMap { x -> ys.map { y -> x to y } }.distinct()      // cada dirección puede salir por su lado
    }

    // ------------------------------------------------------------- utilidades
    private fun n(r: Map<String, String>, k: String) = Indice.num(r, k)
    private fun rango(lo: Int, hi: Int) = Indice.LETRAS.substring(lo, hi + 1)
    private fun union(vararg s: String?) = Indice.LETRAS.filter { c -> s.any { it != null && c in it } }.ifEmpty { null }
    /** Opción Sí/No/No se ve → lista de valores posibles (null = sin responder). */
    private fun sn(r: Map<String, String>, k: String): List<Boolean>? = when (r[k]) { "Sí" -> listOf(true); "No" -> listOf(false); NO_OBS, "No se ve" -> listOf(true, false); else -> null }

    // ------------------------------------------------------------- reglas por parámetro
    fun p1(r: Map<String, String>): String? {
        val m = muros(r)
        if (m.isEmpty()) return null
        val total = m.sumOf { it.largo }
        val fs = listOf(m.filter { it.confinado == "Sí" }.sumOf { it.largo } / total, m.filter { it.confinado != "No" }.sumOf { it.largo } / total)
        val sol = sn(r, "IV_P1_SOLERA") ?: listOf(true, false)
        // «en todos» = sí; «en algunos» o «en ninguno» = no (para la clase A hacen falta columnas en TODOS los encuentros); antes era Sí/No
        val enc = when (r["IV_P1_ENC"]) { "Sí", ENC_TODOS -> listOf(true); "No", ENC_ALGUNOS, ENC_NINGUNO -> listOf(false); else -> listOf(true, false) }
        val ama = sn(r, "IV_P1_AMARRE") ?: listOf(true, false)
        val res = mutableSetOf<Char>()
        for (f in fs) for (s in sol) for (e in enc) for (a in ama) res += when {
            f < 0.4 || !a -> 'D'
            !s -> 'C'
            f >= 0.9 && e -> 'A'
            f >= 0.7 -> 'B'
            else -> 'C'
        }
        return Indice.LETRAS.filter { it in res }
    }

    fun p2(r: Map<String, String>): String? {
        val u = r["IV_P2_U"]?.let { RENOMBRES[it] ?: it }; val j = r["IV_P2_J"]
        if (u.isNullOrEmpty() && j.isNullOrEmpty()) return null
        if (u == U_HUE) return "D"
        val juntaMala = j == "Más de 15 mm o vacías en 25 % o más" || j == "Mortero se desmorona al rayarlo"
        if (u == "Mezcladas" || juntaMala) return "C"
        val jOk = j == "10–15 mm, llenas"; val jPoco = j == "Fuera de rango en menos del 25 %"
        return when (u) {
            U_IND -> if (jOk) "A" else if (jPoco) "B" else "ABC"
            U_ART -> if (jOk) "B" else "BC"
            else -> "ABCD"                                       // no se ve la unidad (tarrajeado por ambas caras)
        }
    }

    fun p4(r: Map<String, String>): String? {
        val p = n(r, "IV_P4_P") ?: return null
        val dhs = n(r, "IV_P4_DH")?.let { listOf(it) } ?: listOf(0.0, 0.5, 1.5)     // sin medir: cualquiera
        val terrenos = when (r["IV_P4_TERRENO"]) { "Roca" -> listOf(true); "Suelo" -> listOf(false); else -> listOf(true, false) }
        val cims = sn(r, "IV_P4_CIM") ?: listOf(true, false)
        val emps = sn(r, "IV_P4_EMP") ?: listOf(true, false)
        val res = mutableSetOf<Char>()
        for (roca in terrenos) for (cim in cims) for (emp in emps) for (dh in dhs) res += when {
            roca -> if (p <= 10) 'A' else if (p <= 30) 'B' else if (p <= 50) 'C' else 'D'
            p > 50 || dh > 1 -> 'D'
            emp -> if (cim) 'C' else if (p <= 30) 'C' else 'D'
            p <= 10 -> if (dh == 0.0) 'A' else 'B'
            cim -> if (p <= 30) 'B' else 'C'
            else -> if (p <= 20) 'B' else if (p <= 30) 'C' else 'D'
        }
        return Indice.LETRAS.filter { it in res }
    }

    fun p5(r: Map<String, String>): String? {
        val tipo = r["IV_P5_TIPO"] ?: return null
        val con = sn(r, "IV_P5_CON") ?: listOf(true, false)
        val des = sn(r, "IV_P5_DES") ?: listOf(true, false)
        val res = mutableSetOf<Char>()
        for (c in con) for (d in des) res += if (tipo == "Losa de concreto") { if (!c) 'D' else if (d) 'B' else 'A' } else { if (c) 'C' else 'D' }
        return Indice.LETRAS.filter { it in res }
    }

    fun p7(r: Map<String, String>): String? {
        val ab = abiertoPct(r); val to = torrePct(r)
        // el retiro o volado se escribe en metros; el método usa el cambio de área (%), que aquí se estima como metros ÷ lado menor de la planta
        val retM = n(r, "IV_P7_RET"); val menor = n(r, "IV_P6_MENOR")
        val re = if (retM == null) null else if (retM <= 0.0) 0.0 else if (menor != null && menor > 0) 100 * retM / menor else null
        if (ab == null && re == null && to == null && r["IV_P7_MAT"].isNullOrEmpty()) return null
        val res = mutableSetOf<Char>()
        for (a in ab?.let { listOf(it) } ?: listOf(0.0, 5.0, 15.0, 30.0))
            for (e in re?.let { listOf(it) } ?: listOf(0.0, 15.0, 30.0))
                for (t in to?.let { listOf(it) } ?: listOf(0.0, 5.0, 20.0, 50.0))
                    for (mat in sn(r, "IV_P7_MAT") ?: listOf(true, false)) {
                        val c1 = if (a <= 0) 0 else if (a <= 10) 1 else if (a <= 20) 2 else 3
                        val c2 = if (e <= 10) 0 else if (e <= 20) 1 else 2
                        val c3 = if (t <= 0) 0 else if (t < 10) 1 else if (t <= 40) 2 else 3
                        var c = max(c1, max(c2, c3))
                        if (mat) c = if (c <= 1) 2 else 3
                        res += Indice.LETRAS[c]
                    }
        return Indice.LETRAS.filter { it in res }
    }

    /** % del área del 1.er piso sin muros: ancho × fondo (m) ÷ área techada (o a × b de la planta). Si no, el % escrito antes. */
    fun abiertoPct(r: Map<String, String>): Double? {
        val a = n(r, "IV_P7_AB_A"); val f = n(r, "IV_P7_AB_F")
        if (a != null && a <= 0.0) return 0.0
        val area = n(r, "IV_P3_AT") ?: n(r, "IV_P6_MENOR")?.let { m -> n(r, "IV_P6_MAYOR")?.let { it * m } }
        if (a != null && f != null && area != null && area > 0) return (100 * a * f / area).coerceAtMost(100.0)
        return n(r, "IV_P7_ABIERTO")
    }

    /** T ÷ H × 100 con las dos alturas en metros. Si no, el % escrito antes. */
    fun torrePct(r: Map<String, String>): Double? {
        val t = n(r, "IV_P7_T"); val h = n(r, "IV_P7_HT")
        if (t != null && t <= 0.0) return 0.0
        if (t != null && h != null && h > 0) return (100 * t / h).coerceAtMost(100.0)
        return n(r, "IV_P7_TORRE")
    }

    fun p9(r: Map<String, String>): String? {
        val empuje = when (r["IV_P9_CUB"]) { "Losa de concreto", "Liviana plana" -> 0; "Liviana inclinada sobre vigas", "Tijerales con tirante" -> 1; "Tijerales o bóveda sin tirante" -> 2; else -> return null }
        val sol = sn(r, "IV_P9_SOL") ?: listOf(true, false)
        return Indice.LETRAS.filter { l -> sol.any { s -> Indice.LETRAS[empuje + if (s) 0 else 1] == l } }
    }

    fun p10(r: Map<String, String>): String? {
        val par = r["IV_P10_PAR"]?.let { mapOf("No hay" to 0, "Menor a 1 m, retirado o arriostrado" to 1, "Mayor a 1 m arriostrado" to 1,
            "Hasta 1 m sin arriostre" to 2, "Mayor a 1 m sin arriostre" to 3)[it] }
        val tan = r["IV_P10_TAN"]?.let { mapOf("No hay" to 0, "Anclado" to 1, "Sin anclaje" to 3)[it] }
        val sue = when (r["IV_P10_SUE"]) { "Sí" -> 3; "No" -> 0; else -> null }
        val vistos = listOfNotNull(par, tan, sue)
        if (vistos.isEmpty()) return null
        val lo = vistos.max()
        return rango(lo, if (vistos.size < 3) 3 else lo)
    }

    /** Grietas marcadas por tipo → ¿hay diagonales o en X? (Sí/No); null si no se marcó nada. */
    fun diagonalDe(tipos: String): String? = tipos.split(',').map { it.trim() }.filter { it.isNotEmpty() }.let { t ->
        if (t.isEmpty()) null else if ("Diagonal" in t || "En X" in t) "Sí" else "No" }

    fun p11(r0: Map<String, String>): String? {
        val r = if (r0["IV_P11_DIAG"].isNullOrEmpty()) r0 + ("IV_P11_DIAG" to (diagonalDe(r0["IV_P11_TIPOS"].orEmpty()) ?: "")) else r0
        val claves = listOf("IV_P11_ANCHO", "IV_P11_DIF", "IV_P11_DIAG", "IV_P11_PLOMO", "IV_P11_HUM", "IV_P11_ACE")
        if (claves.all { r[it].isNullOrEmpty() }) return null
        fun posibles(k: String, todos: List<String>) = r[k]?.takeIf { it.isNotEmpty() }?.let { listOf(it) } ?: todos
        val res = mutableSetOf<Char>()
        for (a in n(r, "IV_P11_ANCHO")?.let { listOf(it) } ?: listOf(0.0, 0.5, 1.5, 2.5, 4.0))
            for (dif in posibles("IV_P11_DIF", listOf("Sí", "No")))
                for (diag in posibles("IV_P11_DIAG", listOf("Sí", "No")))
                    for (plomo in posibles("IV_P11_PLOMO", listOf("Sí", "No")))
                        for (hum in posibles("IV_P11_HUM", listOf("No", "Superficial", "Con pérdida de material")))
                            for (ace in posibles("IV_P11_ACE", listOf("No", "Óxido superficial", "Con pérdida de sección")))
                                res += when {
                                    plomo == "Sí" || a > 3 || ace == "Con pérdida de sección" -> 'D'
                                    a >= 2 || diag == "Sí" || hum == "Con pérdida de material" || ace == "Óxido superficial" -> 'C'
                                    a >= 1 -> if (dif == "Sí") 'C' else 'B'
                                    a > 0 || hum == "Superficial" -> 'B'
                                    else -> 'A'
                                }
        return Indice.LETRAS.filter { it in res }
    }

    fun automatica(r: Map<String, String>, n: Int): String? = when (n) {
        1 -> p1(r); 2 -> p2(r); 3 -> Indice.p3(r)?.clases; 4 -> p4(r); 5 -> p5(r); 6 -> Indice.p6(r); 7 -> p7(r)
        8 -> Indice.p8(r); 9 -> p9(r); 10 -> p10(r); 11 -> p11(r); else -> null
    }

    /** Alertas que salen solas de los datos (además de las que marca el inspector). */
    fun alertasAuto(r: Map<String, String>): Set<String> = buildSet {
        if (((n(r, "IV_P11_ANCHO") ?: 0.0) >= 3 && r["IV_P11_ELEM"] != "Otro (tarrajeo, parapeto, tabique)") || r["IV_P11_X"] == "Sí") add("IV_AL2")
        if (r["IV_P11_PLOMO"] == "Sí") add("IV_AL3")
        if (r["IV_P11_ACE"] == "Con pérdida de sección") add("IV_AL4")
        val u = r["IV_P2_U"]?.let { RENOMBRES[it] ?: it }
        if (u == U_HUE && (n(r, "IV_P3_N") ?: 0.0) >= 2) add("IV_AL5")
        if (r["IV_VUELCO"] == "Sí") add("IV_AL7")
        if (u == U_ART && (n(r, "IV_P3_N") ?: 0.0) >= 3) add("IV_AL11")
        if (r["IV_GOL_DESNIVEL"] == "Sí" && n(r, "IV_GOL_JUNTA")?.let { it < juntaMinimaCm(r) } == true) add("IV_AL8")
        if (r["IV_CC"] == "Sí") add("IV_AL9")
    }

    /** E.030-2026, Art. 52.2: s = 0,02·Z·S·h ≥ 0,03 m (Z = 0,45). Sin altura medida vale el mínimo de 3 cm. */
    fun juntaMinimaCm(r: Map<String, String>): Double {
        val s = when (r["IV_SUELO"]) { "Roca o grava densa" -> 1.0; "Suelo blando o relleno" -> 1.2; else -> 1.1 }
        return max(3.0, 100 * 0.02 * 0.45 * s * (n(r, "IV_GOL_H") ?: 0.0))
    }

    fun respondidos(r: Map<String, String>) = TODOS.count { !r[it.clave].isNullOrBlank() }
}
