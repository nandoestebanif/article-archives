package pe.socis.estabilizador

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.File
import kotlinx.coroutines.launch

/**
 * 17-dic: revisión de ELEMENTOS paso a paso («está muy engorroso»).
 * El ingeniero corrige lo que SE VE (pisos, columnas, vigas) y la app calcula sola lo que pide la norma
 * (ancho mínimo, paño más largo, confinamiento). Cada cambio se ve al instante sobre la foto.
 * Pasos: 1 foto · 2 escala · 3 pisos · 4 columnas · 5 vigas · 6 resumen.
 */
/** [cmPx] = escala de la foto en esa columna (cm por píxel). No cambia si el ingeniero escribe el ancho medido con wincha. */
private class Col(val x0: Double, val x1: Double, val cm: Double, val manual: Boolean = false, val cmPx: Double = if (x1 > x0) cm / (x1 - x0) else 0.0,
                  val nota: String = "") {
    /** entra en el «cumple / no cumple»: no está cortada por el borde ni es de esquina, o la midió el ingeniero */
    val cuenta get() = manual || nota.isEmpty()
}

/** Escala (cm/px) en la posición x: interpolada entre las dos columnas vecinas (con la foto de costado, la escala cambia a lo largo). */
private fun escalaEn(cols: List<Col>, x: Double, general: Double): Double {
    val c = cols.filter { it.cmPx > 0 }.sortedBy { (it.x0 + it.x1) / 2 }
    if (c.isEmpty()) return general
    val izq = c.lastOrNull { (it.x0 + it.x1) / 2 <= x }; val der = c.firstOrNull { (it.x0 + it.x1) / 2 >= x }
    if (izq == null) return der!!.cmPx; if (der == null || der === izq) return izq.cmPx
    val a = (izq.x0 + izq.x1) / 2; val b = (der.x0 + der.x1) / 2
    return izq.cmPx + (der.cmPx - izq.cmPx) * (x - a) / (b - a)
}

/** Paños que midió el servidor (con la perspectiva corregida si había 2 marcas): x0, x1 en px y cm. */
private fun panosServidor(f: Foto): List<Triple<Double, Double, Double>> = f.extra?.optJSONObject("medidas")?.optJSONArray("muros")?.let { a ->
    (0 until a.length()).map { k -> a.getJSONObject(k).let { o -> val r = o.optJSONArray("cm")
        Triple(o.getDouble("x0"), o.getDouble("x1"), o.optDouble("cm_med").takeUnless { it.isNaN() } ?: r?.let { (it.getDouble(0) + it.getDouble(1)) / 2 } ?: 0.0) } }
}.orEmpty()

private const val PASOS_ELEM = 6

@Composable
fun ColumnScope.AsistenteElementos(v: Vivienda, foto: Foto, carpeta: File, alRevisar: (String, Revision?) -> Unit,
                                   alTerminar: () -> Unit, alVerLista: () -> Unit, alEditar: (Foto) -> Unit, servidor: String = "") {
    val alcance = rememberCoroutineScope()
    val md = Medidas.de(foto)
    val bmp = remember(foto.id) { fotoBase(foto) }
    var paso by rememberSaveable(v.id, "elem") { mutableIntStateOf(1) }
    // pisos: del modelo (A6); se ajusta con − / +
    var pisos by rememberSaveable(v.id, "pisos") { mutableIntStateOf(Evaluar.delModelo(v, "A6")?.valor?.filter { it.isDigit() }?.take(1)?.toIntOrNull()?.coerceIn(1, 6) ?: 1) }
    // columnas: las que midió el servidor (en px de la foto analizada) con su ancho al centro del rango
    val cols = remember(foto.id) {
        mutableStateListOf<Col>().apply {
            foto.extra?.optJSONObject("medidas")?.optJSONArray("columnas")?.let { a ->
                for (k in 0 until a.length()) a.getJSONObject(k).let { o ->
                    val r = o.optJSONArray("cm"); val cm = o.optDouble("cm_med").takeUnless { it.isNaN() } ?: r?.let { (it.getDouble(0) + it.getDouble(1)) / 2 } ?: 0.0
                    add(Col(o.getDouble("x0"), o.getDouble("x1"), cm, nota = o.optString("nota")))
                }
            }
            sortBy { it.x0 }
        }
    }
    val vigas = remember(v.id) { mutableStateMapOf<Int, String>() }      // piso -> Sí / No / No se ve
    var sirve by rememberSaveable(v.id, "sirve") { mutableStateOf<Boolean?>(null) }
    var cambios by rememberSaveable(v.id, "cambios") { mutableStateOf(false) }

    val titulos = listOf("¿La foto sirve?", "Escala", "Pisos", "Columnas", "Vigas", "Resumen")
    Encabezado("1. Elementos", "Paso $paso de $PASOS_ELEM · ${titulos[paso - 1]}", atras = alTerminar)
    // barra de avance
    Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        (1..PASOS_ELEM).forEach { k -> Box(Modifier.weight(1f).height(5.dp).background(if (k <= paso) AZUL else Color(0xFFD5DCE4), RoundedCornerShape(50))) }
    }
    val scroll = rememberScrollState()
    LaunchedEffect(paso) { scroll.scrollTo(0) }
    Column(Modifier.weight(1f).verticalScroll(scroll).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        when (paso) {
            1 -> Tarjeta {
                Text("¿Se ve TODA la fachada, con el techo y la base, y la foto está tomada de frente?", fontSize = 17.sp, fontWeight = FontWeight.Bold)
                if (bmp != null) FotoZoom(bmp, 380.dp)
                if (foto.extra?.optBoolean("fachada_completa") == false) Text("El modelo cree que falta una parte: " + foto.extra?.optString("motivo").orEmpty(), fontSize = 14.sp, color = AVISO)
                Opcion("Sí, se ve completa", sirve == true) { sirve = true; paso = 2 }
                Opcion("No: falta una parte o está muy de costado", sirve == false) { sirve = false }
                if (sirve == false) Text("Vuelva al paso 2 (Fotos) y tome otra. Si no se puede, siga: lo que no se vea quedará como «no se pudo determinar».", fontSize = 14.sp, color = AVISO)
            }
            2 -> Tarjeta {
                Text("¿El recuadro amarillo está sobre la marca de 20 cm?", fontSize = 17.sp, fontWeight = FontWeight.Bold)
                val conFoto = FotoMedidas(foto, "S1", alCorregirMarca = { ms ->
                    alcance.launch { corregirMarcas(foto, ms, servidor)?.let { (s1, _, _) ->
                        alRevisar("S1", Revision("corregido", s1))
                        // las columnas del modelo toman los anchos nuevos; las que el ingeniero midió o agregó se quedan
                        val nuevas = foto.extra?.optJSONObject("medidas")?.optJSONArray("columnas")
                        if (nuevas != null) {
                            val manuales = cols.filter { it.manual }
                            cols.clear()
                            for (k in 0 until nuevas.length()) nuevas.getJSONObject(k).let { o ->
                                val cm = o.optDouble("cm_med").takeUnless { it.isNaN() } ?: o.getJSONArray("cm").let { (it.getDouble(0) + it.getDouble(1)) / 2 }
                                if (manuales.none { kotlin.math.abs(it.x0 - o.getDouble("x0")) < 3 }) cols.add(Col(o.getDouble("x0"), o.getDouble("x1"), cm, nota = o.optString("nota")))
                            }
                            cols.addAll(manuales); cols.sortBy { it.x0 }
                        }
                        cambios = true
                    } }
                })
                if (!conFoto) Text("Esta foto no trae medidas. Siga: los anchos se pueden escribir a mano en el paso 4.", fontSize = 14.sp)
                Ayuda("Si el recuadro está sobre la marca, toque «Siguiente». Si no, «Corregir la marca en la foto»: marque las 4 esquinas del cuadro negro con la lupa y, si hay, también la 2.ª marca (con las dos se corrige la perspectiva).")
            }
            3 -> Tarjeta {
                Text("¿Cuántos pisos tiene la casa?", fontSize = 17.sp, fontWeight = FontWeight.Bold)
                if (bmp != null) FotoZoom(bmp, 380.dp)
                Evaluar.delModelo(v, "A6")?.let { Text("El modelo cuenta: ${it.valor}", fontSize = 14.sp, color = Color(0xFF5C6B7A)) }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    OutlinedButton(onClick = { if (pisos > 1) { pisos--; cambios = true } }, modifier = Modifier.size(64.dp), contentPadding = PaddingValues(0.dp)) { Text("−", fontSize = 28.sp) }
                    Text("$pisos", fontSize = 44.sp, fontWeight = FontWeight.Bold, color = AZUL, modifier = Modifier.padding(horizontal = 28.dp))
                    OutlinedButton(onClick = { if (pisos < 6) { pisos++; cambios = true } }, modifier = Modifier.size(64.dp), contentPadding = PaddingValues(0.dp)) { Text("+", fontSize = 28.sp) }
                }
                Text(if (pisos == 1) "piso" else "pisos", fontSize = 16.sp, modifier = Modifier.align(Alignment.CenterHorizontally))
                Text("Solo los pisos con techo encima.", fontSize = 14.sp, color = Color(0xFF44505C), modifier = Modifier.align(Alignment.CenterHorizontally))
                Ayuda("Cuente solo los pisos que tienen techo encima (losa o techo liviano). La azotea sin techo no es un piso: una casa con el 1.er piso techado y la azotea abierta arriba tiene 1 piso.")
            }
            4 -> PasoColumnas(foto, md, bmp, cols) { cambios = true }
            5 -> Tarjeta {
                Text("¿Cada piso tiene viga (o losa) encima, apoyada en las columnas?", fontSize = 17.sp, fontWeight = FontWeight.Bold)
                FotoResaltada(foto, carpeta, setOf(3, 4), Modifier.fillMaxWidth().heightIn(max = 300.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Leyenda(Color(COLOR_CLASE[4] ?: 0), "Viga o losa"); Leyenda(Color(COLOR_CLASE[3] ?: 0), "Columna")
                }
                (1..pisos).forEach { k ->
                    Text("Piso $k", fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Sí", "No", "No se ve").forEach { o -> FilterChip(selected = vigas[k] == o, onClick = { vigas[k] = o; cambios = true }, label = { Text(o) }) }
                    }
                }
            }
            6 -> Resumen(v, cols, pisos, vigas)
        }
    }
    Surface(shadowElevation = 6.dp) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { if (paso > 1) paso-- else alTerminar() }, modifier = Modifier.weight(1f).heightIn(min = 50.dp)) { Text(if (paso > 1) "‹ Atrás" else "‹ Zonas") }
                if (paso < PASOS_ELEM) Button(onClick = { paso++ }, modifier = Modifier.weight(1.4f).heightIn(min = 50.dp)) { Text("Siguiente ›") }
                else Button(onClick = { guardar(v, cols, pisos, vigas, cambios, alRevisar); alTerminar() }, 
                    modifier = Modifier.weight(1.4f).heightIn(min = 50.dp)) { Text("✓ Guardar todo") }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                OutlinedButton(onClick = alVerLista, modifier = Modifier.weight(1f).padding(end = 4.dp)) { Text("☰ Ver dato por dato", fontSize = 12.sp) }
                if (Mascara.prediccion(carpeta, foto.id).exists()) OutlinedButton(onClick = { alEditar(foto) }, modifier = Modifier.weight(1f).padding(start = 4.dp)) { Text("✎ Corregir el dibujo", fontSize = 12.sp) }
            }
        }
    }
}

@Composable
private fun Opcion(texto: String, elegida: Boolean, alTocar: () -> Unit) {
    OutlinedButton(onClick = alTocar, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
        colors = if (elegida) ButtonDefaults.outlinedButtonColors(containerColor = Color(0xFFE3F0FB)) else ButtonDefaults.outlinedButtonColors()) { Text(texto, fontSize = 15.sp) }
}

@Composable
private fun Leyenda(c: Color, t: String) = Row(verticalAlignment = Alignment.CenterVertically) {
    Box(Modifier.size(14.dp).background(c, RoundedCornerShape(3.dp))); Text(" $t", fontSize = 13.sp)
}

/** Paños entre columnas vecinas (cm): si es el mismo paño que midió el servidor, su medida; si no (columna agregada o
 *  quitada), con la escala de las dos columnas que lo limitan. */
private fun panos(cols: List<Col>, cmPxGeneral: Double, servidor: List<Triple<Double, Double, Double>> = emptyList()): List<Triple<Double, Double, Double>> =
    cols.sortedBy { it.x0 }.zipWithNext().filter { (a, b) -> b.x0 > a.x1 }.map { (a, b) ->
        servidor.firstOrNull { kotlin.math.abs(it.first - a.x1) < 3 && kotlin.math.abs(it.second - b.x0) < 3 && it.third > 0 }?.let { return@map Triple(a.x1, b.x0, it.third) }
        val k = listOf(a.cmPx, b.cmPx).filter { it > 0 }.average().takeUnless { it.isNaN() } ?: cmPxGeneral
        Triple(a.x1, b.x0, (b.x0 - a.x1) * k)
    }

private fun fmtM(cm: Double) = "%.2f m".format(cm / 100).replace('.', ',')

@Composable
private fun PasoColumnas(foto: Foto, md: Medidas?, bmp: android.graphics.Bitmap?, cols: MutableList<Col>, alCambiar: () -> Unit) {
    val W = md?.ancho ?: bmp?.width?.toDouble() ?: 1.0
    val cmPxGeneral = (foto.extra?.optJSONObject("medidas")?.optDouble("mm_px")?.takeUnless { it.isNaN() } ?: 0.0) / 10
    var elegida by remember { mutableIntStateOf(-1) }
    var agregando by remember { mutableStateOf(false) }
    var primerBorde by remember { mutableStateOf<Double?>(null) }
    var texto by remember { mutableStateOf("") }
    val srv = remember(foto.id) { panosServidor(foto) }
    Tarjeta {
        Text("¿Están todas las columnas? ¿Los anchos están bien?", fontSize = 17.sp, fontWeight = FontWeight.Bold)
        Text(if (agregando) (if (primerBorde == null) "Ponga el dedo en el borde IZQUIERDO de la columna que falta, ajústelo mirando la lupa y suéltelo." else "Ahora el borde DERECHO, igual. Después escriba su ancho con wincha.")
             else "Toque una columna para cambiar su ancho o quitarla.", fontSize = 14.sp, color = if (agregando) AZUL else Color(0xFF44505C),
             fontWeight = if (agregando) FontWeight.SemiBold else FontWeight.Normal)
        if (bmp != null) {
            val fila = md?.fila ?: 0.6
            val enfoque: Rect? = null
            FotoZoom(bmp, 380.dp, enfoque, tocarAlInstante = agregando, alTocar = { p ->
                val x = p.x * W
                if (agregando) {
                    val a = primerBorde
                    if (a == null) primerBorde = x else {
                        val x0 = minOf(a, x); val x1 = maxOf(a, x)
                        // ancho estimado con la escala de la columna más cercana (o la general)
                        val k = escalaEn(cols, (x0 + x1) / 2, cmPxGeneral)
                        cols.add(Col(x0, x1, (x1 - x0) * k, manual = true, cmPx = k)); cols.sortBy { it.x0 }
                        primerBorde = null; agregando = false; alCambiar()
                        elegida = cols.indexOfFirst { it.x0 == x0 }; texto = ""
                    }
                } else {
                    elegida = cols.indexOfFirst { x >= it.x0 - 0.02 * W && x <= it.x1 + 0.02 * W }
                    texto = ""
                }
            }) { e ->
                val y = (fila * size.height).toFloat()
                drawLine(Color(0xFF0097A7), Offset(0f, y), Offset(size.width, y), 2f / e)
                val sx = size.width / W.toFloat()
                cols.forEachIndexed { k, c ->
                    val x0 = c.x0.toFloat() * sx; val x1 = c.x1.toFloat() * sx
                    val color = if (k == elegida) Color(0xFF17222D) else if (c.manual) Color(0xFF1565C0) else Color(0xFF8E24AA)      // elegida negro · usted azul · modelo morado
                    drawLine(color, Offset(x0, y), Offset(x1, y), 7f / e)
                    drawLine(color, Offset(x0, y - 20 / e), Offset(x0, y + 20 / e), 5f / e); drawLine(color, Offset(x1, y - 20 / e), Offset(x1, y + 20 / e), 5f / e)
                    etiquetaFoto("${k + 1}: ≈ %.0f cm".format(c.cm) + if (!c.cuenta) " (${c.nota.substringBefore(":")})" else if (!c.manual && (c.cm < 12 || c.cm > 60)) " (dudosa)" else "", (x0 + x1) / 2, y - (if (k % 2 == 0) 28 else 72) / e, e,
                        if (k == elegida) android.graphics.Color.rgb(23, 34, 45) else if (c.manual) android.graphics.Color.rgb(21, 101, 192) else android.graphics.Color.rgb(142, 36, 170))
                }
                panos(cols, cmPxGeneral, srv).forEach { (a, b, cm) ->
                    etiquetaFoto(fmtM(cm), ((a + b) / 2).toFloat() * sx, y + 48 / e, e, android.graphics.Color.rgb(0, 131, 143))
                }
                primerBorde?.let { val x = it.toFloat() * sx; drawLine(Color(0xFF1565C0), Offset(x, y - 60 / e), Offset(x, y + 60 / e), 5f / e) }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) { Leyenda(Color(0xFF8E24AA), "columna del modelo"); Leyenda(Color(0xFF00838F), "paño de muro") }
        Leyenda(Color(0xFF1565C0), "columna puesta o medida por usted")
        OutlinedButton(onClick = { agregando = !agregando; primerBorde = null; elegida = -1 }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(if (agregando) "Cancelar" else "+ Agregar una columna que falta")
        }
        val c = cols.getOrNull(elegida)
        if (c != null && !agregando) Column(Modifier.fillMaxWidth().background(Color(0xFFE3F0FB), RoundedCornerShape(12.dp)).padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Columna ${elegida + 1}: ≈ %.0f cm".format(c.cm), fontSize = 16.sp, fontWeight = FontWeight.Bold, color = AZUL)
            OutlinedTextField(texto, { t -> texto = t.filter { it.isDigit() || it == ',' || it == '.' } }, label = { Text("Ancho medido con wincha (cm)") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.fillMaxWidth())
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = {
                    texto.replace(',', '.').toDoubleOrNull()?.takeIf { it > 0 }?.let { cm -> cols[elegida] = Col(c.x0, c.x1, cm, manual = true, cmPx = c.cmPx); alCambiar() }
                    texto = ""
                }, enabled = texto.isNotBlank(), modifier = Modifier.weight(1f)) { Text("Poner este ancho") }
                OutlinedButton(onClick = { cols.removeAt(elegida); elegida = -1; alCambiar() }, modifier = Modifier.weight(1f)) { Text("No es columna") }
            }
        }
        // lista que se actualiza junto con la foto
        cols.forEachIndexed { k, col ->
            Text("Columna ${k + 1}: ≈ %.0f cm".format(col.cm) + if (col.manual) "  (usted)" else if (col.nota.isNotEmpty()) "  (${col.nota}: no cuenta; mídala con wincha)" else "", fontSize = 15.sp,
                fontWeight = FontWeight.SemiBold, modifier = Modifier.clickable { elegida = k; texto = "" })
        }
        panos(cols, cmPxGeneral, srv).forEachIndexed { k, (_, _, cm) -> Text("Paño ${k + 1}: ${fmtM(cm)}", fontSize = 14.sp, color = Color(0xFF00838F)) }
        if (cols.isEmpty()) Text("No hay columnas marcadas. Si hay, agréguelas con el botón de arriba.", fontSize = 14.sp, color = AVISO)
    }
}

/** Lo que sale de los pasos anteriores, con lo que pide la norma. */
private class Calc(val codigo: String, val nombre: String, val valor: Valor)

private fun calcular(cols: List<Col>, pisos: Int, vigas: Map<Int, String>, cmPxGeneral: Double, srv: List<Triple<Double, Double, Double>>): List<Calc> {
    val out = mutableListOf<Calc>()
    out += Calc("A6", "Número de pisos", Valor("$pisos", "info", "Revisado por el inspector."))
    out += Calc("C1", "Columnas en la fachada", Valor("${cols.size}", "info", "Revisado por el inspector."))
    val validas = cols.filter { it.cuenta }
    if (cols.isNotEmpty() && validas.isEmpty()) out += Calc("C2", "Ancho de columnas", Valor(cols.joinToString(" · ") { "≈ %.0f".format(it.cm) } + " cm", "revisar",
        "Solo hay columnas cortadas por el borde o de esquina: mida una con wincha (paso 4)."))
    else if (validas.any { !it.manual && (it.cm < 12 || it.cm > 60) }) out += Calc("C2", "Ancho de columnas", Valor(cols.joinToString(" · ") { "≈ %.0f".format(it.cm) } + " cm", "revisar",
        "Medida dudosa: algún ancho salió fuera de lo posible (12 a 60 cm). Toque esa columna en el paso 4 y escriba su ancho con wincha."))
    else if (cols.isNotEmpty()) {
        val peor = validas.minOf { it.cm }
        out += Calc("C2", "Ancho de columnas", Valor(cols.joinToString(" · ") { "≈ %.0f".format(it.cm) } + " cm",
            if (peor >= 18) "ok" else if (peor > 12) "revisar" else "problema", "E.070: columna de 15 cm como mínimo. La más angosta mide ≈ %.0f cm.".format(peor)))
    } else out += Calc("C2", "Ancho de columnas", Valor("no hay columnas", "nd", "No se marcaron columnas."))
    val ps = panos(cols, cmPxGeneral, srv)
    if (ps.isNotEmpty()) {
        val L = ps.maxOf { it.third }
        out += Calc("C3", "Separación entre columnas (paño)", Valor(ps.joinToString(" · ") { fmtM(it.third) },
            if (L <= 450) "ok" else if (L < 550) "revisar" else "problema", "E.070: columnas a no más de 5 m. El paño más largo mide ${fmtM(L)}."))
    } else out += Calc("C3", "Separación entre columnas (paño)", Valor("no determinable", "nd", "Hacen falta 2 columnas."))
    val faltaViga = (1..pisos).filter { vigas[it] == "No" }
    val sinVer = (1..pisos).filter { vigas[it] == null || vigas[it] == "No se ve" }
    val conf = when {
        cols.size < 2 -> Valor("no: menos de 2 columnas", "problema", "Un muro confinado necesita columnas a los dos lados.")
        faltaViga.isNotEmpty() -> Valor("no: falta viga en el piso ${faltaViga.joinToString()}", "problema", "Un muro confinado necesita viga arriba.")
        ps.any { it.third >= 550 } -> Valor("en parte: hay un paño de más de 5 m", "revisar", "E.070: columnas a no más de 5 m.")
        sinVer.isNotEmpty() -> Valor("no se ve la viga del piso ${sinVer.joinToString()}", "nd", "")
        else -> Valor("sí: columnas a los lados y viga arriba", "ok", "")
    }
    out += Calc("C4", "Muro confinado", conf)
    out += Calc("C5", "Columnas que llegan a la viga", when {
        faltaViga.isNotEmpty() -> Valor("no: piso ${faltaViga.joinToString()} sin viga", "problema", "")
        sinVer.isNotEmpty() -> Valor("no se ve en el piso ${sinVer.joinToString()}", "nd", "")
        else -> Valor("sí, todas llegan a una viga", "ok", "") })
    return out
}

@Composable
private fun Resumen(v: Vivienda, cols: List<Col>, pisos: Int, vigas: Map<Int, String>) {
    val general = 0.0
    Tarjeta {
        Text("Resumen: así queda", fontSize = 17.sp, fontWeight = FontWeight.Bold)
        Text("Sale de lo que usted revisó. Si algo no está bien, vuelva con «‹ Atrás».", fontSize = 13.sp, color = Color(0xFF44505C))
        calcular(cols, pisos, vigas, general, ((v.fachada ?: v.fotos.firstOrNull { it.analizada })?.let { panosServidor(it) }.orEmpty())).forEach { c ->
            Column(Modifier.fillMaxWidth().border(1.dp, Color(0xFFDDE3EA), RoundedCornerShape(12.dp)).padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(c.nombre, fontSize = 13.sp, color = Color(0xFF5C6B7A))
                Text(c.valor.valor, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                if (c.valor.estado != "info") Etiqueta(c.valor.estado, Estados.etiqueta(c.codigo, c.valor.estado))
                if (c.valor.porque.isNotBlank() && c.valor.porque != "Revisado por el inspector.") Text(c.valor.porque, fontSize = 12.sp, color = Color(0xFF5C6B7A))
            }
        }
    }
}

private fun guardar(v: Vivienda, cols: List<Col>, pisos: Int, vigas: Map<Int, String>, cambios: Boolean, alRevisar: (String, Revision?) -> Unit) {
    calcular(cols, pisos, vigas, 0.0, ((v.fachada ?: v.fotos.firstOrNull { it.analizada })?.let { panosServidor(it) }.orEmpty())).forEach { c ->
        alRevisar(c.codigo, Revision(if (cambios) "corregido" else "confirmado", c.valor))
    }
    // escala, peralte y altura libre: se aceptan tal como los dio el modelo si nadie los tocó
    listOf("S1", "C6", "C7").forEach { k -> if (v.revisiones[k] == null) Evaluar.delModelo(v, k)?.let { alRevisar(k, Revision("confirmado", it)) } }
}
