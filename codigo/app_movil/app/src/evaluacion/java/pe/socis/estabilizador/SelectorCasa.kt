package pe.socis.estabilizador

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import pe.socis.estabilizador.GeometriaOrto.P

/** 17-dic: las casas «para revisar» (226 de 441) solo las ve el administrador; para los ingenieros sería ruido. Lo pone MainActivity. */
var mostrarRevisionHuellas by androidx.compose.runtime.mutableStateOf(false)

private class CasaZona(val puntos: List<P>, val lat: Double, val lon: Double, val area: Double?, val pisos: Int?, val incierta: Boolean, val numero: Int,
                       val revisar: Boolean = false, val motivoRevision: String = "")
private class CapaB(val titulo: String, val detalle: String, val color: Color, val polis: List<List<P>>)
private class Curva(val cota: String, val mayor: Boolean, val pts: List<P>)
private class CapasB(val geologia: List<CapaB>, val hidro: List<CapaB>, val area: List<List<P>>, val curvas: List<Curva>)
private class Zona(val imagen: android.graphics.Bitmap, val casas: List<CasaZona>, val fecha: String, val capas: CapasB, val x0: Double, val y0: Double, val mpx: Double)
/** Pedazo de ortofoto en alta resolución para lo que se ve al acercar (UTM de la esquina superior izquierda). */
private class Detalle(val imagen: android.graphics.Bitmap, val x0: Double, val y0: Double, val ladoM: Double)

/** Centro de la casa calculado en la app con su contorno dibujado (en píxeles de la zona) y el marco.
 *  El lat/lon que manda el servidor sale corrido hasta 110 m en muchas casas (centroide con coordenadas UTM enormes, 16-dic):
 *  aquí se usa el contorno, que sí está bien, y se convierte con el marco. */
private fun centroGeo(z: Zona, c: CasaZona): Pair<Double, Double>? {
    if (z.mpx.isNaN() || c.puntos.size < 3) return null
    val n = c.puntos.size; var a = 0.0; var cx = 0.0; var cy = 0.0
    for (k in 0 until n) { val p = c.puntos[k]; val q = c.puntos[(k + 1) % n]; val cr = p.x * q.y - q.x * p.y; a += cr; cx += (p.x + q.x) * cr; cy += (p.y + q.y) * cr }
    val (px, py) = if (Math.abs(a) > 1e-9) (cx / (3 * a)) to (cy / (3 * a)) else (c.puntos.sumOf { it.x } / n) to (c.puntos.sumOf { it.y } / n)
    return utmAGeo(z.x0 + px * z.mpx, z.y0 - py * z.mpx)
}

/** Las capas elegidas dibujadas sobre una imagen transparente del tamaño de la foto de la zona (una sola vez). */
private fun dibujarCapas(z: Zona, geo: Boolean, hidro: Boolean, curvas: Boolean, area: Boolean): android.graphics.Bitmap {
    val b = android.graphics.Bitmap.createBitmap(z.imagen.width, z.imagen.height, android.graphics.Bitmap.Config.ARGB_8888)
    val c = android.graphics.Canvas(b)
    fun ruta(p: List<P>, cerrar: Boolean) = android.graphics.Path().apply { p.forEachIndexed { i, q -> if (i == 0) moveTo(q.x.toFloat(), q.y.toFloat()) else lineTo(q.x.toFloat(), q.y.toFloat()) }; if (cerrar) close() }
    fun pintura(col: Int, relleno: Boolean, ancho: Float = 1f) = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply { color = col; style = if (relleno) android.graphics.Paint.Style.FILL else android.graphics.Paint.Style.STROKE; strokeWidth = ancho }
    fun argb(col: Color, a: Float) = android.graphics.Color.argb((a * 255).toInt(), (col.red * 255).toInt(), (col.green * 255).toInt(), (col.blue * 255).toInt())
    fun rellenar(l: List<CapaB>) = l.forEach { u -> u.polis.forEach { p -> val r = ruta(p, true); c.drawPath(r, pintura(argb(u.color, 0.35f), true)); c.drawPath(r, pintura(argb(u.color, 0.9f), false, 1.2f)) } }
    if (hidro) rellenar(z.capas.hidro)
    if (geo) rellenar(z.capas.geologia)
    if (curvas) z.capas.curvas.forEach { cu -> c.drawPath(ruta(cu.pts, false), pintura(argb(Color(0xFFB8860B), if (cu.mayor) 0.95f else 0.55f), false, if (cu.mayor) 1.6f else 0.7f)) }
    if (area) z.capas.area.forEach { p -> c.drawPath(ruta(p, true), pintura(argb(Color(0xFFD81B60), 1f), false, 2.2f).apply { pathEffect = android.graphics.DashPathEffect(floatArrayOf(9f, 6f), 0f) }) }
    return b
}

/** UTM 18 Sur (WGS84) → latitud y longitud. El servidor pide lat/lon para el recorte. */
private fun utmAGeo(x: Double, y: Double): Pair<Double, Double> {
    val a = 6378137.0; val f = 1 / 298.257223563; val e2 = f * (2 - f); val ep2 = e2 / (1 - e2); val k0 = 0.9996
    val xx = x - 500000.0; val m = (y - 10000000.0) / k0
    val mu = m / (a * (1 - e2 / 4 - 3 * e2 * e2 / 64 - 5 * e2 * e2 * e2 / 256))
    val e1 = (1 - Math.sqrt(1 - e2)) / (1 + Math.sqrt(1 - e2))
    val p1 = mu + (3 * e1 / 2 - 27 * Math.pow(e1, 3.0) / 32) * Math.sin(2 * mu) + (21 * e1 * e1 / 16 - 55 * Math.pow(e1, 4.0) / 32) * Math.sin(4 * mu) +
        (151 * Math.pow(e1, 3.0) / 96) * Math.sin(6 * mu) + (1097 * Math.pow(e1, 4.0) / 512) * Math.sin(8 * mu)
    val s = Math.sin(p1); val c = Math.cos(p1); val tn = Math.tan(p1)
    val n1 = a / Math.sqrt(1 - e2 * s * s); val t1 = tn * tn; val c1 = ep2 * c * c; val r1 = a * (1 - e2) / Math.pow(1 - e2 * s * s, 1.5); val d = xx / (n1 * k0)
    val lat = p1 - (n1 * tn / r1) * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * ep2) * Math.pow(d, 4.0) / 24 + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * ep2 - 3 * c1 * c1) * Math.pow(d, 6.0) / 720)
    val lon = (d - (1 + 2 * t1 + c1) * Math.pow(d, 3.0) / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * ep2 + 24 * t1 * t1) * Math.pow(d, 5.0) / 120) / c
    return Math.toDegrees(lat) to (-75.0 + Math.toDegrees(lon))
}

private fun pts(a: org.json.JSONArray) = (0 until a.length()).map { k -> a.getJSONArray(k).let { P(it.getDouble(0), it.getDouble(1)) } }
private fun colorDe(s: String) = runCatching { Color(android.graphics.Color.parseColor(s)) }.getOrDefault(Color.Gray)

private fun leerCapas(j: JSONObject?): CapasB {
    if (j == null) return CapasB(emptyList(), emptyList(), emptyList(), emptyList())
    fun unidades(k: String, titulo: (JSONObject) -> String, detalle: (JSONObject) -> String) = j.optJSONArray(k)?.let { a ->
        (0 until a.length()).map { i -> val o = a.getJSONObject(i); val ps = o.getJSONArray("poligonos")
            CapaB(titulo(o), detalle(o), colorDe(o.optString("color")), (0 until ps.length()).map { pts(ps.getJSONArray(it)) }) } } ?: emptyList()
    return CapasB(
        unidades("geologia", { it.optString("UNIDAD") }, { it.optString("LITOLOGIA") }),
        unidades("hidrogeologia", { it.optString("PERM_EST") }, { it.optString("LITO") }),
        j.optJSONArray("area")?.let { a -> (0 until a.length()).map { pts(a.getJSONArray(it)) } } ?: emptyList(),
        j.optJSONArray("curvas")?.let { a -> (0 until a.length()).map { i -> val o = a.getJSONObject(i); Curva(o.optString("cota"), o.optString("tipo") == "MAYOR", pts(o.getJSONArray("puntos"))) } } ?: emptyList())
}

private fun leerZona(j: JSONObject): Zona {
    val b = Base64.decode(j.getString("imagen"), Base64.DEFAULT)
    val ls = j.getJSONArray("casas")
    val casas = (0 until ls.length()).map { i ->
        val c = ls.getJSONObject(i); val pts = c.getJSONArray("puntos")
        CasaZona((0 until pts.length()).map { k -> pts.getJSONArray(k).let { P(it.getDouble(0), it.getDouble(1)) } },
            c.getDouble("lat"), c.getDouble("lon"), if (c.isNull("area_m2")) null else c.optDouble("area_m2"),
            if (c.isNull("pisos")) null else c.optInt("pisos"), c.optBoolean("incierto"), i + 1, c.optBoolean("revisar"), c.optString("motivo_revision"))
    }
    val mk = j.optJSONObject("marco")
    return Zona(BitmapFactory.decodeByteArray(b, 0, b.size), casas, j.optString("fecha"), leerCapas(j.optJSONObject("capas")),
        mk?.optDouble("x0") ?: Double.NaN, mk?.optDouble("y0") ?: Double.NaN, mk?.optDouble("m_px") ?: Double.NaN)
}

/** Elegir la casa tocándola en la foto aérea de toda la zona (sin GPS). Pellizcar para acercar, arrastrar para mover. */
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
fun PantallaSelectorCasa(servidor: String, alElegir: (Double, Double) -> Unit, atras: () -> Unit, alGps: (() -> Unit)? = null) {
    var zona by remember { mutableStateOf<Zona?>(null) }
    var error by remember { mutableStateOf("") }
    var cargando by remember { mutableStateOf(true) }
    var intento by remember { mutableStateOf(0) }
    var elegida by remember { mutableStateOf<CasaZona?>(null) }
    var zoom by remember { mutableStateOf(1f) }
    var desp by remember { mutableStateOf(Offset.Zero) }
    var verGeo by remember { mutableStateOf(false) }; var verHidro by remember { mutableStateOf(false) }
    var verCurvas by remember { mutableStateOf(false) }; var verArea by remember { mutableStateOf(true) }
    var detalle by remember { mutableStateOf<Detalle?>(null) }
    var lienzo by remember { mutableStateOf(IntSize.Zero) }
    var cargandoDetalle by remember { mutableStateOf(false) }
    // casa por centrar (en píxeles de la foto de la zona). Se vuelve a centrar cada vez que el mapa cambia de tamaño
    // (al elegir aparece el botón de abajo, al activar capas aparece su leyenda) hasta que el usuario lo mueva con el dedo.
    var centrarEn by remember { mutableStateOf<Offset?>(null) }
    LaunchedEffect(centrarEn, lienzo, zoom, zona) {
        val c = centrarEn ?: return@LaunchedEffect; val z = zona ?: return@LaunchedEffect
        if (lienzo == IntSize.Zero) return@LaunchedEffect
        val ancho = z.imagen.width.toFloat(); val alto = z.imagen.height.toFloat()
        val base = minOf(lienzo.width / ancho, lienzo.height / alto); val sn = base * zoom; val w = ancho * sn; val h = alto * sn
        desp = Offset((lienzo.width / 2f - c.x * sn).let { if (w <= lienzo.width) (lienzo.width - w) / 2 else it.coerceIn(lienzo.width - w, 0f) },
            (lienzo.height / 2f - c.y * sn).let { if (h <= lienzo.height) (lienzo.height - h) / 2 else it.coerceIn(lienzo.height - h, 0f) })
    }
    // capas (geología, hidrogeología, curvas, área) dibujadas UNA vez en una imagen del tamaño de la zona: antes se redibujaban
    // miles de líneas en cada movimiento y la pantalla se ponía lenta (el toque llegaba tarde y la casa no se centraba)
    val capasImg by produceState<android.graphics.Bitmap?>(null, zona, verGeo, verHidro, verCurvas, verArea) {
        val z = zona ?: return@produceState
        if (!(verGeo || verHidro || verCurvas || verArea)) { value = null; return@produceState }
        value = withContext(Dispatchers.Default) { runCatching { dibujarCapas(z, verGeo, verHidro, verCurvas, verArea) }.getOrNull() }
    }
    // al acercar (y quedarse quieto un momento) se pide la foto de esa parte en alta resolución
    LaunchedEffect(zona, zoom, desp, lienzo) {
        val z = zona ?: return@LaunchedEffect
        if (zoom < 2.5f || z.mpx.isNaN() || lienzo == IntSize.Zero) { detalle = null; return@LaunchedEffect }
        kotlinx.coroutines.delay(700)
        val ancho = z.imagen.width.toFloat(); val alto = z.imagen.height.toFloat()
        val base = minOf(lienzo.width / ancho, lienzo.height / alto); val s = base * zoom
        val cx = (lienzo.width / 2f - desp.x) / s; val cy = (lienzo.height / 2f - desp.y) / s
        val ladoM = (maxOf(lienzo.width, lienzo.height) / s * z.mpx).coerceIn(20.0, 120.0)
        val (la, lo) = utmAGeo(z.x0 + cx * z.mpx, z.y0 - cy * z.mpx)
        cargandoDetalle = true
        withContext(Dispatchers.IO) { runCatching {
            val j = Cliente.ortofoto(servidor, la, lo, ladoM.toInt()); val b = Base64.decode(j.getString("imagen"), Base64.DEFAULT)
            Detalle(BitmapFactory.decodeByteArray(b, 0, b.size), j.getDouble("x0"), j.getDouble("y0"), j.getDouble("lado_m"))
        } }.onSuccess { detalle = it }
        cargandoDetalle = false
    }

    LaunchedEffect(intento) {
        cargando = true; error = ""
        withContext(Dispatchers.IO) { runCatching { leerZona(Cliente.zona(servidor)) } }
            .onSuccess { zona = it }.onFailure { error = "No se pudo traer la foto aérea de la zona. " + Ayudas.mensaje(it) }
        cargando = false
    }

    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Ubicar la casa", "Con el GPS o tocándola en la foto aérea", atras)
        if (alGps != null) Column(Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 12.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Button(onClick = alGps, modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp)) { Icono(Iconos.gps, Color.White, 20.dp); Spacer(Modifier.width(8.dp)); Text("Usar mi GPS (estoy frente a la casa)") }
            Text("O toque la casa en la foto aérea de abajo.", fontSize = 12.sp, color = Color(0xFF5C6B7A))
        }
        if (cargando) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (error.isNotEmpty()) Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(error, fontSize = 13.sp, color = AVISO)
            Button(onClick = { intento++ }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text("Reintentar") }
        }
        zona?.let { z ->
            val ancho = z.imagen.width.toFloat(); val alto = z.imagen.height.toFloat()
            Text("Pellizque para acercar (al acercar, la foto se vuelve nítida) y arrastre para mover. Contorno amarillo: forma dudosa.", fontSize = 12.sp, color = Color.Gray, modifier = Modifier.padding(horizontal = 12.dp, vertical = 4.dp))
            if (z.capas.geologia.isNotEmpty() || z.capas.curvas.isNotEmpty()) androidx.compose.foundation.layout.FlowRow(Modifier.padding(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (z.capas.geologia.isNotEmpty()) FilterChip(verGeo, { verGeo = !verGeo }, { Text("Geología") }, modifier = Modifier.heightIn(min = 36.dp))
                if (z.capas.hidro.isNotEmpty()) FilterChip(verHidro, { verHidro = !verHidro }, { Text("Hidrogeología") }, modifier = Modifier.heightIn(min = 36.dp))
                if (z.capas.curvas.isNotEmpty()) FilterChip(verCurvas, { verCurvas = !verCurvas }, { Text("Curvas de nivel") }, modifier = Modifier.heightIn(min = 36.dp))
                if (z.capas.area.isNotEmpty()) FilterChip(verArea, { verArea = !verArea }, { Text("Área de estudio") }, modifier = Modifier.heightIn(min = 36.dp))
            }
            Box(Modifier.weight(1f).fillMaxWidth().background(Color(0xFFDDE3EA))) {
                Canvas(Modifier.fillMaxSize().onSizeChanged { lienzo = it }
                    .pointerInput(z) {
                        detectTransformGestures { centro, pan, factor, _ ->
                            val base = minOf(size.width / ancho, size.height / alto)
                            val nuevo = (zoom * factor).coerceIn(1f, 10f); val r = nuevo / zoom
                            var d = (desp - centro) * r + centro + pan
                            val w = ancho * base * nuevo; val h = alto * base * nuevo
                            d = Offset(if (w <= size.width) (size.width - w) / 2 else d.x.coerceIn(size.width - w, 0f), if (h <= size.height) (size.height - h) / 2 else d.y.coerceIn(size.height - h, 0f))
                            if (factor != 1f || pan.getDistance() > 2f) centrarEn = null       // el usuario mueve el mapa: ya no se re-centra
                            zoom = nuevo; desp = d
                        }
                    }
                    .pointerInput(z) {
                        detectTapGestures { o ->
                            val base = minOf(size.width / ancho, size.height / alto); val s = base * zoom
                            val ox = if (zoom == 1f) (size.width - ancho * base) / 2 else desp.x; val oy = if (zoom == 1f) (size.height - alto * base) / 2 else desp.y
                            val q = P(((o.x - ox) / s).toDouble(), ((o.y - oy) / s).toDouble())
                            val tol = 14.0 / s                                  // 14 px de pantalla: tocar al lado de una casa pequeña también vale
                            elegida = z.casas.filter { GeometriaOrto.dentro(it.puntos, q) }.minByOrNull { c -> c.area ?: 1e9 }
                                ?: z.casas.minByOrNull { c -> val m = c.puntos.fold(P(0.0, 0.0)) { a, p -> P(a.x + p.x / c.puntos.size, a.y + p.y / c.puntos.size) }; Math.hypot(m.x - q.x, m.y - q.y) }
                                    ?.takeIf { c -> val m = c.puntos.fold(P(0.0, 0.0)) { a, p -> P(a.x + p.x / c.puntos.size, a.y + p.y / c.puntos.size) }; Math.hypot(m.x - q.x, m.y - q.y) < tol }
                            // la casa elegida se acerca y queda al centro de la pantalla (16-dic)
                            elegida?.let { c ->
                                val mx = c.puntos.sumOf { it.x } / c.puntos.size; val my = c.puntos.sumOf { it.y } / c.puntos.size
                                zoom = maxOf(zoom, 4f); centrarEn = Offset(mx.toFloat(), my.toFloat())
                            }
                        }
                    }) {
                    val base = minOf(size.width / ancho, size.height / alto); val s = base * zoom
                    val ox = if (zoom == 1f) (size.width - ancho * base) / 2 else desp.x; val oy = if (zoom == 1f) (size.height - alto * base) / 2 else desp.y
                    clipRect {
                        drawImage(z.imagen.asImageBitmap(), dstOffset = IntOffset(ox.toInt(), oy.toInt()), dstSize = IntSize((ancho * s).toInt(), (alto * s).toInt()))
                        detalle?.takeIf { zoom >= 2.5f }?.let { d ->           // la parte acercada, nítida, encima de la foto de la zona
                            val l = ((d.x0 - z.x0) / z.mpx * s + ox).toFloat(); val tp = ((z.y0 - d.y0) / z.mpx * s + oy).toFloat(); val lado = (d.ladoM / z.mpx * s).toFloat()
                            drawImage(d.imagen.asImageBitmap(), dstOffset = IntOffset(l.toInt(), tp.toInt()), dstSize = IntSize(lado.toInt(), lado.toInt()))
                        }
                        capasImg?.let { drawImage(it.asImageBitmap(), dstOffset = IntOffset(ox.toInt(), oy.toInt()), dstSize = IntSize((ancho * s).toInt(), (alto * s).toInt())) }
                        fun camino(p: List<P>) = Path().apply { p.forEachIndexed { i, q -> val x = (q.x * s + ox).toFloat(); val y = (q.y * s + oy).toFloat(); if (i == 0) moveTo(x, y) else lineTo(x, y) }; close() }
                        z.casas.forEach { c -> if (c !== elegida) drawPath(camino(c.puntos), if (c.incierta || (c.revisar && mostrarRevisionHuellas)) AVISO else Color.White, style = Stroke(if (zoom > 2.5f) 3f else 1.5f)) }      // violeta: contorno para revisar
                        elegida?.let { drawPath(camino(it.puntos), Color(0x6600A2FF)); drawPath(camino(it.puntos), Color(0xFF00A2FF), style = Stroke(6f)) }
                    }
                }
                // aviso mientras llega la foto nítida de la parte acercada
                if (cargandoDetalle || (zoom >= 2.5f && detalle == null)) Row(Modifier.align(androidx.compose.ui.Alignment.TopCenter).padding(8.dp)
                    .background(Color.Black.copy(alpha = 0.6f), androidx.compose.foundation.shape.RoundedCornerShape(50)).padding(horizontal = 12.dp, vertical = 6.dp),
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    CircularProgressIndicator(Modifier.size(16.dp), color = Color.White, strokeWidth = 2.dp)
                    Spacer(Modifier.width(8.dp)); Text("Cargando foto nítida…", color = Color.White, fontSize = 12.sp)
                }
            }
            Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val c = elegida
                if (verGeo && z.capas.geologia.isNotEmpty()) androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    z.capas.geologia.forEach { u -> Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) { Box(Modifier.size(12.dp).background(u.color)); Text(" " + u.titulo, fontSize = 11.sp) } }
                }
                if (verHidro && z.capas.hidro.isNotEmpty()) androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    z.capas.hidro.forEach { u -> Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) { Box(Modifier.size(12.dp).background(u.color)); Text(" Permeabilidad: " + u.titulo, fontSize = 11.sp) } }
                }
                if (verCurvas && z.capas.curvas.isNotEmpty()) Text("Curvas de nivel cada 1 m (las gruesas, cada 5 m). Geología: INGEMMET 1:50 000.", fontSize = 11.sp, color = Color.Gray)
                if (c == null) Text("Toque una casa para elegirla. ${z.casas.size} casas detectadas por el modelo en la foto del vuelo (${z.fecha}).", fontSize = 13.sp)
                else {
                    val cx = c.puntos.sumOf { it.x } / c.puntos.size; val cy = c.puntos.sumOf { it.y } / c.puntos.size; val q = P(cx, cy)
                    z.capas.geologia.firstOrNull { u -> u.polis.any { GeometriaOrto.dentro(it, q) } }?.let { Text("Geología bajo la casa: ${it.titulo} · ${it.detalle}", fontSize = 12.sp, color = Color(0xFF44505C)) }
                    z.capas.hidro.firstOrNull { u -> u.polis.any { GeometriaOrto.dentro(it, q) } }?.let { Text("Hidrogeología: permeabilidad ${it.titulo.lowercase()}", fontSize = 12.sp, color = Color(0xFF44505C)) }
                    Text("Casa elegida" + (c.area?.let { ": techo de %.0f m²".format(it) } ?: "") + (c.pisos?.let { " · ~$it pisos" } ?: ""), fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    if (c.incierta || (c.revisar && mostrarRevisionHuellas)) Text("Revise el contorno en la pantalla siguiente: se puede corregir." + (if (mostrarRevisionHuellas && c.motivoRevision.isNotEmpty()) " (${c.motivoRevision})" else ""), fontSize = 12.sp, color = AVISO)
                    Button(onClick = { val (la, lo) = centroGeo(z, c) ?: (c.lat to c.lon); alElegir(la, lo) }, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text("Esta es la casa: ver de cerca") }
                }
            }
        }
    }
}
