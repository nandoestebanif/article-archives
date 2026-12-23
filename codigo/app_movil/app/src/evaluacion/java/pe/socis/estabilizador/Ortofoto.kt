package pe.socis.estabilizador

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale
import pe.socis.estabilizador.GeometriaOrto.P

/** Punto dentro de la zona de estudio, para probar la pantalla desde otro lugar. No se guarda en la ficha. */
private const val PRUEBA_LAT = -11.975709
private const val PRUEBA_LON = -76.831962

/** 17-dic: además del contorno, el servidor manda por casa la altura del techo, la pendiente y el desnivel (del MDS y el MDT),
 *  de dónde salió el contorno y si conviene revisarlo. Con el servidor viejo esos campos llegan vacíos y no pasa nada. */
private class Casa(val puntos: List<P>, val pisos: Int?, val incierto: Boolean, val motivo: String,
                   val altura: Double? = null, val pendiente: Double? = null, val desnivel: Double? = null,
                   val fuente: String = "", val revisar: Boolean = false, val motivoRevision: String = "")

private fun JSONObject.num(k: String): Double? = if (!has(k) || isNull(k)) null else optDouble(k).takeUnless { it.isNaN() }
private class Recorte(val imagen: android.graphics.Bitmap, val ladoM: Double, val x0: Double, val y0: Double, val casas: List<Casa>, val fecha: String)

/** Copia a Datos del método lo que trae la casa del vuelo (solo si el dato está vacío). Devuelve qué cargó, para avisarlo. */
private fun datosDeCasa(c: Casa, v: Vivienda, alCambiar: (String, String) -> Unit): String {
    val hecho = mutableListOf<String>()
    fun poner(k: String, x: Double?, f: String, nombre: String) { if (x != null && v.respuestas[k].isNullOrBlank()) { alCambiar(k, String.format(Locale.US, f, x)); hecho += nombre } }
    poner("IV_P7_HT", c.altura, "%.1f", "la altura")
    poner("IV_P4_P", c.pendiente, "%.0f", "la pendiente")
    poner("IV_P4_DH", c.desnivel, "%.1f", "el desnivel")
    return hecho.joinToString(", ")
}

private fun leer(j: JSONObject): Recorte {
    val b = Base64.decode(j.getString("imagen"), Base64.DEFAULT)
    val lista = j.getJSONArray("casas")
    val casas = (0 until lista.length()).map { i ->
        val c = lista.getJSONObject(i); val pts = c.getJSONArray("puntos")
        var p = (0 until pts.length()).map { k -> pts.getJSONArray(k).let { P(it.getDouble(0), it.getDouble(1)) } }
        if (p.size > 3 && p.first() == p.last()) p = p.dropLast(1)
        Casa(p, if (c.isNull("pisos")) null else c.optInt("pisos"), c.optBoolean("incierto"), c.optString("motivo"),
            c.num("altura_m"), c.num("pendiente_pct"), c.num("desnivel_m"), c.optString("fuente"), c.optBoolean("revisar"), c.optString("motivo_revision"))
    }
    return Recorte(BitmapFactory.decodeByteArray(b, 0, b.size), j.getDouble("lado_m"), j.getDouble("x0"), j.getDouble("y0"), casas, j.optString("fecha"))
}

/** Lo que se manda al mapa de calor: categoría (o INCOMPLETA si faltan parámetros), rango del índice y el techo marcado. */
fun datosMapa(v: Vivienda): JSONObject {
    val iv = Indice.calcular(v.respuestas)
    val pol = JSONArray()
    v.respuestas["IV_ORTO_POLY"].orEmpty().split(';').forEach { s -> val q = s.trim().split(' '); if (q.size == 2) runCatching { pol.put(JSONArray().put(q[0].toDouble()).put(q[1].toDouble())) } }
    val cat = iv.categoria ?: if (iv.salida == "Fuera de alcance") "FUERA DE ALCANCE" else "INCOMPLETA"
    return JSONObject().put("id", v.id).put("categoria", cat).put("salida", iv.salida).put("faltan", iv.pendientes.size)
        .put("ivn_min", iv.ivnMin).put("ivn_max", iv.ivnMax).put("poligono", pol).put("lat", v.lat ?: JSONObject.NULL).put("lon", v.lon ?: JSONObject.NULL)
}

/** Ubicar la casa en la ortofoto: tocar su contorno o dibujarlo; área, perímetro y mapa de calor. */
@Composable
fun PantallaOrtofoto(v: Vivienda, servidor: String, alCambiar: (String, String) -> Unit, atras: () -> Unit, elegirCasa: (() -> Unit)? = null, alGps: (() -> Unit)? = null, alListo: (() -> Unit)? = null) {
    val alcance = rememberCoroutineScope()
    var lado by remember { mutableStateOf(40) }
    var recorte by remember { mutableStateOf<Recorte?>(null) }
    var aviso by remember { mutableStateOf("") }
    var cargando by remember { mutableStateOf(false) }
    var dibujando by remember { mutableStateOf(false) }
    var mover by remember { mutableStateOf(false) }          // mover los puntos del contorno (16-dic)
    var tomado by remember { mutableStateOf(-1) }
    var planta by remember { mutableStateOf<List<P>>(emptyList()) }
    var casa by remember { mutableStateOf<Casa?>(null) }
    var mapa by remember { mutableStateOf<android.graphics.Bitmap?>(null) }
    var textoMapa by remember { mutableStateOf("") }
    var prueba by remember { mutableStateOf(false) }

    fun cargar() {
        val lat = if (prueba) PRUEBA_LAT else v.lat; val lon = if (prueba) PRUEBA_LON else v.lon
        if (lat == null || lon == null) { aviso = "Todavía no hay ubicación. Tome el GPS (paso 1) o elija la casa en la foto aérea."; return }
        cargando = true; aviso = ""
        alcance.launch {
            withContext(Dispatchers.IO) { runCatching { leer(Cliente.ortofoto(servidor, lat, lon, lado)) } }
                .onSuccess { rc ->
                    recorte = rc; casa = null
                    // si ya se había marcado la casa, se vuelve a dibujar en este recorte
                    planta = v.respuestas["IV_ORTO_POLY"].orEmpty().split(';').mapNotNull { s ->
                        val q = s.trim().split(' '); if (q.size != 2) null else q[0].toDoubleOrNull()?.let { x -> q[1].toDoubleOrNull()?.let { y -> P(x - rc.x0, rc.y0 - y) } } }
                    if (planta.isEmpty()) {                                         // sin casa marcada todavía: si el centro (GPS o casa elegida) cae dentro de un contorno, se marca sola
                        val centro = P(rc.ladoM / 2, rc.ladoM / 2)
                        rc.casas.filter { GeometriaOrto.dentro(it.puntos, centro) }.minByOrNull { GeometriaOrto.area(it.puntos) }?.let { casa = it; planta = it.puntos }
                        if (casa != null && !prueba && v.respuestas["IV_UBIC_FUENTE"] == "ortofoto") {        // casa elegida en el mapa: ya se cargan área y lados (editables)
                            val ar = GeometriaOrto.area(planta); val ld = GeometriaOrto.rectangulo(planta)
                            alCambiar("IV_ORTO_POLY", planta.joinToString(";") { String.format(Locale.US, "%.2f %.2f", rc.x0 + it.x, rc.y0 - it.y) })
                            alCambiar("IV_ORTO_AREA", String.format(Locale.US, "%.1f", ar)); alCambiar("IV_ORTO_PERIM", String.format(Locale.US, "%.1f", GeometriaOrto.perimetro(planta)))
                            if (v.respuestas["IV_P3_AT"].isNullOrBlank()) alCambiar("IV_P3_AT", String.format(Locale.US, "%.0f", ar))
                            if (ld != null && v.respuestas["IV_P6_MENOR"].isNullOrBlank() && v.respuestas["IV_P6_MAYOR"].isNullOrBlank()) {
                                alCambiar("IV_P6_MENOR", String.format(Locale.US, "%.1f", minOf(ld.first, ld.second))); alCambiar("IV_P6_MAYOR", String.format(Locale.US, "%.1f", maxOf(ld.first, ld.second)))
                            }
                            alCambiar("IV_ORTO_AUTO", "1")
                            val extra = datosDeCasa(casa!!, v, alCambiar)
                            aviso = "Casa tomada del mapa: área y lados de planta cargados" + (if (extra.isNotEmpty()) ", y también $extra" else "") + ". Revise: el techo incluye aleros."
                        }
                    }
                }
                .onFailure { aviso = "No se pudo traer la foto aérea. " + Ayudas.mensaje(it) }
            cargando = false
        }
    }
    LaunchedEffect(lado, prueba, v.lat, v.lon) { cargar() }

    fun guardar(rc: Recorte) {
        if (prueba) { aviso = "Modo de prueba: no se guarda nada."; return }
        alCambiar("IV_ORTO_POLY", planta.joinToString(";") { String.format(Locale.US, "%.2f %.2f", rc.x0 + it.x, rc.y0 - it.y) })
        alCambiar("IV_ORTO_AREA", String.format(Locale.US, "%.1f", GeometriaOrto.area(planta)))
        alCambiar("IV_ORTO_PERIM", String.format(Locale.US, "%.1f", GeometriaOrto.perimetro(planta)))
        // área y lados de la planta del método: se copian solos (16-dic); se pueden corregir en Datos del método
        alCambiar("IV_P3_AT", String.format(Locale.US, "%.0f", GeometriaOrto.area(planta)))
        GeometriaOrto.rectangulo(planta)?.let { (a, b) -> alCambiar("IV_P6_MENOR", String.format(Locale.US, "%.1f", minOf(a, b))); alCambiar("IV_P6_MAYOR", String.format(Locale.US, "%.1f", maxOf(a, b))) }
        val extra = casa?.let { datosDeCasa(it, v, alCambiar) }.orEmpty()
        aviso = "Casa guardada." + if (extra.isNotEmpty()) " También se cargaron $extra." else ""
    }

    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Ubicar la casa", "Toque el techo de la casa", atras)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                Text("Tamaño:", fontSize = 13.sp)
                listOf(15, 25, 40, 80).forEach { m -> FilterChip(selected = lado == m, onClick = { lado = m }, label = { Text("$m m", fontSize = 13.sp) }, modifier = Modifier.weight(1f).heightIn(min = 40.dp)) }
            }
            FilterChip(selected = dibujando, onClick = { dibujando = !dibujando; mover = false; if (dibujando) { planta = emptyList(); casa = null } },
                label = { Text(if (dibujando) "✓ Dibujando el techo (toque las esquinas)" else "Dibujar el techo a mano") }, modifier = Modifier.heightIn(min = 40.dp))
            if (cargando) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (aviso.isNotEmpty()) Text(aviso, fontSize = 13.sp, color = AVISO)
            if (prueba) Text("MODO DE PRUEBA: se muestra un punto de la zona de estudio, no su ubicación. No se guarda ni se envía.", fontSize = 13.sp, color = AVISO)
            if (!prueba && (elegirCasa != null || alGps != null)) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (elegirCasa != null) OutlinedButton(onClick = elegirCasa, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text(if (v.lat == null) "Elegir en la foto aérea" else "Elegir otra casa") }
                if (alGps != null) OutlinedButton(onClick = alGps, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("Usar mi GPS") }
            }
            if (!prueba && recorte == null && !cargando && v.lat != null) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = { cargar() }, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("Reintentar") }
                OutlinedButton(onClick = { prueba = true }, modifier = Modifier.weight(1.4f).heightIn(min = 48.dp)) { Text("Ver un ejemplo de la zona") }
            }
            if (prueba) OutlinedButton(onClick = { prueba = false; recorte = null; planta = emptyList(); casa = null }, modifier = Modifier.fillMaxWidth()) { Text("Salir del modo de prueba") }
            recorte?.let { rc ->
                Box(Modifier.fillMaxWidth().aspectRatio(1f)) {
                    Image(rc.imagen.asImageBitmap(), "Ortofoto", Modifier.fillMaxSize(), contentScale = ContentScale.FillBounds)
                    Canvas(Modifier.fillMaxSize().clipToBounds().pointerInput(rc, dibujando, mover) {
                        detectTapGestures { o ->
                            val e = rc.ladoM / size.width; val q = P(o.x * e, o.y * e)
                            if (dibujando) planta = planta + q
                            else if (mover) {                                    // tocar cerca de un borde agrega un punto ahí
                                var mejor = -1; var dm = 30.0 * e
                                for (k in planta.indices) { val a = planta[k]; val b = planta[(k + 1) % planta.size]
                                    val vx = b.x - a.x; val vy = b.y - a.y; val t = if (vx == 0.0 && vy == 0.0) 0.0 else (((q.x - a.x) * vx + (q.y - a.y) * vy) / (vx * vx + vy * vy)).coerceIn(0.0, 1.0)
                                    val dd = Math.hypot(q.x - (a.x + t * vx), q.y - (a.y + t * vy)); if (dd < dm) { dm = dd; mejor = k } }
                                if (mejor >= 0) { planta = planta.toMutableList().also { it.add(mejor + 1, q) }; tomado = mejor + 1 }
                            }
                            else rc.casas.filter { GeometriaOrto.dentro(it.puntos, q) }.minByOrNull { GeometriaOrto.area(it.puntos) }?.let { casa = it; planta = it.puntos }
                        }
                    }.pointerInput(rc, mover) {
                        if (!mover) return@pointerInput
                        detectDragGestures(
                            onDragStart = { o -> val e = rc.ladoM / size.width
                                tomado = planta.indices.minByOrNull { Math.hypot(planta[it].x / e - o.x, planta[it].y / e - o.y) }
                                    ?.takeIf { Math.hypot(planta[it].x / e - o.x, planta[it].y / e - o.y) < 60 } ?: -1 },
                            onDrag = { ch, d -> if (tomado >= 0) { ch.consume(); val e = rc.ladoM / size.width
                                planta = planta.toMutableList().also { val p = it[tomado]; it[tomado] = P((p.x + d.x * e).coerceIn(0.0, rc.ladoM), (p.y + d.y * e).coerceIn(0.0, rc.ladoM)) } } })
                    }) {
                        val e = (size.width / rc.ladoM).toFloat()
                        fun camino(p: List<P>) = Path().apply {
                            p.forEachIndexed { i, q -> val x = q.x.toFloat() * e; val y = q.y.toFloat() * e; if (i == 0) moveTo(x, y) else lineTo(x, y) }
                            if (p.size > 2) close()
                        }
                        // casas para revisar (o dudosas): violeta punteado; las demás, blanco
                        rc.casas.forEach { c -> if ((c.revisar && mostrarRevisionHuellas) || c.incierto) drawPath(camino(c.puntos), AVISO, style = Stroke(3f, pathEffect = androidx.compose.ui.graphics.PathEffect.dashPathEffect(floatArrayOf(12f, 8f))))
                            else drawPath(camino(c.puntos), Color.White, style = Stroke(2f)) }
                        if (planta.isNotEmpty()) {
                            drawPath(camino(planta), Color(0x5500A2FF))
                            drawPath(camino(planta), Color(0xFF00A2FF), style = Stroke(5f))
                            if (dibujando || mover) planta.forEachIndexed { k, p -> val c = Offset(p.x.toFloat() * e, p.y.toFloat() * e)
                                drawCircle(if (k == tomado) Color(0xFFFFC857) else Color.White, if (mover) 16f else 9f, c); drawCircle(Color(0xFF00A2FF), if (mover) 16f else 9f, c, style = Stroke(3f)) }
                        }
                        // ubicación del GPS (error de 5 a 10 m)
                        drawCircle(RESALTE, 7f, Offset(size.width / 2, size.height / 2))
                        // LUPA: el dedo tapa el punto, así que se muestra ampliado en una esquina (como en otras apps de mapas)
                        if (mover && tomado in planta.indices) {
                            val p = planta[tomado]; val px = p.x.toFloat() * e; val py = p.y.toFloat() * e
                            val r = size.width * 0.17f; val zoomL = 3f
                            val c = Offset(if (px < size.width / 2) size.width - r - 12f else r + 12f, r + 12f)
                            val img = rc.imagen; val k = img.width / size.width          // píxeles de imagen por píxel de pantalla
                            val lado = (2 * r / zoomL * k).toInt()
                            val sx = (px * k - lado / 2).toInt().coerceIn(0, img.width - lado); val sy = (py * k - lado / 2).toInt().coerceIn(0, img.height - lado)
                            val circulo = Path().apply { addOval(androidx.compose.ui.geometry.Rect(c, r)) }
                            drawCircle(Color.White, r + 5f, c)
                            clipPath(circulo) {
                                drawImage(img.asImageBitmap(), srcOffset = androidx.compose.ui.unit.IntOffset(sx, sy), srcSize = androidx.compose.ui.unit.IntSize(lado, lado),
                                    dstOffset = androidx.compose.ui.unit.IntOffset((c.x - r).toInt(), (c.y - r).toInt()), dstSize = androidx.compose.ui.unit.IntSize((2 * r).toInt(), (2 * r).toInt()))
                                // el contorno y el punto dentro de la lupa
                                val f = zoomL; val ox = c.x - (sx / k) * f; val oy = c.y - (sy / k) * f
                                val contorno = Path().apply { planta.forEachIndexed { i, q -> val x = ox + q.x.toFloat() * e * f - (c.x - c.x); val y = oy + q.y.toFloat() * e * f; if (i == 0) moveTo(x - r, y - r) else lineTo(x - r, y - r) }; close() }
                                drawPath(contorno, Color(0xFF00A2FF), style = Stroke(4f))
                                drawCircle(Color(0xFFFFC857), 9f, Offset(ox + px * f - r, oy + py * f - r)); drawCircle(Color(0xFF00A2FF), 9f, Offset(ox + px * f - r, oy + py * f - r), style = Stroke(3f))
                            }
                            drawCircle(Color(0xFF17496E), r + 5f, c, style = Stroke(5f))
                        }
                    }
                }
                Text((if (v.respuestas["IV_UBIC_FUENTE"] == "ortofoto") "Punto rojo: el centro de la casa que eligió en el mapa. " else "Punto rojo: su GPS (puede errar 5–10 m). ") + "Contorno amarillo: dudoso. Fotos del vuelo: ${rc.fecha}.", fontSize = 11.sp, color = Color.Gray)
                if (planta.size > 2 && !dibujando) Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    FilterChip(selected = mover, onClick = { mover = !mover; tomado = -1 }, label = { Text(if (mover) "✓ Moviendo puntos" else "Corregir el contorno") }, modifier = Modifier.heightIn(min = 44.dp))
                    if (mover && tomado >= 0 && planta.size > 3) OutlinedButton(onClick = { planta = planta.filterIndexed { k, _ -> k != tomado }; tomado = -1 }) { Text("Quitar punto") }
                }
                if (mover) Text("Arrastre los puntos para ajustar el contorno al techo. Toque cerca de un borde para agregar un punto. Al terminar, toque «Esta es la casa».", fontSize = 12.sp, color = Color(0xFF44505C))
                if (dibujando) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { planta = planta.dropLast(1) }) { Text("Deshacer") }
                    Text("Toque las esquinas del techo en orden.", fontSize = 12.sp, modifier = Modifier.weight(1f))
                }
                if (planta.size > 2) Tarjeta {
                    val area = GeometriaOrto.area(planta); val lados = GeometriaOrto.rectangulo(planta)
                    Text("Techo: %.0f m² · perímetro %.0f m".format(area, GeometriaOrto.perimetro(planta)), fontWeight = FontWeight.Bold, fontSize = 17.sp)
                    lados?.let { Text("Lados del cuerpo: %.1f × %.1f m".format(it.first, it.second), fontSize = 13.sp) }
                    casa?.pisos?.let { Text("Pisos estimados por altura: $it", fontSize = 13.sp) }
                    casa?.takeIf { it.incierto }?.let { Text("Contorno dudoso: ${it.motivo}", fontSize = 13.sp, color = AVISO) }
                    casa?.let { c -> listOfNotNull(c.altura?.let { "altura del techo ≈ %.1f m".format(it) }, c.pendiente?.let { "pendiente %.0f %%".format(it) },
                        c.desnivel?.let { "desnivel %.1f m".format(it) }).takeIf { it.isNotEmpty() }?.let { Text("Del vuelo del dron: " + it.joinToString(" · "), fontSize = 13.sp) } }
                    casa?.takeIf { it.revisar && mostrarRevisionHuellas }?.let { Text("Contorno para revisar: ${it.motivoRevision.ifEmpty { "el modelo no está seguro" }}. Ajústelo moviendo los puntos.", fontSize = 13.sp, color = AVISO) }
                    casa?.fuente?.takeIf { it.isNotEmpty() && mostrarRevisionHuellas }?.let { Text("Contorno: $it", fontSize = 11.sp, color = Color(0xFF5C6B7A)) }
                    Button(onClick = { guardar(rc); mover = false; tomado = -1 }, modifier = Modifier.fillMaxWidth()) { Text("Esta es la casa") }
                    Text("Al confirmar, el área y los lados pasan solos a Datos del método.", fontSize = 12.sp, color = Color(0xFF5C6B7A))
                }
            }
            // el envío al mapa de calor es automático al abrir la ficha final (16-dic)
        }
        if (alListo != null) Surface(shadowElevation = 8.dp) {
            Button(onClick = alListo, modifier = Modifier.fillMaxWidth().padding(12.dp).heightIn(min = 52.dp)) { Text("Listo", fontSize = 16.sp, fontWeight = FontWeight.Bold) }
        }
    }
}
