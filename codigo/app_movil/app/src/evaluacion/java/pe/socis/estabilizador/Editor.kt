package pe.socis.estabilizador

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.net.Uri
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.exifinterface.media.ExifInterface
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.File
import java.util.zip.GZIPInputStream
import java.util.zip.GZIPOutputStream
import kotlin.math.roundToInt

/** Máscara de clases: un byte por píxel (0 fondo … 6 puerta, 255 no se ve). Archivo: ancho, alto y los bytes en gzip. */
class Mascara(val ancho: Int, val alto: Int, val px: ByteArray) {
    fun aBytes(): ByteArray {
        val salida = ByteArrayOutputStream()
        DataOutputStream(salida).apply { writeInt(ancho); writeInt(alto); flush() }
        GZIPOutputStream(salida).use { it.write(px) }
        return salida.toByteArray()
    }
    companion object {
        fun de(b: ByteArray): Mascara {
            val entrada = DataInputStream(ByteArrayInputStream(b))
            val w = entrada.readInt(); val h = entrada.readInt()
            val px = GZIPInputStream(entrada).readBytes()
            require(px.size == w * h) { "máscara dañada" }
            return Mascara(w, h, px)
        }
        fun prediccion(carpeta: File, idFoto: String) = File(carpeta, "mask_$idFoto.bin")
        fun correccion(carpeta: File, idFoto: String) = File(carpeta, "mask_${idFoto}_corregida.bin")
    }
}

private class Clase(val v: Int, val nombre: String, val color: Color)
private val CLASES = listOf(
    Clase(1, "Muro", Color(0xFFB0765A)), Clase(2, "Muro ligero", Color(0xFFE3C79E)),
    Clase(3, "Columna", Color(0xFFA03CC8)), Clase(4, "Viga / losa", Color(0xFF0097A7)),
    Clase(5, "Ventana", Color(0xFF90A4AE)), Clase(6, "Puerta", Color(0xFF3F51B5)),
    Clase(0, "Fondo", Color(0xFF8A8A8A)), Clase(255, "No se ve", Color(0xFFE020C0)),
)
private val TINTA = IntArray(256).also { t ->
    CLASES.filter { it.v != 0 }.forEach { c ->
        t[c.v] = android.graphics.Color.argb(120, (c.color.red * 255).toInt(), (c.color.green * 255).toInt(), (c.color.blue * 255).toInt())
    }
}

/** Foto derecha (según EXIF) y del mismo tamaño que la máscara. */
internal fun fotoDe(cr: ContentResolver, uri: String, w: Int, h: Int): Bitmap {
    val u = Uri.parse(uri)
    val orientacion = cr.openInputStream(u)!!.use { ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1) }
    val giro = when (orientacion) { ExifInterface.ORIENTATION_ROTATE_90 -> 90f; ExifInterface.ORIENTATION_ROTATE_180 -> 180f; ExifInterface.ORIENTATION_ROTATE_270 -> 270f; else -> 0f }
    val medidas = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    cr.openInputStream(u)!!.use { BitmapFactory.decodeStream(it, null, medidas) }
    var reduccion = 1
    while (maxOf(medidas.outWidth, medidas.outHeight) / (reduccion * 2) >= maxOf(w, h)) reduccion *= 2
    var b = cr.openInputStream(u)!!.use { BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = reduccion })!! }
    if (giro != 0f) b = Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { postRotate(giro) }, true)
    return Bitmap.createScaledBitmap(b, w, h, true)
}

/** La zona de una misma clase que toca el dedo (4 vecinos). */
private fun zonaConectada(px: ByteArray, w: Int, inicio: Int): IntArray {
    val clase = px[inicio]
    val visto = BooleanArray(px.size)
    val cola = IntArray(px.size)
    var fin = 0
    var i = 0
    fun meter(q: Int) { if (!visto[q] && px[q] == clase) { visto[q] = true; cola[fin++] = q } }
    meter(inicio)
    while (i < fin) {
        val p = cola[i++]
        val x = p % w
        if (x > 0) meter(p - 1)
        if (x < w - 1) meter(p + 1)
        if (p >= w) meter(p - w)
        if (p + w < px.size) meter(p + w)
    }
    return cola.copyOf(fin)
}

private fun rellenarPoligono(px: ByteArray, w: Int, h: Int, puntos: List<Offset>, clase: Int) {
    val b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    val camino = Path().apply { puntos.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; close() }
    android.graphics.Canvas(b).drawPath(camino, Paint().apply { isAntiAlias = false; color = android.graphics.Color.WHITE })
    val fila = IntArray(w)
    for (y in 0 until h) {
        b.getPixels(fila, 0, w, 0, y, w, 1)
        for (x in 0 until w) if (fila[x] != 0) px[y * w + x] = clase.toByte()
    }
    b.recycle()
}

@Composable
fun PantallaEditor(f: Foto, carpeta: File, alGuardar: (ByteArray) -> Unit, atras: () -> Unit) {
    val cr = LocalContext.current.contentResolver
    val alcance = rememberCoroutineScope()
    var masc by remember { mutableStateOf<Mascara?>(null) }
    var foto by remember { mutableStateOf<Bitmap?>(null) }
    var capa by remember { mutableStateOf<Bitmap?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var version by remember { mutableIntStateOf(0) }          // sube con cada cambio para redibujar
    var dibujando by remember { mutableStateOf(false) }
    var clase by remember { mutableIntStateOf(1) }
    var ver by remember { mutableStateOf(true) }
    var zona by remember { mutableStateOf<IntArray?>(null) }
    var puntos by remember { mutableStateOf(listOf<Offset>()) }
    val historia = remember { mutableStateListOf<ByteArray>() }
    var sinGuardar by remember { mutableStateOf(false) }
    var aviso by remember { mutableStateOf("") }
    var salir by remember { mutableStateOf(false) }
    var escala by remember { mutableFloatStateOf(0f) }
    var origen by remember { mutableStateOf(Offset.Zero) }
    var lienzo by remember { mutableStateOf(androidx.compose.ui.unit.IntSize.Zero) }
    var arrastre by remember { mutableIntStateOf(-1) }            // punto que se está moviendo con el dedo
    var dedo by remember { mutableStateOf<Offset?>(null) }          // dónde está el dedo (para la lupa)
    fun aImagen(p: Offset) = Offset((p.x - origen.x) / escala, (p.y - origen.y) / escala)
    fun puntoCerca(p: Offset): Int { if (!dibujando) return -1; val i = puntos.indices.minByOrNull { (puntos[it] * escala + origen - p).getDistance() } ?: return -1; return if ((puntos[i] * escala + origen - p).getDistance() < 70f) i else -1 }

    fun pintarCapa() {
        val m = masc ?: return
        val b = capa ?: return
        val colores = IntArray(m.px.size) { TINTA[m.px[it].toInt() and 255] }
        zona?.forEach { colores[it] = android.graphics.Color.argb(170, 255, 255, 255) }
        b.setPixels(colores, 0, m.ancho, 0, 0, m.ancho, m.alto)
        version++
    }
    fun ajustar() {
        val m = masc ?: return
        if (lienzo.width == 0) return
        escala = minOf(lienzo.width / m.ancho.toFloat(), lienzo.height / m.alto.toFloat())
        origen = Offset((lienzo.width - m.ancho * escala) / 2, (lienzo.height - m.alto * escala) / 2)
    }
    fun recordar() { val m = masc ?: return; historia.add(m.px.copyOf()); if (historia.size > 10) historia.removeAt(0) }

    LaunchedEffect(f.id) {
        runCatching {
            withContext(Dispatchers.Default) {
                val corr = Mascara.correccion(carpeta, f.id)
                val m = Mascara.de((if (corr.exists()) corr else Mascara.prediccion(carpeta, f.id)).readBytes())
                Triple(m, fotoDe(cr, f.uri, m.ancho, m.alto), Bitmap.createBitmap(m.ancho, m.alto, Bitmap.Config.ARGB_8888))
            }
        }.onSuccess { (m, im, c) -> masc = m; foto = im; capa = c; pintarCapa(); ajustar() }
            .onFailure { error = "No se pudo abrir la foto: ${it.message}" }
    }

    fun tocar(p: Offset) {
        val m = masc ?: return
        val x = ((p.x - origen.x) / escala).roundToInt()
        val y = ((p.y - origen.y) / escala).roundToInt()
        if (x !in 0 until m.ancho || y !in 0 until m.alto) return
        aviso = ""
        // 17-dic: un toque agrega un punto salvo que caiga ENCIMA de otro (antes bastaba estar a 70 px: en figuras chicas no se podía)
        if (dibujando) { if (puntos.none { (it * escala + origen - p).getDistance() < 18f }) puntos = puntos + Offset(x.toFloat(), y.toFloat()) }
        else { zona = zonaConectada(m.px, m.ancho, y * m.ancho + x); clase = m.px[y * m.ancho + x].toInt() and 255; pintarCapa() }
    }
    fun elegir(v: Int) {
        clase = v
        val m = masc ?: return
        val z = zona ?: return
        if (dibujando) return
        recordar(); z.forEach { m.px[it] = v.toByte() }; zona = null; sinGuardar = true; pintarCapa()
    }
    fun modo(d: Boolean) { dibujando = d; puntos = emptyList(); zona = null; if (d && clase == 0) clase = 1; pintarCapa() }

    Column(Modifier.fillMaxSize().background(Color(0xFF111111))) {
        Encabezado("Corregir el dibujo", f.toma.nombre, { if (sinGuardar) salir = true else atras() })
        Box(
            Modifier.weight(1f).fillMaxWidth().clipToBounds()
                .onSizeChanged { lienzo = it; ajustar() }
                .pointerInput(f.id) { detectTapGestures { tocar(it) } }
                .pointerInput(f.id) {
                    // si el dedo cae sobre un punto de la figura, se arrastra ese punto (con lupa); si no, mover / acercar la foto
                    awaitEachGesture {
                        val abajo = awaitFirstDown(requireUnconsumed = false)
                        val k = puntoCerca(abajo.position)
                        if (k >= 0) {
                            arrastre = k; dedo = abajo.position
                            drag(abajo.id) { c -> val m = masc; val q = aImagen(c.position)
                                if (m != null) puntos = puntos.toMutableList().also { it[k] = Offset(q.x.coerceIn(0f, m.ancho - 1f), q.y.coerceIn(0f, m.alto - 1f)) }
                                dedo = c.position; c.consume() }
                            arrastre = -1; dedo = null
                        } else {
                            do {
                                val ev = awaitPointerEvent()
                                val zoom = ev.calculateZoom(); val mover = ev.calculatePan(); val centro = ev.calculateCentroid(useCurrent = false)
                                if (zoom != 1f || mover != Offset.Zero) {
                                    val nueva = (escala * zoom).coerceIn(0.1f, 20f)
                                    if (centro != Offset.Unspecified) origen = centro - (centro - origen) * (nueva / escala) + mover
                                    escala = nueva
                                    ev.changes.forEach { if (it.positionChanged()) it.consume() }
                                }
                            } while (ev.changes.any { it.pressed })
                        }
                    }
                }
        ) {
            Canvas(Modifier.fillMaxSize()) {
                val im = foto ?: return@Canvas
                version                                              // leerlo hace que se redibuje
                drawIntoCanvas { c ->
                    val n = c.nativeCanvas
                    n.save(); n.translate(origen.x, origen.y); n.scale(escala, escala)
                    n.drawBitmap(im, 0f, 0f, null)
                    if (ver) capa?.let { n.drawBitmap(it, 0f, 0f, null) }
                    if (puntos.isNotEmpty()) {
                        val linea = Paint().apply { isAntiAlias = true; style = Paint.Style.STROKE; strokeWidth = 5f / escala; color = android.graphics.Color.WHITE }
                        val camino = Path().apply { puntos.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; if (puntos.size > 2) close() }
                        n.drawPath(camino, linea)
                        // puntos grandes, celestes y numerados: se ven y se pueden arrastrar
                        val borde = Paint().apply { isAntiAlias = true; color = android.graphics.Color.BLACK }
                        val relleno = Paint().apply { isAntiAlias = true; color = android.graphics.Color.rgb(0, 229, 255) }
                        val num = Paint().apply { isAntiAlias = true; color = android.graphics.Color.BLACK; textSize = 26f / escala; isFakeBoldText = true; textAlign = Paint.Align.CENTER }
                        puntos.forEachIndexed { i, it -> val r = (if (i == arrastre) 30f else 22f) / escala
                            n.drawCircle(it.x, it.y, r + 3f / escala, borde); n.drawCircle(it.x, it.y, r, relleno); n.drawText("${i + 1}", it.x, it.y + 9f / escala, num) }
                    }
                    n.restore()
                    // lupa: ×3 en la esquina contraria al dedo, para ver dónde cae el punto
                    val d = dedo
                    if (d != null) {
                        val rad = 150f; val cx = if (d.x < size.width / 2) size.width - rad - 16f else rad + 16f; val cy = rad + 16f
                        val q = aImagen(d); val z = escala * 3f
                        n.save()
                        n.clipPath(Path().apply { addCircle(cx, cy, rad, Path.Direction.CW) })
                        n.drawColor(android.graphics.Color.BLACK)
                        n.translate(cx - q.x * z, cy - q.y * z); n.scale(z, z)
                        n.drawBitmap(im, 0f, 0f, null); if (ver) capa?.let { n.drawBitmap(it, 0f, 0f, null) }
                        if (puntos.size > 1) n.drawPath(Path().apply { puntos.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) }; if (puntos.size > 2) close() },
                            Paint().apply { isAntiAlias = true; style = Paint.Style.STROKE; strokeWidth = 3f / z; color = android.graphics.Color.WHITE })
                        n.restore()
                        n.drawCircle(cx, cy, rad, Paint().apply { isAntiAlias = true; style = Paint.Style.STROKE; strokeWidth = 5f; color = android.graphics.Color.WHITE })
                        val cruz = Paint().apply { strokeWidth = 3f; color = android.graphics.Color.rgb(0, 229, 255) }
                        n.drawLine(cx - 24f, cy, cx + 24f, cy, cruz); n.drawLine(cx, cy - 24f, cx, cy + 24f, cruz)
                    }
                }
            }
            if (foto == null) Text(error ?: "Abriendo…", color = Color.White, modifier = Modifier.align(Alignment.Center).padding(16.dp))
        }

        Column(Modifier.fillMaxWidth().background(Color(0xFF1B1B1B)).padding(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
                aviso.ifEmpty {
                    if (dibujando) (if (puntos.size < 3) "Toque las esquinas de la figura (mínimo 3). Arrastre un punto celeste para moverlo." else "Arrastre los puntos para ajustar. Elija la clase y toque «Pintar figura».")
                    else (if (zona != null) "Zona marcada: toque la clase correcta." else "Toque una zona mal detectada. Con dos dedos: acercar.")
                }, color = Color.LightGray, fontSize = 13.sp
            )
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Opcion("Tocar zona", !dibujando, Modifier.weight(1f)) { modo(false) }
                Opcion("Dibujar", dibujando, Modifier.weight(1f)) { modo(true) }
                Opcion(if (ver) "Ocultar" else "Ver color", false, Modifier.weight(1f)) { ver = !ver }
                Opcion("Deshacer", false, Modifier.weight(1f), historia.isNotEmpty()) {
                    val m = masc ?: return@Opcion
                    historia.removeAt(historia.lastIndex).copyInto(m.px); zona = null; sinGuardar = true; pintarCapa()
                }
            }
            CLASES.chunked(4).forEach { fila ->
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    fila.forEach { c ->
                        val marcada = (dibujando || zona != null) && clase == c.v
                        Row(
                            Modifier.weight(1f).height(44.dp).background(Color(0xFF2B2B2B), RoundedCornerShape(10.dp))
                                .border(2.dp, if (marcada) Color.White else Color.Transparent, RoundedCornerShape(10.dp))
                                .pointerInput(c.v) { detectTapGestures { elegir(c.v) } },
                            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically
                        ) {
                            Box(Modifier.size(12.dp).background(c.color, RoundedCornerShape(3.dp)))
                            Spacer(Modifier.width(5.dp))
                            Text(c.nombre, color = Color.White, fontSize = 12.sp)
                        }
                    }
                }
            }
            if (dibujando && puntos.isNotEmpty()) Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Opcion("Borrar punto", false, Modifier.weight(1f)) { puntos = puntos.dropLast(1) }
                Opcion("Pintar figura", true, Modifier.weight(1f), puntos.size >= 3) {
                    val m = masc ?: return@Opcion
                    recordar(); rellenarPoligono(m.px, m.ancho, m.alto, puntos, clase); puntos = emptyList(); sinGuardar = true; pintarCapa()
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Button(
                    onClick = {
                        val m = masc ?: return@Button
                        alcance.launch {
                            val bytes = withContext(Dispatchers.Default) { m.aBytes() }
                            runCatching { Mascara.correccion(carpeta, f.id).writeBytes(bytes) }
                                .onSuccess { sinGuardar = false; aviso = "Dibujo guardado."; alGuardar(bytes) }
                                .onFailure { aviso = "No se pudo guardar: ${it.message}" }
                        }
                    },
                    enabled = masc != null, modifier = Modifier.weight(1f).height(48.dp)
                ) { Text("Guardar el dibujo") }
            }
        }
    }
    if (salir) AlertDialog(
        onDismissRequest = { salir = false },
        title = { Text("Hay cambios sin guardar") },
        confirmButton = { TextButton(onClick = { salir = false; atras() }) { Text("Salir sin guardar") } },
        dismissButton = { TextButton(onClick = { salir = false }) { Text("Seguir aquí") } },
    )
}

@Composable
private fun Opcion(texto: String, activa: Boolean, modifier: Modifier, habilitada: Boolean = true, alTocar: () -> Unit) {
    Button(
        onClick = alTocar, enabled = habilitada, modifier = modifier.height(44.dp), shape = RoundedCornerShape(10.dp),
        contentPadding = PaddingValues(horizontal = 4.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = if (activa) Color(0xFFF2F2F2) else Color(0xFF2B2B2B), contentColor = if (activa) Color(0xFF111111) else Color.White,
            disabledContainerColor = Color(0xFF222222), disabledContentColor = Color.Gray)
    ) { Text(texto, fontSize = 12.sp, maxLines = 1) }
}
