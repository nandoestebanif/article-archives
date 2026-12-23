package pe.socis.estabilizador

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.launch
import java.io.File

/** Fases del paso 5: se revisa una cosa a la vez, con la foto resaltando solo lo que se está revisando. */
private class Fase(val titulo: String, val codigos: List<String>)
private val FASES = listOf(
    Fase("Elementos", listOf("S1", "A6", "C1", "C2", "C3", "C4", "C5", "C6", "C7")),
    Fase("Irregularidades", listOf("D1", "D2", "D3", "D4", "D5")),
    Fase("Daños", listOf("F1", "F2", "F3")),
)

/** Qué clases de la máscara resaltar para cada dato (1 muro, 2 muro ligero, 3 columna, 4 viga/losa, 5 ventana, 6 puerta). */
private val RESALTA = mapOf(
    "C1" to setOf(3), "C2" to setOf(3), "C3" to setOf(3, 1), "C4" to setOf(1, 3, 4), "C5" to setOf(3, 4), "C6" to setOf(4), "C7" to setOf(4, 1),
    "A6" to setOf(4, 5), "D1" to setOf(1, 3, 6), "D2" to setOf(4, 1), "D3" to setOf(3), "D4" to setOf(3, 5), "D5" to setOf(1, 2, 4),
)
private val NOMBRE_CLASE = mapOf(1 to "muro", 2 to "muro ligero", 3 to "columnas", 4 to "vigas y losas", 5 to "ventanas", 6 to "puertas")
// 17-dic: sin verde, amarillo ni rojo (son del semáforo): muro marrón, muro ligero arena, columna morado, viga cian oscuro, ventana gris azulado, puerta índigo
val COLOR_CLASE = mapOf(1 to 0xFFB0765A.toInt(), 2 to 0xFFE3C79E.toInt(), 3 to 0xFFA03CC8.toInt(), 4 to 0xFF0097A7.toInt(), 5 to 0xFF90A4AE.toInt(), 6 to 0xFF3F51B5.toInt())

private fun mezclar(a: Int, b: Int, t: Float): Int {
    fun c(s: Int) = (((a shr s) and 255) * (1 - t) + ((b shr s) and 255) * t).toInt().coerceIn(0, 255)
    return (255 shl 24) or (c(16) shl 16) or (c(8) shl 8) or c(0)
}

/** La foto con solo las clases pedidas pintadas; lo demás, más oscuro. Si no hay máscara, la capa del servidor. */
@Composable
fun FotoResaltada(f: Foto, carpeta: File, clases: Set<Int>, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    val corr = Mascara.correccion(carpeta, f.id); val cambio = if (corr.exists()) corr.lastModified() else 0L     // al guardar una corrección, se vuelve a pintar
    var bmp by remember(f.id, clases, cambio) { mutableStateOf<Bitmap?>(null) }
    var fallo by remember(f.id, clases, cambio) { mutableStateOf(false) }
    LaunchedEffect(f.id, clases, cambio) {
        val r = withContext(Dispatchers.IO) {
            runCatching {
                val archivo = Mascara.correccion(carpeta, f.id).takeIf { it.exists() } ?: Mascara.prediccion(carpeta, f.id)
                val m = Mascara.de(archivo.readBytes())
                val base = fotoDe(ctx.contentResolver, f.uri, m.ancho, m.alto).copy(Bitmap.Config.ARGB_8888, true)
                if (clases.isNotEmpty()) {
                    val pix = IntArray(m.ancho * m.alto)
                    base.getPixels(pix, 0, m.ancho, 0, 0, m.ancho, m.alto)
                    for (i in pix.indices) {
                        val c = m.px[i].toInt() and 255
                        pix[i] = if (c in clases) mezclar(pix[i], COLOR_CLASE[c] ?: 0, 0.55f) else mezclar(pix[i], 0xFF000000.toInt(), 0.45f)
                    }
                    base.setPixels(pix, 0, m.ancho, 0, 0, m.ancho, m.alto)
                }
                base
            }.getOrNull()
        }
        bmp = r; fallo = r == null
    }
    when {
        bmp != null -> Image(bmp!!.asImageBitmap(), "Foto", modifier, contentScale = ContentScale.Fit)
        fallo -> ImagenArchivo(f.capa, modifier)
        else -> Box(modifier.heightIn(min = 160.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
    }
}

// ------------------------------------------------------------------ paso 4 (revisión)
/** Tablero de zonas (como en Datos del método): Elementos e Irregularidades se revisan una cosa a la vez con la foto resaltada;
 *  Daños muestra todo junto con la foto (grietas, humedad y acero). */
@Composable
fun PantallaRevision(v: Vivienda, alRevisar: (String, Revision?) -> Unit, atras: () -> Unit, carpeta: File, alEditar: (Foto) -> Unit, alHallazgos: (() -> Unit)? = null,
                     zona: Pair<Int, Int> = -1 to 0, alZona: (Pair<Int, Int>) -> Unit = {}, servidor: String = "") {
    val alcance = rememberCoroutineScope()
    val conModelo = { c: String -> Evaluar.delModelo(v, c) != null }
    val fases = FASES.map { fa -> fa to fa.codigos.filter(conModelo) }
    var fase by rememberSaveable(v.id) { mutableIntStateOf(zona.first) }          // -1 = tablero; se recuerda al ir a la foto de daños o al editor y volver
    var i by rememberSaveable(v.id) { mutableIntStateOf(zona.second) }
    var lista by rememberSaveable(v.id) { mutableStateOf(false) }          // true = ver Elementos dato por dato (como antes)
    LaunchedEffect(fase) { if (fase < 0) lista = false }
    LaunchedEffect(fase, i) { alZona(fase to i) }
    androidx.activity.compose.BackHandler(enabled = fase >= 0) { fase = -1 }
    val foto = v.fachada ?: v.fotos.firstOrNull { it.analizada }
    val scroll = rememberScrollState()
    LaunchedEffect(fase, i) { scroll.scrollTo(0) }
    fun falta(k: Int) = fases[k].second.count { v.revisiones[it] == null } + if (fases[k].first.titulo == "Daños") Hallazgos.pendientes(v) else 0
    Column(Modifier.fillMaxSize().background(FONDO)) {
        if (fase < 0) {
            Encabezado("Revisar lo que detectó el modelo", "${Evaluar.pendientesRevision(v)} por revisar", atras)
            Column(Modifier.weight(1f).verticalScroll(scroll).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (foto != null) Tarjeta { FotoResaltada(foto, carpeta, setOf(1, 2, 3, 4, 5, 6), Modifier.fillMaxWidth().heightIn(max = 260.dp)) }
                Ayuda("Revise cada zona: en cada una verá la foto con lo que el modelo marcó. Lo que salió bien se puede aceptar de una vez con el botón verde.")
                // 17-dic («es muy largo»): lo que el modelo dio sin problema se acepta de una vez; solo se revisa uno por uno lo dudoso
                val sinProblema = fases.filter { it.first.titulo != "Daños" }.flatMap { it.second }
                    .filter { c -> v.revisiones[c] == null && Evaluar.delModelo(v, c)?.estado.let { it == "ok" || it == "info" } }
                if (sinProblema.isNotEmpty()) Button(onClick = { sinProblema.forEach { c -> Evaluar.delModelo(v, c)?.let { alRevisar(c, Revision("confirmado", it)) } } },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp).objetivoGuia("aceptar_bien")) {
                    Text("✓ Aceptar los ${sinProblema.size} que salieron bien (puede cambiarlos después)")
                }
                fases.forEachIndexed { k, (fa, cs) ->
                    val f = falta(k)
                    var abierto by rememberSaveable(v.id, k) { mutableStateOf(f > 0) }     // lo pendiente se ve desplegado
                    Column(Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(16.dp))
                        .border(if (f == 0) 2.dp else 1.dp, if (f == 0) HECHO else Color(0xFFD0D6DE), RoundedCornerShape(16.dp))) {
                    val pasoApaso = fa.titulo == "Elementos" && foto != null          // 17-dic: Elementos se abre directo en el paso a paso
                    Row(Modifier.fillMaxWidth().clickable { if (pasoApaso) { fase = k; i = 0 } else abierto = !abierto }.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(42.dp).background(if (f == 0) HECHO else Color(0xFFE3F0FB), RoundedCornerShape(50)), contentAlignment = Alignment.Center) {
                            Icono(if (f == 0) Iconos.listo else Iconos.fase(fa.titulo), if (f == 0) Color.White else AZUL, 22.dp)
                        }
                        Column(Modifier.weight(1f).padding(start = 12.dp)) {
                            Text("${k + 1}. ${fa.titulo}", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = AZUL)
                            Text(if (cs.isEmpty() && f == 0) "Nada que revisar" else if (f == 0) "Todo revisado" else if (pasoApaso) "Revisar paso a paso (6 pasos)" else "$f por revisar", fontSize = 13.sp, color = if (f == 0) HECHO else Color(0xFF5C6B7A))
                        }
                        Text(if (pasoApaso) "›" else if (abierto) "▲" else "▼", fontSize = if (pasoApaso) 24.sp else 16.sp, color = Color(0xFF8A97A5))
                    }
                    // lista de lo que tiene la zona: tocar uno lleva directo a él
                    if (abierto && !pasoApaso) Column(Modifier.fillMaxWidth().padding(start = 14.dp, end = 14.dp, bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        cs.forEachIndexed { j, c ->
                            val rev = v.revisiones[c]
                            Row(Modifier.fillMaxWidth().background(if (rev == null) Color(0xFFF1ECF8) else Color(0xFFE8F0F8), RoundedCornerShape(10.dp))
                                .clickable { fase = k; i = j }.padding(horizontal = 10.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(if (rev == null) "●" else "✓", color = if (rev == null) AVISO else HECHO, fontWeight = FontWeight.Bold)
                                Text(Catalogo.porCodigo[c]?.nombre ?: c, fontSize = 14.sp, modifier = Modifier.weight(1f).padding(start = 8.dp))
                                Text(if (rev == null) "revisar ›" else "listo", fontSize = 12.sp, color = if (rev == null) AVISO else HECHO)
                            }
                        }
                        if (fa.titulo == "Daños" && Hallazgos.total(v) > 0) Row(Modifier.fillMaxWidth().background(Color(0xFFE3F0FB), RoundedCornerShape(10.dp))
                            .clickable { fase = k; i = 0 }.padding(horizontal = 10.dp, vertical = 10.dp)) {
                            Text("En la foto: ${Hallazgos.total(v)} daño(s), ${Hallazgos.pendientes(v)} sin decidir ›", fontSize = 14.sp, color = AZUL)
                        }
                        if (cs.isEmpty() && !(fa.titulo == "Daños" && Hallazgos.total(v) > 0)) Text("Nada que revisar en esta zona.", fontSize = 13.sp, color = Color.Gray)
                    }
                    }
                }
            }
            return@Column          // abajo queda la barra de pasos (Anterior / Siguiente), sin otro «Listo»
        }
        val (faseActual, codigos) = fases[fase]
        // 17-dic: Elementos se revisa paso a paso (pisos, columnas, vigas) y la app calcula lo de la norma
        if (faseActual.titulo == "Elementos" && !lista && foto != null) {
            AsistenteElementos(v, foto, carpeta, alRevisar, alTerminar = { fase = -1 }, alVerLista = { lista = true; i = 0 }, alEditar = alEditar, servidor = servidor)
            return@Column
        }
        Encabezado("${fase + 1}. ${faseActual.titulo}", if (faseActual.titulo == "Daños") "Grietas, humedad y acero" else "${(i + 1).coerceAtMost(codigos.size)} de ${codigos.size}", atras = { fase = -1 })
        fun siguiente() { if (i < codigos.size - 1) i++ else fase = -1 }
        Column(Modifier.weight(1f).verticalScroll(scroll).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (faseActual.titulo == "Daños") {
                // los tres juntos, con la foto donde el modelo pintó grietas (rojo), humedad (celeste) y acero
                if (foto != null) Tarjeta { FotoDanos(foto) }
                val pend = Hallazgos.pendientes(v)
                if (alHallazgos != null && Hallazgos.total(v) > 0) Button(onClick = alHallazgos, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                    colors = if (pend == 0) ButtonDefaults.outlinedButtonColors() else ButtonDefaults.buttonColors()) {
                    Text(if (pend > 0) "Decidir cada daño en la foto ($pend sin decidir)" else "Ver o cambiar los daños en la foto")
                }
                if (codigos.isEmpty()) Text("El modelo no dejó datos de daños para revisar.", fontSize = 14.sp, color = Color.Gray)
                codigos.forEach { c -> val tipo = TIPO_DANO[c]; if (tipo != null && v.fotos.any { f -> Hallazgos.de(f).any { it.tipo == tipo } }) ItemDano(v, c, tipo, alRevisar) else ItemRevision(v, c, alRevisar) {} }
            } else if (codigos.isEmpty()) {
                Text("En esta zona el modelo no dejó nada para revisar.", fontSize = 14.sp, color = Color.Gray)
            } else {
                val codigo = codigos[i.coerceIn(0, codigos.size - 1)]
                val clases = RESALTA[codigo].orEmpty()
                if (foto != null) Tarjeta {
                    // escala, columnas y muros: la foto con lo medido dibujado y numerado; lo demás, la máscara resaltada
                    val conMedidas = codigo in setOf("S1", "C2", "C3") && FotoMedidas(foto, codigo, alCorregirMarca = if (codigo != "S1") null else { ms ->
                        alcance.launch { corregirMarcas(foto, ms, servidor)?.let { (s1, c2, c3) ->
                            alRevisar("S1", Revision("corregido", s1))
                            c2?.let { alRevisar("C2", Revision("corregido", it)) }; c3?.let { alRevisar("C3", Revision("corregido", it)) }
                        } }
                    })
                    if (!conMedidas) FotoResaltada(foto, carpeta, clases, Modifier.fillMaxWidth().heightIn(max = 300.dp))
                    // leyenda: qué color es cada cosa que se está revisando
                    if (conMedidas || codigo == "S1") Unit
                    else if (clases.isEmpty()) Text("Foto completa", fontSize = 12.sp, color = Color(0xFF44505C), textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
                    else Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterHorizontally), verticalAlignment = Alignment.CenterVertically) {
                        Text("Se marca:", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                        clases.forEach { c -> Row(verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(14.dp).background(Color(COLOR_CLASE[c] ?: 0), RoundedCornerShape(3.dp)))
                            Text(" " + (NOMBRE_CLASE[c] ?: ""), fontSize = 13.sp) } }
                    }
                    if (codigo != "S1" && Mascara.prediccion(carpeta, foto.id).exists()) OutlinedButton(onClick = { alEditar(foto) }, modifier = Modifier.fillMaxWidth()) {
                        Text("Si el modelo marcó mal, corregir el dibujo" + if (Mascara.correccion(carpeta, foto.id).exists()) " ✓" else "")
                    }
                }
                key(codigo) { ItemRevision(v, codigo, alRevisar) { siguiente() } }
            }
        }
        Surface(shadowElevation = 6.dp) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { fase = -1 }, modifier = Modifier.weight(1f)) { Text("‹ Zonas") }
                if (faseActual.titulo != "Daños" && i < codigos.size - 1) Button(onClick = { i++ }, modifier = Modifier.weight(1.4f)) { Text("Siguiente ›") }
                else Button(onClick = { fase = -1 }, modifier = Modifier.weight(1.4f)) { Text("Listo") }
            }
        }
    }
}

/** Un dato del modelo con sus botones: Correcto / Corregir / No se ve. */
@Composable
private fun ItemRevision(v: Vivienda, codigo: String, alRevisar: (String, Revision?) -> Unit, siguiente: () -> Unit) {
    val item = Catalogo.porCodigo[codigo] ?: return
    val m = Evaluar.delModelo(v, codigo) ?: return
    val rev = v.revisiones[codigo]
    var editando by remember(codigo) { mutableStateOf(false) }
    Tarjeta {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(item.nombre, fontWeight = FontWeight.Bold, fontSize = 17.sp, modifier = Modifier.weight(1f))
            if (rev != null) Etiqueta(if (rev.decision == "confirmado") "ok" else "info",
                when (rev.decision) { "confirmado" -> "✓ confirmado"; "no_se_ve" -> "no se ve"; else -> "corregido" })
            else Etiqueta("nd", "sin revisar")
        }
        AYUDA_REVISION[codigo]?.let { Text(it, fontSize = 14.sp, color = Color(0xFF44505C)) }
        if (codigo.startsWith("D")) EsquemaPregunta(codigo)            // dibujo de qué se busca (irregularidades)
        if (item.norma.isNotEmpty()) Text(item.norma, fontSize = 11.sp, color = Color.Gray)
        Text("El modelo dice:", fontSize = 12.sp, color = Color.Gray)
        Text(m.valor, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
        Etiqueta(m.estado, Estados.etiqueta(codigo, m.estado))
        limpiarPorque(m.porque).takeIf { it.isNotEmpty() }?.let { Text(it, fontSize = 13.sp, color = Color(0xFF5C6B7A)) }
        if (rev != null && rev.decision != "confirmado") Text("Usted puso: ${rev.valor.valor} · ${Estados.etiqueta(codigo, rev.valor.estado)}", fontSize = 14.sp, color = AZUL)
        if (editando) Corregir(codigo, m, alGuardar = { r -> alRevisar(codigo, r); editando = false; siguiente() }, alCancelar = { editando = false })
        else Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (m.estado != "nd") Button(onClick = { alRevisar(codigo, Revision("confirmado", m)); siguiente() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text(if (rev?.decision == "confirmado") "✓ Correcto" else "Correcto", fontSize = 16.sp) }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { editando = true }, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("Corregir") }
                OutlinedButton(onClick = { alRevisar(codigo, Revision("no_se_ve", Valor("no determinable", "nd", "El inspector indica que no se ve en la foto."))); siguiente() },
                    modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("No se ve", textAlign = TextAlign.Center) }
            }
            if (rev != null) OutlinedButton(onClick = { alRevisar(codigo, null) }) { Text("Quitar mi respuesta") }
        }
    }
}

/** Explicaciones cortas de lo que el modelo calcula (lo que más confunde). */
private val AYUDA_REVISION = mapOf(
    "S1" to "Cuántos centímetros mide cada punto de la foto. Sale de la marca impresa de 20 cm pegada en el muro: con eso se miden el ancho de columnas, la separación entre columnas y el peralte de vigas.",
    "A6" to "Pisos que cuenta el modelo por las vigas y filas de ventanas. Compárelo con lo que usted ve.",
    "C1" to "Cuántas columnas (morado) ve el modelo en la fachada.",
    "C2" to "El ancho de cada columna. La norma pide al menos 15 cm.",
    "C3" to "El largo de muro entre dos columnas. Si es muy largo, el muro queda sin confinar.",
    "C4" to "Un muro confinado tiene columna a cada lado y viga arriba. Mire si cada paño de ladrillo está encerrado así.",
    "C5" to "Las columnas deben llegar hasta la viga de arriba, sin cortarse a media altura.",
    "C6" to "El alto de la viga (naranja). Solo es una referencia.",
    "C7" to "La altura libre entre el piso y la viga de cada nivel.",
    "D1" to "Piso blando: el 1.er piso casi sin muros (cochera, tienda con cortina) y los pisos de arriba con muros. Ese piso es el que falla.",
    "D2" to "Volado: el piso de arriba sale más allá de las columnas del 1.er piso.",
    "D3" to "Discontinuidad: una columna de arriba no sigue la misma línea que la de abajo.",
    "D4" to "Columna corta: un muro bajo o una ventana alta deja libre solo un pedazo de la columna.",
    "D5" to "Parapeto: muro alto en la azotea sin columnas ni viga; se cae con el sismo.",
)

private val TIPO_DANO = mapOf("F1" to "grieta", "F2" to "humedad", "F3" to "acero")

/** Daños: el resumen sale de lo que el inspector decidió en la foto (no del texto del modelo) y se guarda solo cuando ya decidió todo. */
@Composable
private fun ItemDano(v: Vivienda, codigo: String, tipo: String, alRevisar: (String, Revision?) -> Unit) {
    val item = Catalogo.porCodigo[codigo] ?: return
    val pares = v.fotos.flatMap { f -> Hallazgos.de(f).filter { it.tipo == tipo }.map { f to it } }
    val dec = pares.map { (f, h) -> Hallazgos.decision(f, h) }
    val ok = pares.filter { (f, h) -> Hallazgos.decision(f, h) == "ok" }
    val no = dec.count { it == "no" }; val nose = dec.count { it == "nose" }; val pend = dec.count { it.isEmpty() }
    val nombre = mapOf("grieta" to "grieta(s)", "humedad" to "mancha(s) de humedad", "acero" to "zona(s) con acero")[tipo]
    val detalle = ok.mapNotNull { (f, h) -> Hallazgos.valor(f, h).takeIf { it.isNotEmpty() }?.let { if (tipo == "grieta") "$it mm" else it } }
    val grave = when (tipo) { "grieta" -> detalle.any { (it.removeSuffix(" mm").toDoubleOrNull() ?: 0.0) >= 1.0 }; "humedad" -> detalle.any { it.startsWith("Con pérdida") }; else -> detalle.any { it.startsWith("Con pérdida") } }
    val resumen = if (ok.isEmpty()) "No hay ($no descartada(s))" else "${ok.size} $nombre" + (if (detalle.isNotEmpty()) ": " + detalle.joinToString(", ") else "")
    val estado = if (ok.isEmpty()) "ok" else if (grave) "problema" else "revisar"
    // ya decidido todo: queda guardado como revisado, con lo que puso el inspector
    LaunchedEffect(pend, resumen) { if (pend == 0 && v.revisiones[codigo]?.valor?.valor != resumen) alRevisar(codigo, Revision("corregido", Valor(resumen, estado, "Según lo decidido en la foto."))) }
    Tarjeta {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(item.nombre, fontWeight = FontWeight.Bold, fontSize = 17.sp, modifier = Modifier.weight(1f))
            Etiqueta(if (pend > 0) "nd" else "ok", if (pend > 0) "$pend sin decidir" else "✓ listo")
        }
        Text("El modelo marcó ${pares.size}. Usted: ${ok.size} sí · $no no" + (if (nose > 0) " · $nose no sabe" else ""), fontSize = 13.sp, color = Color(0xFF5C6B7A))
        if (pend == 0) Text(resumen, fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = if (estado == "ok") VERDE else if (estado == "problema") ROJO else AMBAR)
        else Text("Decida cada una en la foto (botón de arriba).", fontSize = 14.sp, color = AVISO)
    }
}
/** Corregir un dato del modelo. En daños se elige una opción (el inspector no puede calcular el % de área a mano). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Corregir(codigo: String, m: Valor, alGuardar: (Revision) -> Unit, alCancelar: () -> Unit) {
    // 17-dic: cada dato con sus propias opciones en palabras de obra; el «cumple / no cumple» lo pone la app, no el usuario
    val opciones = when (codigo) {
        "C4" -> listOf("Sí: columnas a los dos lados y viga arriba" to "ok", "Solo una parte del muro" to "revisar", "No: le falta columna o viga" to "problema")
        "C5" -> listOf("Sí: todas las columnas llegan a una viga" to "ok", "Alguna columna no llega a la viga" to "problema")
        "D1" -> listOf("No hay piso blando" to "ok", "Sí: el 1.er piso tiene muchos menos muros (cochera, tienda)" to "problema")
        "D2" -> listOf("No hay volado" to "ok", "Sí: un piso de arriba sobresale (volado)" to "problema")
        "D3" -> listOf("No: las columnas siguen hasta abajo" to "ok", "Sí: hay columnas que no continúan en el piso de abajo" to "problema")
        "D4" -> listOf("No hay columna corta" to "ok", "Sí: una ventana alta o un muro bajo dejan la columna corta" to "problema")
        "D5" -> listOf("No hay parapeto" to "ok", "Parapeto con columnetas y viga solera" to "ok", "Parapeto sin columnetas" to "problema")
        "S1" -> listOf("No hay marca en la foto" to "nd")
        "F1" -> listOf("No hay grietas" to "ok", "Grietas finas (menos de 1 mm)" to "revisar", "Grietas de 1 mm o más" to "problema")
        "F2" -> listOf("No hay humedad" to "ok", "Humedad superficial (mancha)" to "revisar", "Con pérdida de material (salitre, se desmorona)" to "problema")
        "F3" -> listOf("No hay acero a la vista" to "ok", "Óxido superficial" to "revisar", "Con pérdida de sección" to "problema")
        else -> null
    }
    if (opciones != null) {
        if (codigo == "S1") Text("Si la marca está en otro lugar, use «Corregir la marca en la foto» (arriba, debajo de la foto).", fontSize = 14.sp)
        Text("¿Qué ve usted?", fontSize = 14.sp, fontWeight = FontWeight.Bold)
        opciones.forEach { (texto, estado) ->
            OutlinedButton(onClick = { alGuardar(Revision("corregido", Valor(texto, estado, "Corregido por el inspector. Modelo: ${m.valor}"))) },
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(texto) }
        }
        TextButton(onClick = alCancelar) { Text("Cancelar") }
        return
    }
    // números: se escribe lo medido y la app decide si cumple (mismas bandas que el servidor)
    val pregunta = when (codigo) {
        "A6" -> "¿Cuántos pisos tiene la casa?" to ""
        "C1" -> "¿Cuántas columnas se ven en la fachada?" to ""
        "C2" -> "Ancho de la columna más angosta" to "cm"
        "C3" -> "Largo del paño de muro más largo (entre dos columnas)" to "m"
        "C6" -> "Peralte de la viga (alto)" to "cm"
        "C7" -> "Altura libre del 1.er piso (del piso a la viga)" to "m"
        else -> "Lo que usted ve o mide" to ""
    }
    var valor by remember { mutableStateOf(if (pregunta.second.isEmpty() && codigo !in setOf("A6", "C1")) m.valor else "") }
    val n = valor.replace(',', '.').toDoubleOrNull()
    fun estadoDe(): String = when (codigo) {
        "C2" -> n?.let { if (it >= 18) "ok" else if (it > 12) "revisar" else "problema" } ?: "nd"
        "C3" -> n?.let { if (it <= 4.5) "ok" else if (it < 5.5) "revisar" else "problema" } ?: "nd"
        else -> "info"
    }
    OutlinedTextField(valor, { valor = it }, label = { Text(pregunta.first + if (pregunta.second.isNotEmpty()) " (${pregunta.second})" else "") }, singleLine = true,
        keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = if (pregunta.second.isNotEmpty() || codigo in setOf("A6", "C1"))
            androidx.compose.ui.text.input.KeyboardType.Decimal else androidx.compose.ui.text.input.KeyboardType.Text), modifier = Modifier.fillMaxWidth())
    if (codigo in setOf("C2", "C3") && n != null) Text("Resultado: " + Estados.etiqueta(estadoDe()) + when (codigo) {
        "C2" -> " (norma E.070: columna de 15 cm como mínimo)"; else -> " (norma E.070: columnas a no más de 5 m)" }, fontSize = 13.sp, color = AZUL)
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Button(onClick = {
            val texto = if (pregunta.second.isNotEmpty() && n != null) "${valor.trim()} ${pregunta.second} (medido)" else valor.trim()
            alGuardar(Revision("corregido", Valor(texto, estadoDe(), "Corregido por el inspector. Modelo: ${m.valor}")))
        }, enabled = valor.isNotBlank()) { Text("Guardar") }
        TextButton(onClick = alCancelar) { Text("Cancelar") }
    }
}
