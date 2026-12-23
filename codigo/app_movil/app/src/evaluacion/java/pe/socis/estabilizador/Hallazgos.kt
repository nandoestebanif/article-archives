package pe.socis.estabilizador

import android.graphics.BitmapFactory
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import pe.socis.estabilizador.GeometriaOrto.P
import kotlin.math.hypot

/** Ancho de grieta con referencias de bolsillo (no hace falta tarjeta de fisuras): texto → mm que se guarda. */
val ANCHOS_GRIETA = listOf(
    "Fina como un cabello (menos de 1 mm)" to "0.5",
    "Entra una tarjeta (1 a 2 mm)" to "1.5",
    "Entra una moneda de canto (2 a 3 mm)" to "2.5",
    "Entra la punta de un lápiz (más de 3 mm)" to "4",
)

/** Un hallazgo del modelo (grieta, mancha de humedad o zona de acero) con su contorno normalizado 0..1. */
class Hall(val id: String, val tipo: String, val forma: String, val elemento: String, val largoCm: Double?, val areaPct: Double?, val poli: List<P>) {
    val titulo get() = when (tipo) {
        "grieta" -> "Grieta $forma" + (if (elemento.isNotEmpty()) " · $elemento" else "") + (largoCm?.let { " · %.0f cm".format(java.util.Locale.US, it) } ?: "")
        "humedad" -> "Mancha de humedad" + (areaPct?.let { " · %.1f %% de la foto".format(java.util.Locale("es"), it) } ?: "")
        else -> "Posible acero a la vista"
    }
    val color get() = when (tipo) { "grieta" -> Color(0xFFE040FB); "humedad" -> Color(0xFF29B6F6); else -> Color(0xFFFFFFFF) }      // grieta fucsia: el rojo es solo «no cumple»
}

object Hallazgos {
    fun de(f: Foto): List<Hall> {
        val a = f.extra?.optJSONArray("hallazgos") ?: return emptyList()
        return (0 until a.length()).map { i ->
            val o = a.getJSONObject(i); val pts = o.getJSONArray("poligono")
            Hall(o.getString("id"), o.getString("tipo"), o.optString("forma"), o.optString("elemento"), o.optDouble("largo_cm").takeUnless { it.isNaN() },
                o.optDouble("area_pct").takeUnless { it.isNaN() }, (0 until pts.length()).map { k -> pts.getJSONArray(k).let { P(it.getDouble(0), it.getDouble(1)) } })
        }
    }
    fun decision(f: Foto, h: Hall) = f.extra?.optString("dec_" + h.id).orEmpty()          // ok | no | nose | vacío
    fun valor(f: Foto, h: Hall) = f.extra?.optString("val_" + h.id).orEmpty()
    fun decidir(f: Foto, h: Hall, dec: String, valor: String = "") { f.extra?.put("dec_" + h.id, dec)?.put("val_" + h.id, valor) }
    fun pendientes(v: Vivienda) = v.fotos.sumOf { f -> de(f).count { decision(f, it).isEmpty() } }
    fun total(v: Vivienda) = v.fotos.sumOf { de(it).size }

    /** P11 se marca solo: con lo que encontró el modelo (lo no decidido cuenta como presente) y, al decidir, con lo que confirmó el inspector.
     *  No pisa lo que el inspector escribió a mano: solo cambia una respuesta vacía o puesta antes por la app (_AUTO_). */
    fun aplicar(v: Vivienda, alCambiar0: (String, String) -> Unit) {
        val r = v.respuestas
        val alCambiar = { k: String, x: String -> val previo = r[k].orEmpty(); if (previo.isEmpty() || previo == r["_AUTO_$k"]) { alCambiar0(k, x); alCambiar0("_AUTO_$k", x) } }
        val todos = v.fotos.flatMap { f -> de(f).map { f to it } }
        val analizada = v.fotos.any { it.analizada && it.extra?.has("hallazgos") == true }
        if (analizada) {          // el modelo no encontró nada de un tipo: «No»
            if (todos.none { it.second.tipo == "humedad" }) alCambiar("IV_P11_HUM", "No")
            if (todos.none { it.second.tipo == "acero" }) alCambiar("IV_P11_ACE", "No")
            if (todos.none { it.second.tipo == "grieta" }) alCambiar("IV_P11_ANCHO", "0")
        }
        fun del(t: String) = todos.filter { it.second.tipo == t }
        val gr = del("grieta"); val hu = del("humedad"); val ac = del("acero")
        fun conf(l: List<Pair<Foto, Hall>>) = l.filter { decision(it.first, it.second) == "ok" }
        fun presentes(l: List<Pair<Foto, Hall>>) = l.filter { decision(it.first, it.second).let { d -> d == "ok" || d.isEmpty() } }   // confirmados o aún sin decidir
        fun todasDecididas(l: List<Pair<Foto, Hall>>) = l.all { decision(it.first, it.second).isNotEmpty() }
        if (gr.isNotEmpty()) {
            val c = conf(gr)
            val ancho = c.mapNotNull { valor(it.first, it.second).replace(',', '.').toDoubleOrNull() }.maxOrNull()
            if (ancho != null) alCambiar("IV_P11_ANCHO", if (ancho == ancho.toLong().toDouble()) ancho.toLong().toString() else ancho.toString())
            else if (c.isEmpty() && todasDecididas(gr)) alCambiar("IV_P11_ANCHO", "0")
            val p = presentes(gr)
            alCambiar("IV_P11_DIAG", if (p.any { it.second.forma in listOf("diagonal", "escalonada", "en X") }) "Sí" else "No")
            val tipos = p.map { when (it.second.forma) { "vertical" -> "Vertical"; "horizontal" -> "Horizontal"; "en X" -> "En X"; "diagonal", "escalonada" -> "Diagonal"; else -> "" } }.filter { it.isNotEmpty() }.distinct()
            alCambiar("IV_P11_TIPOS", tipos.ifEmpty { listOf("Ninguna") }.joinToString(", "))
        }
        if (hu.isNotEmpty()) {
            val c = conf(hu)
            if (c.any { valor(it.first, it.second) == "Con pérdida de material" }) alCambiar("IV_P11_HUM", "Con pérdida de material")
            else if (presentes(hu).isNotEmpty()) alCambiar("IV_P11_HUM", "Superficial")
            else alCambiar("IV_P11_HUM", "No")
        }
        if (ac.isNotEmpty()) {
            val c = conf(ac)
            if (c.any { valor(it.first, it.second) == "Con pérdida de sección" }) alCambiar("IV_P11_ACE", "Con pérdida de sección")
            else if (presentes(ac).isNotEmpty()) alCambiar("IV_P11_ACE", "Óxido superficial")
            else alCambiar("IV_P11_ACE", "No")
        }
    }
}

private fun distancia(poli: List<P>, q: P): Double {      // 0 si el punto cae dentro; si no, distancia al borde
    if (GeometriaOrto.dentro(poli, q)) return 0.0
    var d = 1e9
    for (i in poli.indices) {
        val a = poli[i]; val b = poli[(i + 1) % poli.size]; val vx = b.x - a.x; val vy = b.y - a.y
        val t = if (vx == 0.0 && vy == 0.0) 0.0 else (((q.x - a.x) * vx + (q.y - a.y) * vy) / (vx * vx + vy * vy)).coerceIn(0.0, 1.0)
        d = minOf(d, hypot(q.x - (a.x + t * vx), q.y - (a.y + t * vy)))
    }
    return d
}

/** Lista de hallazgos con su contorno sobre la foto: tocar uno lo selecciona; confirmar, «no es» o «no sé». */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaHallazgos(v: Vivienda, alCambiar: (String, String) -> Unit, guardar: () -> Unit, atras: () -> Unit) {
    val fotos = v.fotos.filter { Hallazgos.de(it).isNotEmpty() }
    var fotoId by remember { mutableStateOf(fotos.firstOrNull()?.id) }
    var version by remember { mutableStateOf(0) }            // fuerza redibujar tras una decisión
    var elegido by remember { mutableStateOf<String?>(null) }
    var midiendo by remember { mutableStateOf<String?>(null) }
    var ancho by remember { mutableStateOf("") }
    val foto = fotos.firstOrNull { it.id == fotoId }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Hallazgos de las fotos", if (Hallazgos.total(v) == 0) "sin hallazgos" else "${Hallazgos.pendientes(v)} sin decidir de ${Hallazgos.total(v)}", atras)
        if (foto == null) {
            Text("Todavía no hay hallazgos. Analice las fotos (paso 3). Si ya las analizó antes de esta versión del servidor, vuelva a analizarlas.", fontSize = 14.sp, modifier = Modifier.padding(16.dp))
            return@Column
        }
        val lista = remember(foto.id, version) { Hallazgos.de(foto) }
        val bmp = remember(foto.id) { foto.extra?.optString("base_archivo")?.takeIf { it.isNotEmpty() }?.let { runCatching { BitmapFactory.decodeFile(it) }.getOrNull() } }
        fun decidir(h: Hall, dec: String, valor: String = "") {
            Hallazgos.decidir(foto, h, dec, valor); guardar(); Hallazgos.aplicar(v, alCambiar); version++
        }
        Column(Modifier.fillMaxWidth().padding(start = 12.dp, end = 12.dp, top = 10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            if (fotos.size > 1) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                fotos.forEachIndexed { i, f -> FilterChip(selected = fotoId == f.id, onClick = { fotoId = f.id; elegido = null }, label = { Text("${i + 1}. ${f.toma.nombre}") }) }
            }
            if (bmp != null) {
                // tocar un daño (en la foto o en la lista) lo resalta en azul y acerca la vista; pellizcar para mirar de cerca
                FotoZoom(bmp, 330.dp, enfoque = lista.firstOrNull { it.id == elegido }?.let { cajaDe(it) }, alTocar = { o ->
                    val q = P(o.x.toDouble(), o.y.toDouble()); val tol = 0.04
                    elegido = lista.map { it to distancia(it.poli, q) }.filter { it.second <= tol }.minByOrNull { it.second }?.first?.id
                }) { e -> dibujarDanos(foto, lista, elegido, e) }
                Text("Toque un daño de la lista o de la foto: se marca en azul. Fucsia grieta · celeste humedad · blanco acero · negro confirmado · gris punteado descartado (tóquelo para volver a decidir).", fontSize = 12.sp, color = Color(0xFF5C6B7A))
            } else Text("Esta foto se analizó con una versión anterior y no guardó la imagen limpia. Vuelva a analizarla (paso 3).", fontSize = 13.sp, color = AVISO)
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            lista.forEach { h ->
                val dec = Hallazgos.decision(foto, h); val sel = elegido == h.id
                Tarjeta((if (sel) Modifier.border(3.dp, AZUL, androidx.compose.foundation.shape.RoundedCornerShape(16.dp)) else Modifier).clickable { elegido = h.id }) {
                    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Text("${h.id.uppercase()} · ${h.titulo}", fontWeight = FontWeight.Bold, fontSize = 14.sp, modifier = Modifier.weight(1f).pointerInput(h.id) { detectTapGestures { elegido = h.id } })
                        Text(when (dec) { "ok" -> "✓ confirmado" + Hallazgos.valor(foto, h).let { if (it.isNotEmpty()) " ($it" + (if (h.tipo == "grieta") " mm)" else ")") else "" }; "no" -> "descartado"; "nose" -> "no sé"; else -> "sin decidir" },
                            fontSize = 12.sp, color = when (dec) { "ok" -> HECHO; "" -> AVISO; else -> Color.Gray })
                    }
                    if (sel || dec.isEmpty()) {
                        if (midiendo == h.id) {
                            when (h.tipo) {
                                "grieta" -> {
                                    Text("¿Qué tan ancha es? Compare con lo que entra en la grieta:", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                                    ANCHOS_GRIETA.forEach { (texto, mm) ->
                                        OutlinedButton(onClick = { decidir(h, "ok", mm); midiendo = null; ancho = "" }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(texto) }
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                                        OutlinedTextField(ancho, { n -> if (Regex("^\\d{0,2}([.,]\\d?)?$").matches(n)) ancho = n }, label = { Text("o medido (mm)") },
                                            singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.weight(1f))
                                        Button(onClick = { decidir(h, "ok", ancho.replace(',', '.')); midiendo = null; ancho = "" }, enabled = ancho.isNotBlank(), modifier = Modifier.heightIn(min = 48.dp)) { Text("Guardar") }
                                    }
                                    OutlinedButton(onClick = { decidir(h, "ok"); midiendo = null; ancho = "" }) { Text("Confirmar sin ancho") }
                                }
                                "humedad" -> FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    listOf("Superficial", "Con pérdida de material").forEach { o -> Button(onClick = { decidir(h, "ok", o); midiendo = null }, modifier = Modifier.heightIn(min = 48.dp)) { Text(o) } }
                                }
                                else -> FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    listOf("Óxido superficial", "Con pérdida de sección").forEach { o -> Button(onClick = { decidir(h, "ok", o); midiendo = null }, modifier = Modifier.heightIn(min = 48.dp)) { Text(o) } }
                                }
                            }
                        } else Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Button(onClick = { midiendo = h.id; ancho = "" }, contentPadding = PaddingValues(horizontal = 12.dp), modifier = Modifier.heightIn(min = 48.dp)) { Text("Confirmar") }
                            OutlinedButton(onClick = { decidir(h, "no"); if (elegido == h.id) elegido = null }, contentPadding = PaddingValues(horizontal = 12.dp), modifier = Modifier.heightIn(min = 48.dp)) { Text("No es") }
                            OutlinedButton(onClick = { decidir(h, "nose") }, contentPadding = PaddingValues(horizontal = 12.dp), modifier = Modifier.heightIn(min = 48.dp)) { Text("No sé") }
                        }
                    }
                }
            }
            Text("Lo confirmado pasa solo al paso 5 (zona Daños).", fontSize = 12.sp, color = Color.Gray)
        }
    }
}
