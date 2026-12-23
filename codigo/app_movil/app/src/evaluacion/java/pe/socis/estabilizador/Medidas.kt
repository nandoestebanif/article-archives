package pe.socis.estabilizador

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject

/** Foto con dibujos encima y zoom: pellizcar o doble toque para acercar, arrastrar para moverse.
 *  [enfoque] (0..1) acerca la vista a esa zona (p. ej. el daño elegido). [alTocar] recibe el punto tocado en 0..1. */
@Composable
fun FotoZoom(bmp: Bitmap, alto: Dp, enfoque: Rect? = null, alTocar: ((Offset) -> Unit)? = null,
             puntos: List<Offset> = emptyList(), alMoverPunto: ((Int, Offset) -> Unit)? = null, tocarAlInstante: Boolean = false,
             dibujar: DrawScope.(Float) -> Unit = {}) {
    var marco by remember { mutableStateOf(IntSize.Zero) }
    var s by remember(bmp) { mutableFloatStateOf(1f) }
    var t by remember(bmp) { mutableStateOf(Offset.Zero) }
    val ar = bmp.width.toFloat() / bmp.height
    // tamaño de la foto dentro del marco (ajustada)
    val (w, h) = if (marco.width == 0) 0f to 0f else if (marco.width / marco.height.toFloat() > ar) marco.height * ar to marco.height.toFloat() else marco.width.toFloat() to marco.width / ar
    // la foto no se sale del marco al acercar o mover (antes quedaba una franja vacía y «se iba para otro lado»)
    fun limitar(o: Offset, e: Float): Offset {
        val mx = maxOf(0f, (w * e - marco.width) / 2f); val my = maxOf(0f, (h * e - marco.height) / 2f)
        return Offset(o.x.coerceIn(-mx, mx), o.y.coerceIn(-my, my))
    }
    LaunchedEffect(enfoque, w) {
        val r = enfoque ?: run { s = 1f; t = Offset.Zero; return@LaunchedEffect }      // sin enfoque: la foto entera
        if (w == 0f) return@LaunchedEffect
        val ns = (0.45f / maxOf(r.width, r.height, 0.02f)).coerceIn(1.5f, 6f)
        s = ns; t = limitar(Offset(-(r.center.x - 0.5f) * w * ns, -(r.center.y - 0.5f) * h * ns), ns)
    }
    var dedo by remember { mutableStateOf<Offset?>(null) }          // dónde está el dedo al poner o mover un punto (para la lupa)
    val sRef = rememberUpdatedState(s); val tRef = rememberUpdatedState(t); val puntosRef = rememberUpdatedState(puntos)
    val alTocarRef = rememberUpdatedState(alTocar); val alMoverPuntoRef = rememberUpdatedState(alMoverPunto)
    fun aFoto(p: Offset): Offset {        // del marco a 0..1 de la foto
        val u = (p.x - marco.width / 2f - t.x) / s + w / 2f; val v = (p.y - marco.height / 2f - t.y) / s + h / 2f
        return Offset(u / w, v / h)
    }
    Box(Modifier.fillMaxWidth().heightIn(max = alto).aspectRatio(ar).clipToBounds().background(Color(0xFF1F2A33), RoundedCornerShape(10.dp))
        .onSizeChanged { marco = it }
        // 17-dic: un solo manejador de gestos. Pellizcar acerca JUSTO donde están los dedos (antes se iba hacia un lado);
        // un punto cercano al dedo se arrastra; con un dedo y sin zoom, la página se desplaza como siempre.
        .pointerInput(bmp, alTocar != null, alMoverPunto != null, tocarAlInstante) {
            var ultimoToque = 0L
            awaitEachGesture {
                val abajo = awaitFirstDown(requireUnconsumed = false)
                val centro = Offset(marco.width / 2f, marco.height / 2f)
                fun enPantalla(q: Offset) = centro + tRef.value + Offset((q.x * w - w / 2f) * sRef.value, (q.y * h - h / 2f) * sRef.value)
                val k = if (alMoverPunto != null) puntosRef.value.withIndex().filter { (enPantalla(it.value) - abajo.position).getDistance() < 56f }
                    .minByOrNull { (enPantalla(it.value) - abajo.position).getDistance() }?.index ?: -1 else -1
                if (k >= 0) {
                    abajo.consume(); dedo = abajo.position
                    drag(abajo.id) { c -> dedo = c.position; alMoverPuntoRef.value?.invoke(k, aFoto(c.position)); c.consume() }
                    dedo = null
                    return@awaitEachGesture
                }
                var movido = false; var varios = false; var ultima = abajo.position
                if (tocarAlInstante) dedo = abajo.position          // al marcar: lupa desde que se apoya el dedo
                do {
                    val ev = awaitPointerEvent()
                    if (ev.changes.size > 1) { varios = true; dedo = null }
                    ultima = ev.changes.first().position
                    if (tocarAlInstante && !varios) {        // un dedo al marcar: se desliza con la lupa y el punto cae donde se suelta
                        dedo = ultima; ev.changes.forEach { it.consume() }; continue
                    }
                    val zoom = ev.calculateZoom(); val mover = ev.calculatePan(); val c = ev.calculateCentroid(useCurrent = false)
                    if ((ev.changes.first().position - abajo.position).getDistance() > viewConfiguration.touchSlop) movido = true
                    if (varios || s > 1.01f) {
                        if (zoom != 1f || mover != Offset.Zero) {
                            val ns = (s * zoom).coerceIn(1f, 8f)
                            if (c != Offset.Unspecified) { val cc = c - centro; t = cc - (cc - t) * (ns / s) + mover } else t += mover
                            s = ns; if (s <= 1.01f) { s = 1f; t = Offset.Zero } else t = limitar(t, s)
                            ev.changes.forEach { if (it.positionChanged()) it.consume() }
                        }
                    }
                } while (ev.changes.any { it.pressed })
                dedo = null
                if (tocarAlInstante && !varios) { alTocarRef.value?.invoke(aFoto(ultima)); return@awaitEachGesture }
                if (!movido && !varios) {
                    val ahora = System.currentTimeMillis()
                    if (!tocarAlInstante && ahora - ultimoToque < 300) {          // doble toque: acercar o volver
                        if (s > 1.3f) { s = 1f; t = Offset.Zero } else { s = 3f; val cc = abajo.position - centro; t = limitar(cc - cc * 3f, 3f) }
                        ultimoToque = 0L
                    } else { ultimoToque = ahora; alTocarRef.value?.invoke(aFoto(abajo.position)) }
                }
            }
        },
        contentAlignment = Alignment.Center) {
        if (w > 0f) Box(Modifier.size(with(androidx.compose.ui.platform.LocalDensity.current) { w.toDp() }, with(androidx.compose.ui.platform.LocalDensity.current) { h.toDp() })
            .graphicsLayer { scaleX = s; scaleY = s; translationX = t.x; translationY = t.y }) {
            Image(bmp.asImageBitmap(), "Foto", Modifier.fillMaxSize(), contentScale = ContentScale.FillBounds)
            Canvas(Modifier.fillMaxSize()) { dibujar(s) }
        }
        // lupa ×3 en la esquina contraria al dedo (como en el editor): se ve justo dónde cae el punto
        dedo?.let { d ->
            Canvas(Modifier.fillMaxSize()) {
                val n = drawContext.canvas.nativeCanvas
                val rad = minOf(size.width, size.height) * 0.22f
                val cx = if (d.x < size.width / 2) size.width - rad - 12f else rad + 12f; val cy = rad + 12f
                val q = aFoto(d); val z = s * w / bmp.width * 3f
                n.save()
                n.clipPath(android.graphics.Path().apply { addCircle(cx, cy, rad, android.graphics.Path.Direction.CW) })
                n.drawColor(android.graphics.Color.BLACK)
                n.translate(cx - q.x * bmp.width * z, cy - q.y * bmp.height * z); n.scale(z, z)
                n.drawBitmap(bmp, 0f, 0f, null)
                val pinta = android.graphics.Paint().apply { isAntiAlias = true; style = android.graphics.Paint.Style.STROKE; strokeWidth = 2.5f / z; color = android.graphics.Color.rgb(0, 229, 255) }
                val ps = ordenarEsquinas(puntos).map { Offset(it.x * bmp.width, it.y * bmp.height) }
                if (ps.size > 1) n.drawPath(android.graphics.Path().apply { ps.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; if (ps.size > 2) close() }, pinta)
                n.restore()
                n.drawCircle(cx, cy, rad, android.graphics.Paint().apply { isAntiAlias = true; style = android.graphics.Paint.Style.STROKE; strokeWidth = 5f; color = android.graphics.Color.WHITE })
                val cruz = android.graphics.Paint().apply { strokeWidth = 3f; color = android.graphics.Color.rgb(0, 229, 255) }
                n.drawLine(cx - 22f, cy, cx + 22f, cy, cruz); n.drawLine(cx, cy - 22f, cx, cy + 22f, cruz)
            }
        }
    }
}

/** La foto limpia que guardó el análisis (sin colores del servidor). */
fun fotoBase(f: Foto): Bitmap? = f.extra?.optString("base_archivo")?.takeIf { it.isNotEmpty() }?.let { runCatching { BitmapFactory.decodeFile(it) }.getOrNull() }

/** Contorno del hallazgo en 0..1, como rectángulo (para acercar la vista). */
fun cajaDe(h: Hall): Rect? = if (h.poli.isEmpty()) null else Rect(h.poli.minOf { it.x }.toFloat(), h.poli.minOf { it.y }.toFloat(), h.poli.maxOf { it.x }.toFloat(), h.poli.maxOf { it.y }.toFloat())

/** Dibuja los daños; los descartados («No es») en gris punteado, para poder volver a verlos; el elegido, en azul y más grueso. */
fun DrawScope.dibujarDanos(foto: Foto, lista: List<Hall>, elegido: String?, escala: Float) {
    lista.forEach { h ->
        val dec = Hallazgos.decision(foto, h); if (h.poli.size < 2) return@forEach
        val path = Path().apply { h.poli.forEachIndexed { i, p -> val x = p.x.toFloat() * size.width; val y = p.y.toFloat() * size.height; if (i == 0) moveTo(x, y) else lineTo(x, y) }; close() }
        val sel = elegido == h.id
        if (dec == "no") {
            if (sel) drawPath(path, Color(0xFF1565C0).copy(alpha = 0.30f))
            drawPath(path, if (sel) Color(0xFF1565C0) else Color(0xFF9E9E9E), style = Stroke((if (sel) 7f else 3f) / escala,
                pathEffect = androidx.compose.ui.graphics.PathEffect.dashPathEffect(floatArrayOf(14f / escala, 10f / escala))))
            return@forEach
        }
        drawPath(path, (if (dec == "ok") Color(0xFF17222D) else h.color).copy(alpha = if (sel) 0.45f else 0.25f))
        drawPath(path, if (sel) Color(0xFF1565C0) else if (dec == "ok") Color(0xFF17222D) else h.color, style = Stroke((if (sel) 7f else 4f) / escala))
    }
}

/** Los daños de la foto, ya con lo que decidió el inspector. */
@Composable
fun FotoDanos(foto: Foto, version: Int = 0) {
    val bmp = remember(foto.id) { fotoBase(foto) }
    val lista = remember(foto.id, version) { Hallazgos.de(foto) }
    if (bmp == null) { ImagenArchivo(foto.capa, Modifier.fillMaxWidth().heightIn(max = 300.dp)); return }
    FotoZoom(bmp, 300.dp) { e -> dibujarDanos(foto, lista, null, e) }
    Text("Fucsia grieta · celeste humedad · blanco acero · negro confirmado · gris punteado descartado.", fontSize = 12.sp, color = Color(0xFF5C6B7A))
}

// ------------------------------------------------------------------ medidas sobre la foto (escala, columnas, muros)
/** Medidas que mandó el servidor, en 0..1 de la foto. Hace falta que el servidor mande ancho y alto (desde el 16-dic). */
class Medidas(val ancho: Double, val alto: Double, val fila: Double?, val marca: JSONObject?, val columnas: List<Triple<Double, Double, String>>, val muros: List<Triple<Double, Double, String>>) {
    companion object {
        fun de(f: Foto): Medidas? {
            val m = f.extra?.optJSONObject("medidas") ?: return null
            val w = m.optDouble("ancho"); val h = m.optDouble("alto"); if (w.isNaN() || h.isNaN() || w <= 0) return null
            fun lista(k: String) = m.optJSONArray(k)?.let { a -> (0 until a.length()).map { i -> a.getJSONObject(i).let { o ->
                val cm = o.optJSONArray("cm"); Triple(o.getDouble("x0") / w, o.getDouble("x1") / w, if (cm != null) "≈ %.0f cm".format((cm.getDouble(0) + cm.getDouble(1)) / 2) else "") } } }.orEmpty()
            return Medidas(w, h, m.optDouble("fila").takeUnless { it.isNaN() }?.div(h), m.optJSONObject("marca"), lista("columnas"), lista("muros"))
        }
    }
}

private fun DrawScope.texto(t: String, x: Float, y: Float, escala: Float, color: Int = android.graphics.Color.rgb(142, 36, 170)) {
    val p = android.graphics.Paint().apply { isAntiAlias = true; textSize = 34f / escala; this.color = color; isFakeBoldText = true }
    val ancho = p.measureText(t); val fondo = android.graphics.Paint().apply { this.color = android.graphics.Color.WHITE }
    val x0 = (x - ancho / 2).coerceIn(2f, size.width - ancho - 2f)
    drawContext.canvas.nativeCanvas.drawRect(x0 - 6 / escala, y - 34 / escala, x0 + ancho + 6 / escala, y + 8 / escala, fondo)
    drawContext.canvas.nativeCanvas.drawText(t, x0, y, p)
}

/** Etiqueta con fondo blanco sobre la foto (la usa también el asistente de elementos). */
fun DrawScope.etiquetaFoto(t: String, x: Float, y: Float, escala: Float, color: Int) = texto(t, x, y, escala, color)

/** Foto limpia con lo que midió el modelo: la marca (S1), cada columna numerada con su ancho (C2) o cada paño de muro (C3). */
@Composable
fun FotoMedidas(foto: Foto, codigo: String, alCorregirMarca: ((List<List<Offset>>) -> Unit)? = null): Boolean {
    val md = Medidas.de(foto) ?: return false          // sin remember: se relee si se corrigió la marca a mano
    val bmp = remember(foto.id) { fotoBase(foto) } ?: return false
    val marca = md.marca
    val enfoque = if (codigo == "S1" && marca != null) marca.optJSONArray("centro")?.let { c ->
        val lx = marca.optDouble("lado_px") / md.ancho; val ly = marca.optDouble("lado_px") / md.alto
        val cx = c.getDouble(0) / md.ancho; val cy = c.getDouble(1) / md.alto
        Rect((cx - lx * 2).toFloat(), (cy - ly * 2).toFloat(), (cx + lx * 2).toFloat(), (cy + ly * 2).toFloat()) } else null
    // 17-dic: corregir la marca a mano tocando las 4 esquinas del cuadro negro
    var marcando by remember(foto.id) { mutableStateOf(false) }
    val puntos = remember(foto.id) { mutableStateListOf<Offset>() }
    val hechas = remember(foto.id) { mutableStateListOf<List<Offset>>() }       // marcas ya marcadas en esta corrección (1.ª, 2.ª)
    fun terminar() { alCorregirMarca?.invoke(hechas.toList()); hechas.clear(); puntos.clear(); marcando = false }
    FotoZoom(bmp, 320.dp, if (marcando) null else enfoque, alTocar = if (marcando) { p -> if (puntos.size < 4) puntos.add(p) } else null,
        puntos = if (marcando) puntos.toList() else emptyList(), alMoverPunto = if (marcando && puntos.size == 4) { k, p -> if (k < puntos.size) puntos[k] = p } else null,      // mientras se ponen, cada toque es un punto nuevo
        tocarAlInstante = marcando) { e ->
        val rojo = Color(0xFF8E24AA); val y = ((md.fila ?: 0.6) * size.height).toFloat()      // columnas: morado (el rojo es solo «no cumple»)
        // marcas ya listas en esta corrección
        hechas.forEachIndexed { k, m ->
            val q = ordenarEsquinas(m).map { Offset(it.x * size.width, it.y * size.height) }
            drawPath(Path().apply { q.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; close() }, RESALTE, style = Stroke(5f / e))
            texto("marca ${k + 1}", q.map { it.x }.average().toFloat(), q.minOf { it.y } - 10 / e, e, android.graphics.Color.rgb(0, 131, 143))
        }
        // los puntos tocados y, con 4, el contorno de la marca (puede estar inclinada o vista en diagonal)
        val enCanvas = ordenarEsquinas(puntos).map { Offset(it.x * size.width, it.y * size.height) }
        if (puntos.size == 4) drawPath(Path().apply { enCanvas.forEachIndexed { i, q -> if (i == 0) moveTo(q.x, q.y) else lineTo(q.x, q.y) }; close() },
            RESALTE, style = Stroke(4f / e))
        puntos.forEachIndexed { k, p ->
            val c = Offset(p.x * size.width, p.y * size.height)
            drawCircle(Color.Black, 16f / e, c); drawCircle(RESALTE, 12f / e, c)
            texto("${k + 1}", c.x, c.y - 20 / e, e)
        }
        if (marcando) Unit else
        when (codigo) {
            "S1" -> marca?.optJSONArray("centro")?.let { c ->
                val cx = (c.getDouble(0) / md.ancho * size.width).toFloat(); val cy = (c.getDouble(1) / md.alto * size.height).toFloat()
                val lado = (marca.optDouble("lado_px") / md.ancho * size.width).toFloat()
                val esq = marca.optJSONArray("esquinas")?.takeIf { it.length() == 4 }
                marca.optJSONArray("marcas_manual")?.let { mm ->          // las marcas corregidas a mano (1 o 2)
                    for (j in 1 until mm.length()) { val a = mm.getJSONArray(j)
                        val q = (0 until a.length()).map { i -> a.getJSONArray(i).let { Offset((it.getDouble(0) / md.ancho * size.width).toFloat(), (it.getDouble(1) / md.alto * size.height).toFloat()) } }
                        drawPath(Path().apply { q.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; close() }, RESALTE, style = Stroke(5f / e))
                        texto("marca ${j + 1}", q.map { it.x }.average().toFloat(), q.minOf { it.y } - 10 / e, e) }
                }
                if (esq != null) {          // contorno real: la marca puede estar girada o vista de costado
                    val q = (0 until 4).map { i -> esq.getJSONArray(i).let { Offset((it.getDouble(0) / md.ancho * size.width).toFloat(), (it.getDouble(1) / md.alto * size.height).toFloat()) } }
                    drawPath(Path().apply { q.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; close() }, RESALTE, style = Stroke(5f / e))
                    texto("marca de 20 cm", cx, q.minOf { it.y } - 10 / e, e)
                } else {
                    drawRect(RESALTE, Offset(cx - lado / 2, cy - lado / 2), androidx.compose.ui.geometry.Size(lado, lado), style = Stroke(5f / e))
                    texto("marca de 20 cm", cx, cy - lado / 2 - 10 / e, e)
                }
            }
            "C2", "C3" -> {
                val l = if (codigo == "C2") md.columnas else md.muros
                drawLine(Color(0xFF0097A7), Offset(0f, y), Offset(size.width, y), 2f / e)
                l.forEachIndexed { i, (a, b, cm) ->
                    val x0 = (a * size.width).toFloat(); val x1 = (b * size.width).toFloat()
                    drawLine(rojo, Offset(x0, y), Offset(x1, y), 6f / e)
                    drawLine(rojo, Offset(x0, y - 18 / e), Offset(x0, y + 18 / e), 5f / e); drawLine(rojo, Offset(x1, y - 18 / e), Offset(x1, y + 18 / e), 5f / e)
                    texto("${i + 1}: $cm", (x0 + x1) / 2, y - (if (i % 2 == 0) 26 else 70) / e, e)
                }
            }
        }
    }
    when (codigo) {
        "S1" -> {
            Text(if (marcando) (if (puntos.size < 4) (if (hechas.isEmpty()) "" else "Marca 1 lista. Ahora la 2.ª marca, la del otro extremo de la pared: con las dos se corrige la perspectiva. ") +
                    "Ponga el dedo cerca de una esquina del cuadro NEGRO, deslícelo mirando la lupa y suéltelo justo en la esquina (${puntos.size} de 4). Para mover la foto use dos dedos."
                    else "Arrastre los puntos celestes hasta las esquinas exactas del cuadro negro (puede estar inclinada). Luego toque «Listo».")
                else if (marca != null) (if (marca.optBoolean("manual")) "Recuadro celeste: la marca que usted marcó. Columnas y paños se recalcularon con ella." else "Recuadro celeste: donde el modelo encontró la marca. Si no está sobre la marca, corríjala.") else "El modelo no encontró la marca en esta foto.",
                fontSize = 13.sp, color = if (marcando) AZUL else Color(0xFF44505C), fontWeight = if (marcando) FontWeight.SemiBold else FontWeight.Normal)
            if (marcando && puntos.size == 4) Button(onClick = { hechas.add(puntos.toList()); puntos.clear(); if (hechas.size >= 2) terminar() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) {
                Text(if (hechas.isEmpty()) "✓ Listo, marca 1" else "✓ Listo, marca 2: calcular") }
            if (marcando && hechas.size == 1 && puntos.isEmpty()) OutlinedButton(onClick = { terminar() }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Text("Terminar con 1 sola marca (menos exacto)") }
            if (marcando && puntos.isNotEmpty()) OutlinedButton(onClick = { puntos.clear() }, modifier = Modifier.fillMaxWidth()) { Text("Empezar de nuevo esta marca") }
            if (alCorregirMarca != null) OutlinedButton(onClick = { marcando = !marcando; puntos.clear(); hechas.clear() }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Text(if (marcando) "Cancelar" else if (marca != null) "Corregir la marca en la foto" else "Marcar la marca en la foto")
            }
        }
        "C2", "C3" -> {
            val l = if (codigo == "C2") md.columnas else md.muros
            Text((if (codigo == "C2") "Línea morada: el ancho de cada columna, medido a la altura de la línea celeste." else "Línea morada: el largo de cada paño de muro entre columnas.") , fontSize = 13.sp, color = Color(0xFF44505C))
            l.forEachIndexed { i, (_, _, cm) -> Text("${if (codigo == "C2") "Columna" else "Paño"} ${i + 1}: $cm", fontSize = 15.sp, fontWeight = FontWeight.SemiBold) }
        }
    }
    return true
}

/** Ordena 4 puntos alrededor de su centro (así se pueden tocar en cualquier orden y el contorno no se cruza). */
fun ordenarEsquinas(p: List<Offset>): List<Offset> {
    if (p.size < 3) return p
    val c = Offset(p.map { it.x }.average().toFloat(), p.map { it.y }.average().toFloat())
    return p.sortedBy { kotlin.math.atan2((it.y - c.y).toDouble(), (it.x - c.x).toDouble()) }
}

/** Marca corregida a mano (4 esquinas en 0..1 de la foto): escala nueva y columnas/paños recalculados con ella.
 *  Cambia las medidas guardadas de la foto y devuelve los valores nuevos de S1, C2 y C3 (null si no hay qué medir). */
fun aplicarMarcaManual(f: Foto, pts: List<Offset>): Triple<Valor, Valor?, Valor?>? {
    val m = f.extra?.optJSONObject("medidas") ?: return null
    val w = m.optDouble("ancho"); val h = m.optDouble("alto"); if (w.isNaN() || h.isNaN() || w <= 0) return null
    val q = pts.map { Offset((it.x * w).toFloat(), (it.y * h).toFloat()) }
    // las 4 esquinas pueden tocarse en cualquier orden: se ordenan alrededor del centro
    val c = Offset(q.map { it.x }.average().toFloat(), q.map { it.y }.average().toFloat())
    val o = ordenarEsquinas(q)
    val lados = (0 until 4).map { i -> (o[i] - o[(i + 1) % 4]).getDistance().toDouble() }
    val lado = lados.average(); if (lado < 5) return null
    val mmPx = 200.0 / lado
    m.put("marca", JSONObject().put("centro", org.json.JSONArray().put(c.x.toInt()).put(c.y.toInt())).put("lado_px", lado).put("mm_px", mmPx).put("manual", true)
        .put("esquinas", org.json.JSONArray().apply { o.forEach { put(org.json.JSONArray().put(it.x.toDouble()).put(it.y.toDouble())) } }))
    m.put("mm_px", mmPx)
    fun rango(px: Double) = org.json.JSONArray().put(Math.round(px * mmPx / 10 * 0.92 * 10) / 10.0).put(Math.round(px * mmPx / 10 * 1.08 * 10) / 10.0)
    fun recalcular(k: String): List<Pair<Double, Double>> {
        val a = m.optJSONArray(k) ?: return emptyList()
        return (0 until a.length()).map { i -> val e = a.getJSONObject(i); val r = rango(e.getDouble("x1") - e.getDouble("x0")); e.put("cm", r); r.getDouble(0) to r.getDouble(1) }
    }
    val cols = recalcular("columnas"); val mur = recalcular("muros")
    val s1 = Valor("marca de 20 cm corregida a mano: %.0f px → %.2f mm/px".format(lado, mmPx), "info", "La marca se marcó a mano en la foto.")
    val c2 = if (cols.isEmpty()) null else cols.map { (a, b) -> (a + b) / 2 }.min().let { peor ->
        Valor(cols.joinToString(" · ") { (a, b) -> "%.0f–%.0f".format(a, b) } + " cm", if (peor >= 18) "ok" else if (peor > 12) "revisar" else "problema",
            "Recalculado con la marca corregida a mano.") }
    val c3 = if (mur.isEmpty()) null else mur.map { (a, b) -> (a + b) / 2 }.max().let { L ->
        Valor(mur.joinToString(" · ") { (a, b) -> "%.2f–%.2f".format(a / 100, b / 100) } + " m", if (L <= 450) "ok" else if (L < 550) "revisar" else "problema",
            "Recalculado con la marca corregida a mano.") }
    return Triple(s1, c2, c3)
}

/** C2 y C3 a partir de las medidas guardadas de la foto (mismas reglas que el servidor: columnas cortadas fuera del
 *  veredicto, «medida dudosa» fuera de 12–60 cm, E.070 15 cm y 5 m). */
fun valoresC2C3(m: JSONObject, porque: String): Pair<Valor?, Valor?> {
    fun mid(o: JSONObject) = o.optDouble("cm_med").takeUnless { it.isNaN() } ?: o.optJSONArray("cm")?.let { (it.getDouble(0) + it.getDouble(1)) / 2 } ?: Double.NaN
    val cols = m.optJSONArray("columnas")?.let { a -> (0 until a.length()).map { a.getJSONObject(it).let { o -> mid(o) to o.optString("nota") } } }.orEmpty().filter { !it.first.isNaN() }
    val mur = m.optJSONArray("muros")?.let { a -> (0 until a.length()).map { mid(a.getJSONObject(it)) } }.orEmpty().filter { !it.isNaN() }
    val c2 = if (cols.isEmpty()) null else {
        val txt = cols.joinToString(" · ") { (cm, n) -> "≈ %.0f".format(cm) + if (n.isNotEmpty()) " ($n)" else "" } + " cm"
        val val_ = cols.filter { it.second.isEmpty() }.map { it.first }
        when {
            val_.isEmpty() -> Valor(txt, "revisar", "Solo hay columnas cortadas por el borde: mida una con wincha.")
            val_.any { it < 12 || it > 60 } -> Valor(txt, "revisar", "Medida dudosa: algún ancho salió fuera de lo posible (12 a 60 cm). Mida una columna con wincha.")
            else -> val_.min().let { p -> Valor(txt, if (p >= 18) "ok" else if (p > 12) "revisar" else "problema", porque) }
        }
    }
    val c3 = if (mur.isEmpty()) null else mur.max().let { L ->
        Valor(mur.joinToString(" · ") { "%.2f".format(it / 100) } + " m", if (L <= 450) "ok" else if (L < 550) "revisar" else "problema", porque) }
    return c2 to c3
}

/** 17-dic: marcas corregidas a mano (1 o 2, en 0..1 de la foto). Con conexión, el servidor mide con las dos (perspectiva);
 *  sin conexión, se usa la escala de la 1.ª. Cambia las medidas guardadas y devuelve S1, C2 y C3 nuevos. */
suspend fun corregirMarcas(f: Foto, marcas: List<List<Offset>>, servidor: String): Triple<Valor, Valor?, Valor?>? {
    if (marcas.isEmpty()) return null
    val m = f.extra?.optJSONObject("medidas") ?: return null
    val W = m.optDouble("ancho"); val H = m.optDouble("alto"); if (W.isNaN() || H.isNaN() || W <= 0) return null
    // marcas sin forma (puntos encimados o de menos de 4 px por lado) no se mandan: el servidor fallaría
    val pxTodas = marcas.map { mk -> ordenarEsquinas(mk).map { Offset((it.x * W).toFloat(), (it.y * H).toFloat()) } }
    val px = pxTodas.filter { q -> q.size == 4 && (0 until 4).all { (q[it] - q[(it + 1) % 4]).getDistance() >= 4f } }
    if (px.isEmpty()) return null
    val fila = m.optDouble("fila").takeUnless { it.isNaN() } ?: (H / 2)
    val cols = m.optJSONArray("columnas") ?: org.json.JSONArray()
    val cuerpo = JSONObject().put("marcas", org.json.JSONArray().apply { px.forEach { q -> put(org.json.JSONArray().apply { q.forEach { put(org.json.JSONArray().put(it.x.toDouble()).put(it.y.toDouble())) } }) } })
        .put("columnas", org.json.JSONArray().apply { for (k in 0 until cols.length()) cols.getJSONObject(k).let { o ->
            put(JSONObject().put("x0", o.getDouble("x0")).put("x1", o.getDouble("x1")).put("y", o.optDouble("y").takeUnless { it.isNaN() } ?: fila)) } })
    val r = runCatching { kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { Cliente.medir(servidor, cuerpo) } }.getOrNull()
    if (r == null || marcas.size == 1 && r.optJSONArray("columnas") == null) {
        // sin conexión: escala de la 1.ª marca, en el celular
        val (s1, c2, c3) = aplicarMarcaManual(f, marcas.first()) ?: return null
        return Triple(if (marcas.size > 1) s1.copy(porque = s1.porque + " Sin conexión: se usó solo la 1.ª marca; vuelva a corregir con internet para usar las dos.") else s1, c2, c3)
    }
    val rc = r.getJSONArray("columnas"); val rm = r.getJSONArray("muros")
    fun rango(cm: Double) = org.json.JSONArray().put(Math.round(cm * 0.92 * 10) / 10.0).put(Math.round(cm * 1.08 * 10) / 10.0)
    for (k in 0 until minOf(cols.length(), rc.length())) cols.getJSONObject(k).let { o -> val cm = rc.getJSONObject(k).optDouble("cm")
        if (cm.isNaN()) o.put("nota", "fuera de las marcas") else o.put("cm", rango(cm)).put("cm_med", cm) }
    m.put("muros", org.json.JSONArray().apply { for (k in 0 until rm.length()) rm.getJSONObject(k).let { o -> val cm = o.optDouble("cm"); if (cm.isNaN()) return@let
        put(JSONObject().put("x0", o.getDouble("x0")).put("x1", o.getDouble("x1")).put("px", o.getDouble("x1") - o.getDouble("x0")).put("cm", rango(cm)).put("cm_med", cm)) } })
    val q = px.first(); val lado = (0 until 4).map { (q[it] - q[(it + 1) % 4]).getDistance().toDouble() }.average()
    val c = Offset(q.map { it.x }.average().toFloat(), q.map { it.y }.average().toFloat())
    m.put("marca", JSONObject().put("centro", org.json.JSONArray().put(c.x.toInt()).put(c.y.toInt())).put("lado_px", lado).put("mm_px", 200.0 / lado).put("manual", true)
        .put("esquinas", org.json.JSONArray().apply { q.forEach { put(org.json.JSONArray().put(it.x.toDouble()).put(it.y.toDouble())) } })
        .put("marcas_manual", r.optJSONArray("marcas")))
    val modo = r.optString("modo")
    val s1 = Valor("${marcas.size} marca${if (marcas.size > 1) "s" else ""} de 20 cm marcada${if (marcas.size > 1) "s" else ""} a mano · $modo", "info", "Columnas y paños recalculados con las marcas que se marcaron en la foto.")
    val (c2, c3) = valoresC2C3(m, "Recalculado con las marcas corregidas a mano.")
    return Triple(s1, c2, c3)
}

/** Quita de las explicaciones del modelo lo que pide confirmar o habla de su precisión (pedido de campo, 16-dic). */
fun limpiarPorque(s: String): String = s.split(Regex("(?<=[.:])\\s+")).filterNot {
    Regex("(?i)confirm|acierta|orientativ|se le escapa|poco probado|lo revisa|las revisa|verificar|ingeniero").containsMatchIn(it)
}.joinToString(" ").trim().removeSuffix(":").trim()
