package pe.socis.estabilizador

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.horizontalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

val FONDO = Color(0xFFF3F5F8)
val AZUL = Color(0xFF17496E)

fun colorEstado(e: String) = when (e) {
    "ok" -> VERDE; "revisar" -> AMBAR; "problema" -> ROJO; "nd" -> Color.Gray; "hecho" -> HECHO; "aviso" -> AVISO; else -> Color.DarkGray
}

// ------------------------------------------------------------------ piezas comunes
@Composable
fun Encabezado(titulo: String, subtitulo: String? = null, atras: (() -> Unit)? = null, accion: @Composable RowScope.() -> Unit = {}) {
    Row(Modifier.fillMaxWidth().background(AZUL).padding(horizontal = 12.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        if (atras != null) Box(Modifier.size(48.dp).background(Color.White.copy(alpha = 0.16f), RoundedCornerShape(50)).clickable { atras() },
            contentAlignment = Alignment.Center) { Icono(Iconos.atras, Color.White, 24.dp) }
        Column(Modifier.weight(1f).padding(start = 12.dp)) {
            Text(titulo, color = Color.White, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            subtitulo?.let { Text(it, color = Color.White.copy(alpha = 0.75f), fontSize = 12.sp) }
        }
        accion()
    }
}

@Composable
fun Etiqueta(estado: String, texto: String = Estados.etiqueta(estado)) {
    Text(texto, color = Color.White, fontSize = 11.sp, fontWeight = FontWeight.Bold,
        modifier = Modifier.background(colorEstado(estado), RoundedCornerShape(6.dp)).padding(horizontal = 7.dp, vertical = 2.dp))
}

@Composable
fun Tarjeta(modifier: Modifier = Modifier, contenido: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxWidth().shadow(1.dp, RoundedCornerShape(16.dp)).background(Color.White, RoundedCornerShape(16.dp)).then(modifier).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp), content = contenido)
}

/** 17-dic («menos texto»): la explicación larga queda plegada detrás de «ⓘ Ayuda»; se abre al tocar. */
@Composable
fun Ayuda(texto: String, titulo: String = "ⓘ Ayuda") {
    var abierta by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth()) {
        Text(if (abierta) "▲ Ocultar ayuda" else titulo, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = AZUL,
            modifier = Modifier.clickable { abierta = !abierta }.padding(vertical = 4.dp))
        if (abierta) Text(texto, fontSize = 13.sp, color = Color(0xFF44505C), modifier = Modifier.background(Color(0xFFF1F5F9), RoundedCornerShape(10.dp)).padding(10.dp))
    }
}

/** Animación de «trabajando»: ruedita, texto, segundos que van pasando y barra. enVentana = bloquea la pantalla hasta terminar. */
@Composable
fun Cargando(texto: String, enVentana: Boolean = true, nota: String? = null) {
    var seg by remember { mutableStateOf(0) }
    LaunchedEffect(Unit) { while (true) { kotlinx.coroutines.delay(1000); seg++ } }
    val cuerpo = @Composable {
        Column(Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(16.dp)).padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            CircularProgressIndicator(Modifier.size(48.dp), color = AZUL, strokeWidth = 5.dp)
            Text(texto, fontWeight = FontWeight.Bold, fontSize = 15.sp, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            Text("$seg s", fontSize = 13.sp, color = Color.Gray)
            LinearProgressIndicator(Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)), color = AZUL)
            nota?.let { Text(it, fontSize = 12.sp, color = Color.Gray, textAlign = androidx.compose.ui.text.style.TextAlign.Center) }
        }
    }
    if (enVentana) androidx.compose.ui.window.Dialog(onDismissRequest = {},
        properties = androidx.compose.ui.window.DialogProperties(dismissOnBackPress = false, dismissOnClickOutside = false)) { cuerpo() }
    else Box(Modifier.fillMaxWidth().shadow(2.dp, RoundedCornerShape(16.dp))) { cuerpo() }
}

/** Panorámica en la app: muestra las partes ya tomadas y guía la siguiente; con 2 o más se pueden unir. */
@Composable
fun PantallaPartes(partes: List<String>, alOtra: () -> Unit, alUnir: () -> Unit, alCancelar: () -> Unit) {
    val n = partes.size
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Panorámica en la app", "$n parte(s) tomada(s)", atras = alCancelar)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Tarjeta {
                Text(if (n == 0) "Parte 1: el extremo IZQUIERDO de la fachada" else "Parte ${n + 1}: avance un paso hacia la DERECHA", fontWeight = FontWeight.Bold, fontSize = 17.sp)
                Text("Camine de lado, siempre a la misma distancia de la pared y con el celular de frente a ella. Deje dentro un tercio de la foto anterior (la misma ventana, columna o puerta). Sin acercar ni cambiar el zoom. Hasta 10 partes.", fontSize = 14.sp)
                Text("La marca de 20 cm tiene que salir en alguna de las partes.", fontSize = 13.sp, color = Color(0xFF8A4B00))
            }
            if (n > 0) Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                partes.forEachIndexed { i, u -> Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Miniatura(u, Modifier.size(130.dp, 98.dp).clip(RoundedCornerShape(8.dp)), muestra = 8); Text("Parte ${i + 1}", fontSize = 12.sp) } }
            }
        }
        Column(Modifier.fillMaxWidth().background(Color.White).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (n < 10) Button(onClick = alOtra, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text(if (n == 0) "Tomar la parte 1" else "Tomar la parte ${n + 1}") }
            if (n >= 2) Button(onClick = alUnir, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text("Listo: unir las $n partes") }
            OutlinedButton(onClick = alCancelar, modifier = Modifier.fillMaxWidth()) { Text("Cancelar") }
        }
    }
}

/** Foto a pantalla completa: pellizcar o doble toque para acercar, arrastrar para moverse; botones Quitar y Cerrar. */
@Composable
fun VisorFoto(uri: String, alCerrar: () -> Unit, alQuitar: (() -> Unit)? = null) {
    androidx.compose.ui.window.Dialog(onDismissRequest = alCerrar, properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false)) {
        var escala by remember { mutableStateOf(1f) }
        var desp by remember { mutableStateOf(androidx.compose.ui.geometry.Offset.Zero) }
        Column(Modifier.fillMaxSize().background(Color.Black).systemBarsPadding().padding(top = 28.dp, bottom = 44.dp)) {   // margen fijo: en la ventana a pantalla completa los bordes del sistema no siempre se respetan
            Box(Modifier.weight(1f).fillMaxWidth().clip(RoundedCornerShape(0.dp))
                .pointerInput(Unit) { detectTapGestures(onDoubleTap = { if (escala > 1.2f) { escala = 1f; desp = androidx.compose.ui.geometry.Offset.Zero } else escala = 3f }) }
                .pointerInput(Unit) { detectTransformGestures { _, pan, zoom, _ ->
                    escala = (escala * zoom).coerceIn(1f, 8f)
                    desp = if (escala <= 1f) androidx.compose.ui.geometry.Offset.Zero else desp + pan
                } }) {
                Miniatura(uri, Modifier.fillMaxSize().graphicsLayer { scaleX = escala; scaleY = escala; translationX = desp.x; translationY = desp.y }, muestra = 2, completa = true, fondo = Color.Black)
            }
            Text("Pellizque o toque dos veces para acercar", color = Color(0xFFB0B8C0), fontSize = 12.sp, modifier = Modifier.fillMaxWidth().padding(top = 6.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                if (alQuitar != null) OutlinedButton(onClick = alQuitar, modifier = Modifier.weight(1f).heightIn(min = 52.dp)) {
                    Icono(Iconos.borrar, Color(0xFFFF8A80), 20.dp); Spacer(Modifier.width(6.dp)); Text("Quitar foto", color = Color(0xFFFF8A80)) }
                Button(onClick = alCerrar, modifier = Modifier.weight(1f).heightIn(min = 52.dp)) { Text("Cerrar") }
            }
        }
    }
}

@Composable
fun Miniatura(uri: String, modifier: Modifier = Modifier, muestra: Int = 16, completa: Boolean = false, fondo: Color = Color.LightGray) {
    val ctx = LocalContext.current
    val bmp by produceState<Bitmap?>(null, uri, muestra) {
        value = withContext(Dispatchers.IO) {
            runCatching {
                val u = Uri.parse(uri)
                val o = BitmapFactory.Options().apply { inSampleSize = muestra }
                val b = ctx.contentResolver.openInputStream(u)?.use { BitmapFactory.decodeStream(it, null, o) } ?: return@runCatching null
                // derecha según cómo se sostuvo el celular (la foto nunca se ve volteada)
                val giro = ctx.contentResolver.openInputStream(u)?.use { androidx.exifinterface.media.ExifInterface(it).rotationDegrees } ?: 0
                if (giro == 0) b else Bitmap.createBitmap(b, 0, 0, b.width, b.height, android.graphics.Matrix().apply { postRotate(giro.toFloat()) }, true)
            }.getOrNull()
        }
    }
    Box(modifier.background(fondo, RoundedCornerShape(8.dp))) {
        bmp?.let { Image(it.asImageBitmap(), null, Modifier.fillMaxSize(), contentScale = if (completa) ContentScale.Fit else ContentScale.Crop) }   // completa: panorámicas y fachadas unidas se ven enteras
    }
}

@Composable
fun ImagenArchivo(ruta: String?, modifier: Modifier = Modifier) {
    val bmp = remember(ruta) { ruta?.let { runCatching { BitmapFactory.decodeFile(it) }.getOrNull() } }
    bmp?.let { Image(it.asImageBitmap(), null, modifier, contentScale = ContentScale.Fit) }
}

// ------------------------------------------------------------------ introducción
private data class PaginaIntro(val titulo: String, val texto: List<String>)

private val INTRO = listOf(
    PaginaIntro("Evaluación de viviendas de albañilería", listOf(
        "Esta app ayuda a evaluar los elementos estructurales y las patologías de una vivienda autoconstruida a partir de fotos tomadas con el celular.",
        "El resultado es un TAMIZAJE: para cada requisito dice si cumple, si es dudoso, si no cumple o si no se puede determinar desde la foto.",
        "No reemplaza al ingeniero: le dice dónde mirar.")),
    PaginaIntro("Qué hace usted y qué hace la app", listOf(
        "Usted: anota los datos de la vivienda, toma las fotos que la app le pide y responde lo que solo una persona puede ver (tipo de ladrillo, espesor del muro, suelo, techo…).",
        "La app: reconoce muros, columnas, vigas, ventanas y puertas; cuenta pisos; mide columnas y paños usando el ladrillo como regla; busca grietas y humedad; y aplica la E.070 y la E.030.",
        "Al final revisa lo que detectó el modelo: lo confirma o lo corrige. Su corrección queda guardada.")),
    PaginaIntro("Qué necesitas", listOf(
        "• El permiso del propietario para fotografiar la vivienda.",
        "• Una wincha. Opcional: una regla de 1 m o una hoja A4.",
        "• Unos 15 minutos por vivienda.",
        "• Para el análisis: la laptop del proyecto (o el servidor) en el mismo Wi-Fi. Puede tomar fotos y llenar todo sin conexión y analizar después.")),
    PaginaIntro("Cómo tomar las fotos", listOf(
        "• Párese frente a la fachada y aléjese hasta que entre completa: el techo y la base.",
        "• Celular derecho, sin inclinar. La app lo guía con un nivel y dispara sola cuando está quieto y derecho.",
        "• Si la foto sale movida o borrosa, le avisa para repetirla.",
        "• Después, acérquese a cada grieta, mancha o acero expuesto y tome una foto por daño.")),
)

@Composable
fun PantallaIntro(alTerminar: () -> Unit) {
    var i by remember { mutableIntStateOf(0) }
    val p = INTRO[i]
    Column(Modifier.fillMaxSize().background(FONDO).padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row { repeat(INTRO.size) { k -> Box(Modifier.padding(end = 6.dp).size(width = 28.dp, height = 5.dp).background(if (k <= i) AZUL else Color.LightGray, RoundedCornerShape(3.dp))) } }
        Text(p.titulo, fontSize = 26.sp, fontWeight = FontWeight.Bold, color = AZUL)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            p.texto.forEach { Text(it, fontSize = 17.sp, lineHeight = 24.sp) }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = alTerminar) { Text("Saltar") }
            Spacer(Modifier.weight(1f))
            if (i > 0) OutlinedButton(onClick = { i-- }) { Text("Atrás") }
            Spacer(Modifier.width(8.dp))
            Button(onClick = { if (i < INTRO.lastIndex) i++ else alTerminar() }) { Text(if (i < INTRO.lastIndex) "Siguiente" else "Empezar") }
        }
    }
}

// ------------------------------------------------------------------ inicio: lista de viviendas
@Composable
fun PantallaInicio(viviendas: List<Vivienda>, alNueva: () -> Unit, alAbrir: (Vivienda) -> Unit, alAjustes: () -> Unit,
                   alRenombrar: (Vivienda, String) -> Unit, alEliminar: (Vivienda) -> Unit, alEjemplo: (() -> Unit)? = null,
                   usuario: String = "", esAdmin: Boolean = false, alGuia: (() -> Unit)? = null) {
    // cada usuario ve solo las evaluaciones que hizo; el administrador ve todas, agrupadas por usuario (16-dic).
    // Las antiguas, sin usuario guardado, se muestran a todos.
    fun dueno(x: Vivienda) = x.respuestas["_USUARIO"].orEmpty()
    val mias = viviendas.filter { dueno(it).isEmpty() || dueno(it).equals(usuario, ignoreCase = true) }
    val ajenas = if (esAdmin) viviendas.filter { it !in mias }.groupBy { dueno(it) }.toSortedMap() else emptyMap()
    var editar by remember { mutableStateOf<Vivienda?>(null) }
    var eliminar by remember { mutableStateOf<Vivienda?>(null) }
    editar?.let { v ->
        var nombre by remember(v.id) { mutableStateOf(v.respuestas["A2"] ?: "") }
        AlertDialog(onDismissRequest = { editar = null }, title = { Text("Editar nombre o dirección") },
            text = { OutlinedTextField(nombre, { nombre = it }, singleLine = true, label = { Text("Dirección o nombre") }) },
            confirmButton = { TextButton(onClick = { alRenombrar(v, nombre.trim()); editar = null }) { Text("Guardar") } },
            dismissButton = { TextButton(onClick = { editar = null }) { Text("Cancelar") } })
    }
    eliminar?.let { v ->
        AlertDialog(onDismissRequest = { eliminar = null }, title = { Text("¿Eliminar esta evaluación?") },
            text = { Text("${v.nombre} · ${v.fotos.size} fotos.\nDesaparece de la lista y ya no se podrá usar.") },
            confirmButton = { TextButton(onClick = { alEliminar(v); eliminar = null }) { Text("Eliminar", color = Color(0xFF5C6B7A)) } },
            dismissButton = { TextButton(onClick = { eliminar = null }) { Text("Cancelar") } })
    }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Row(Modifier.fillMaxWidth().background(AZUL).padding(start = 16.dp, end = 8.dp, top = 12.dp, bottom = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            MarcaSocis(46.dp, Color(0xFF2B6A99))
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                Text("Evaluación Sísmica V1", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                Text("Mis viviendas evaluadas: ${mias.size}" + (if (esAdmin && ajenas.isNotEmpty()) " · ${viviendas.size} en total" else ""), color = Color.White.copy(alpha = 0.75f), fontSize = 12.sp)
            }
            TextButton(onClick = alAjustes) { Icono(Iconos.ajustes, Color.White, 20.dp); Spacer(Modifier.width(6.dp)); Text("Ajustes", color = Color.White) }
        }
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (alEjemplo != null && mias.none { it.nombre.startsWith("EJEMPLO") }) item {
                OutlinedButton(onClick = alEjemplo, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).objetivoGuia("crear_ejemplo")) {
                    Icono(Iconos.casa, tam = 20.dp); Spacer(Modifier.width(8.dp)); Text("Crear una vivienda de ejemplo para practicar")
                }
            }
            if (alGuia != null) item {
                OutlinedButton(onClick = alGuia, modifier = Modifier.fillMaxWidth()) { Text("▶ Ver el recorrido guiado (cómo se usa la app)") }
            }
            if (mias.isEmpty()) item {
                Tarjeta {
                    Text("Todavía no hay viviendas evaluadas", fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    Text("Toque «Nueva evaluación», dé la autorización del propietario y siga los pasos: la app lo guía hasta la ficha final.", color = Color(0xFF5C6B7A))
                }
            }
            if (esAdmin && ajenas.isNotEmpty()) item { Text("Mis evaluaciones (${mias.size})", fontWeight = FontWeight.Bold, color = AZUL, fontSize = 15.sp) }
            val grupos = listOf("" to mias) + ajenas.map { (u, l) -> u to l }
            grupos.forEachIndexed { g, (u, lista) ->
            if (g > 0) item(key = "cab_$u") { Text("De ${u.ifEmpty { "(sin usuario)" }} (${lista.size})", fontWeight = FontWeight.Bold, color = AZUL, fontSize = 15.sp, modifier = Modifier.padding(top = 8.dp)) }
            items(lista, key = { it.id }) { v ->
                val h = Evaluar.hallazgos(v)
                Tarjeta(Modifier.clickable { alAbrir(v) }.then(if (v.nombre.startsWith("EJEMPLO")) Modifier.objetivoGuia("crear_ejemplo") else Modifier)) {
                    Text(v.nombre, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    Text(SimpleDateFormat("d MMM yyyy, HH:mm", Locale("es")).format(Date(v.creada)) + " · ${v.fotos.size} ${if (v.fotos.size == 1) "foto" else "fotos"} · ${v.fotos.count { it.analizada }} analizadas",
                        fontSize = 13.sp, color = Color(0xFF5C6B7A))
                    val hechos = pasosDe(v).dropLast(1).count { it.hecho }
                    LinearProgressIndicator(progress = { hechos / 6f }, modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)),
                        color = HECHO, trackColor = Color(0xFFE3E8EE), drawStopIndicator = {}, gapSize = 0.dp)
                    Text("$hechos de 6 pasos listos", fontSize = 12.sp, color = Color(0xFF5C6B7A))
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        val np = h.count { it.valor.estado == "problema" }; val nr = h.count { it.valor.estado == "revisar" }
                        if (np > 0) Etiqueta("problema", "$np no cumple")
                        if (nr > 0) Etiqueta("revisar", "$nr dudosos")
                        if (v.fotos.none { it.analizada }) Etiqueta("nd", "fotos sin analizar")
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                        TextButton(onClick = { editar = v }) { Icono(Iconos.editar, tam = 18.dp); Spacer(Modifier.width(4.dp)); Text("Editar") }
                        TextButton(onClick = { eliminar = v }) { Icono(Iconos.borrar, Color(0xFF5C6B7A), 18.dp); Spacer(Modifier.width(4.dp)); Text("Eliminar", color = Color(0xFF5C6B7A)) }
                    }
                }
            }
            }
        }
        Button(onClick = alNueva, modifier = Modifier.fillMaxWidth().padding(12.dp).height(52.dp)) { Icono(Iconos.nueva, Color.White, 24.dp); Spacer(Modifier.width(8.dp)); Text("Nueva evaluación", fontSize = 17.sp) }
    }
}

// ------------------------------------------------------------------ una vivienda: los 6 pasos
enum class Destino { DATOS, FOTOS, INSPECTOR, ANALISIS, REVISION, INDICE, FICHA }

// ------------------------------------------------------------------ formularios (paso 1 y 3)
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaFormulario(v: Vivienda, paso: Paso, alCambiar: (String, String) -> Unit, alUbicar: (() -> Unit)?, atras: () -> Unit, alElegirEnMapa: (() -> Unit)? = null) {
    val titulo = if (paso == Paso.DATOS) "Datos de la vivienda" else "Mediciones de detalle (opcional)"
    val preguntas = Catalogo.delPaso(paso).filter { it.visible(v.respuestas) }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado(titulo, v.nombre, atras)
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (paso == Paso.DATOS && alUbicar != null) item {
                Tarjeta {
                    Text("Ubicación", fontWeight = FontWeight.Bold)
                    Text(v.lat?.let { "%.6f, %.6f".format(v.lat, v.lon) + (v.precisionM?.let { " (±%.0f m)".format(it) } ?: "") } ?: "Sin ubicación todavía", fontSize = 13.sp)
                    Button(onClick = alElegirEnMapa ?: alUbicar, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                        Icono(Iconos.mapa, Color.White, 20.dp); Spacer(Modifier.width(8.dp))
                        Text(if (v.lat == null) "Ubicar la casa (GPS o foto aérea)" else "Ver o cambiar la casa en el mapa")
                    }
                    run { val a = v.respuestas["IV_ORTO_AREA"]; if (!a.isNullOrEmpty()) Text("Techo marcado: $a m². De ahí salen el área y los lados de la planta del método.", fontSize = 12.sp, color = AZUL) }
                    if (v.respuestas["IV_UBIC_FUENTE"] == "ortofoto") Text("Ubicación tomada de la casa elegida en la foto aérea.", fontSize = 12.sp, color = Color(0xFF2E7D32))
                    Text("Use el GPS parado frente a la casa, o tóquela en la foto aérea. Sirve para el mapa, el terreno y el área del techo.", fontSize = 12.sp, color = Color.Gray)
                }
            }
            if (paso == Paso.INSPECTOR) item {
                Text("Estas mediciones NO entran al índice de vulnerabilidad. Llénelas solo si quiere una evaluación exacta después (escala de la foto, espesor de junta, calidad del concreto). Todo es opcional; lo que quede vacío no afecta el resultado.", fontSize = 13.sp, color = Color.DarkGray)
            }
            preguntas.groupBy { it.seccion }.forEach { (sec, its) ->
                item(key = "sec_$sec") { Text(sec.uppercase(), fontWeight = FontWeight.Bold, color = AZUL, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp)) }
                items(its, key = { it.codigo }) { item ->
                    val sugerencia = if (item.codigo == "A9") v.fachada?.items?.get("A9")?.valor?.let { "El modelo ve: $it" } else null
                    Campo(item, v.respuestas[item.codigo] ?: "", sugerencia) { alCambiar(item.codigo, it) }
                }
            }
            
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun Campo(item: Item, valor: String, sugerencia: String?, alCambiar: (String) -> Unit) {
    Tarjeta {
        Text(item.nombre + if (item.obligatorio) " *" else "", fontWeight = FontWeight.Bold)
        if (item.ayuda.isNotEmpty()) Text(item.ayuda, fontSize = 12.sp, color = Color.Gray)
        sugerencia?.let { Text(it, fontSize = 12.sp, color = AZUL) }
        EsquemaPregunta(item.codigo)          // dibujo q_<id>.png si existe (p. ej. A9, acabado de la fachada)
        when (item.tipo) {
            Tipo.SI_NO, Tipo.OPCIONES -> FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                (if (item.tipo == Tipo.SI_NO) listOf("Sí", "No") else item.opciones).forEach { o ->
                    FilterChip(selected = valor == o, onClick = { alCambiar(if (valor == o) "" else o) }, label = { Text(o) })
                }
            }
            Tipo.NUMERO -> OutlinedTextField(valor, { alCambiar(it.filter { c -> c.isDigit() || c == '.' || c == ',' }) }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), suffix = { if (item.unidad.isNotEmpty()) Text(item.unidad) },
                modifier = Modifier.fillMaxWidth())
            Tipo.TEXTO -> OutlinedTextField(valor, alCambiar, modifier = Modifier.fillMaxWidth())
        }
        if (item.norma.isNotEmpty()) Text(item.norma, fontSize = 11.sp, color = Color.Gray)
    }
}

// ------------------------------------------------------------------ fotos (paso 2)
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaFotos(v: Vivienda, alTomar: (Toma, String) -> Unit, alQuitar: (Foto) -> Unit, atras: () -> Unit, alGaleria: ((Toma, Uri) -> Unit)? = null,
                 alUnir: ((Toma, List<Uri>) -> Unit)? = null, alPartes: (() -> Unit)? = null, pendientes: List<Uri>? = null, alPendientes: () -> Unit = {}) {
    var ayudaNoEntra by remember { mutableStateOf(pendientes != null) }
    // partes tomadas con la cámara de la app (panorámica en la app): se unen apenas vuelve a esta pantalla
    LaunchedEffect(pendientes) { if (pendientes != null && pendientes.size >= 2) { alUnir?.invoke(Toma.FRENTE, pendientes) }; if (pendientes != null) alPendientes() }
    val elegirPartes = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.PickMultipleVisualMedia(10)) { us ->
        if (us.size >= 2) alUnir?.invoke(Toma.FRENTE, us)
    }
    var quitar by remember { mutableStateOf<Foto?>(null) }
    var ver by remember { mutableStateOf<Foto?>(null) }
    // elegir una foto ya tomada (galería del celular). No pide permisos: usa el selector de fotos de Android.
    var tomaGaleria by remember { mutableStateOf(Toma.FRENTE) }
    val elegir = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia()) { u ->
        if (u != null) alGaleria?.invoke(tomaGaleria, u)
    }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Fotos guiadas", v.nombre, atras)
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            // 16-dic: solo la fachada de frente (acercamiento de daño, ladrillo y regla se quitaron; las fotos viejas se siguen mostrando)
            items(Toma.entries.filter { t -> t == Toma.FRENTE || v.fotos.any { it.toma == t } }) { t ->
                var tipo by remember { mutableStateOf("grieta") }
                val fs = v.fotos.filter { it.toma == t }
                Tarjeta {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(t.nombre, fontWeight = FontWeight.Bold, fontSize = 16.sp, modifier = Modifier.weight(1f))
                        if (t.obligatoria) Etiqueta(if (fs.isEmpty()) "aviso" else "hecho", if (fs.isEmpty()) "obligatoria" else "lista")
                    }
                    Text(t.instruccion, fontSize = 13.sp)
                    if (t.analisis == null) Text("Se guarda para el ingeniero (todavía no se analiza).", fontSize = 11.sp, color = Color.Gray)
                    if (t == Toma.DANO) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("grieta", "humedad", "acero", "otro").forEach { o -> FilterChip(selected = tipo == o, onClick = { tipo = o }, label = { Text(o) }) }
                    }
                    // la última foto grande y al centro; las anteriores, en miniatura debajo (16-dic)
                    fs.lastOrNull()?.let { f -> Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Miniatura(f.uri, Modifier.fillMaxWidth().aspectRatio(4f / 3f).clip(RoundedCornerShape(12.dp)).clickable { ver = f }, muestra = 4, completa = true)
                        if (!f.nitida || !f.listo) Text("! revisar", color = Color.White, fontWeight = FontWeight.Bold,
                            modifier = Modifier.align(Alignment.TopEnd).padding(8.dp).background(AVISO, RoundedCornerShape(50)).padding(horizontal = 8.dp, vertical = 2.dp))
                    } }
                    if (fs.size > 1) LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(fs.dropLast(1), key = { it.id }) { f ->
                            Box {
                                Miniatura(f.uri, Modifier.size(120.dp, 90.dp).clickable { ver = f })
                                if (!f.nitida || !f.listo) Text("!", color = Color.White, fontWeight = FontWeight.Bold,
                                    modifier = Modifier.align(Alignment.TopEnd).background(AVISO, RoundedCornerShape(50)).padding(horizontal = 6.dp))
                            }
                        }
                    }
                    Button(onClick = { alTomar(t, if (t == Toma.DANO) tipo else "") }, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp).then(if (t == Toma.FRENTE) Modifier.objetivoGuia("tomar_foto") else Modifier)) {
                        Icono(Iconos.paso(Destino.FOTOS), Color.White, 22.dp); Spacer(Modifier.width(8.dp)); Text(if (fs.isEmpty()) "Tomar la foto" else "Tomar otra", fontSize = 16.sp) }
                    if (alGaleria != null) OutlinedButton(onClick = { tomaGaleria = t; elegir.launch(androidx.activity.result.PickVisualMediaRequest(androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Icono(Iconos.galeria, tam = 20.dp); Spacer(Modifier.width(8.dp)); Text("Elegir de la galería") }
                    // la fachada no entra en una foto (calle angosta): tres salidas (16-dic)
                    if (t == Toma.FRENTE) {
                        OutlinedButton(onClick = { ayudaNoEntra = !ayudaNoEntra }, modifier = Modifier.fillMaxWidth()) { Text(if (ayudaNoEntra) "▲ ¿La fachada no entra en la foto?" else "▼ ¿La fachada no entra en la foto?") }
                        if (ayudaNoEntra) Column(Modifier.fillMaxWidth().background(Color(0xFFF1ECF8), RoundedCornerShape(12.dp)).padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("1. En la cámara, toque 0,5× (si aparece): entra más fachada. Deje la casa al centro.", fontSize = 13.sp)
                            Text("2. Use la panorámica de la cámara del celular, barriendo despacio, y luego «Elegir de la galería».", fontSize = 13.sp)
                            Text("3. Fachada en partes: tome de 2 a 10 fotos de izquierda a derecha, caminando de lado a la misma distancia de la pared, cada una con un tercio en común con la anterior. La app las une sola. Sin acercamientos.", fontSize = 13.sp)
                            Text("Siempre con la marca de 20 cm dentro de la foto. Si nada alcanza: tome al menos el 1.er piso completo con sus columnas.", fontSize = 12.sp, color = Color(0xFF8A4B00))
                            if (alPartes != null) Button(onClick = alPartes, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) {
                                Icono(Iconos.galeria, Color.White, 20.dp); Spacer(Modifier.width(8.dp)); Text("Panorámica en la app (tomar en partes)") }
                            if (alUnir != null) OutlinedButton(onClick = { elegirPartes.launch(androidx.activity.result.PickVisualMediaRequest(androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text("Unir 2 o 3 fotos de la galería") }
                        }
                    }
                    if (fs.isNotEmpty()) Text("Toque la foto para verla en grande, acercarla o quitarla.", fontSize = 12.sp, color = Color.Gray, modifier = Modifier.fillMaxWidth(), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                }
            }
        }
    }
    ver?.let { f -> VisorFoto(f.uri, alCerrar = { ver = null }, alQuitar = { ver = null; quitar = f }) }
    quitar?.let { f ->
        AlertDialog(onDismissRequest = { quitar = null },
            title = { Text("¿Quitar esta foto de la evaluación?") },
            text = { Text("La foto sigue guardada en la galería (Pictures/SOCIS); solo deja de usarse en esta vivienda." + if (f.nota.isNotEmpty()) "\n\n${f.nota}" else "") },
            confirmButton = { TextButton(onClick = { alQuitar(f); quitar = null }) { Text("Quitar") } },
            dismissButton = { TextButton(onClick = { quitar = null }) { Text("Cancelar") } })
    }
}

/** Cámara para una toma: guía de nivel, revisión de nitidez y "usar / repetir". */
@Composable
fun PantallaCamaraToma(sensor: SensorEstabilidad, v: Vivienda, toma: Toma, tipoDano: String, alUsar: (Foto) -> Unit, atras: () -> Unit) {
    val ctx = LocalContext.current
    var auto by remember { mutableStateOf(false) }   // el disparo automático queda apagado: el inspector decide
    var tomada by remember { mutableStateOf<Pair<Uri, Estado>?>(null) }
    var zoomFoto by remember { mutableStateOf(1f) }
    var nitidez by remember { mutableStateOf<Nitidez?>(null) }
    LaunchedEffect(tomada) { nitidez = null; tomada?.let { (u, _) -> nitidez = withContext(Dispatchers.Default) { medirNitidez(ctx.contentResolver, u) } } }
    Box(Modifier.fillMaxSize()) {
        VisorCamara(sensor, "SOCIS/${v.id}", activo = tomada == null, titulo = toma.nombre + (if (tipoDano.isNotEmpty()) " ($tipoDano)" else "") + " — " + toma.instruccion,
            auto = auto && toma != Toma.DANO, onAuto = { auto = it }, alTomar = { u, e -> tomada = u to e }, alZoom = { zoomFoto = it },
            extra = { TextButton(onClick = atras) { Text("Cancelar", color = Color.White) } })
        tomada?.let { (u, e) ->
            Card(Modifier.align(Alignment.Center).padding(20.dp).widthIn(max = 520.dp)) {
                Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val n = nitidez
                    if (n == null) { Text("Revisando la foto…"); LinearProgressIndicator(Modifier.fillMaxWidth()) }
                    else {
                        val movida = e.movimiento > 0.35f            // rad/s en el disparo, medido por el giroscopio
                        Text(if (movida) "Se movió al disparar. Mejor repetirla." else n.mensaje, fontWeight = FontWeight.Bold, fontSize = 18.sp,
                            color = if (n.buena && !movida) HECHO else AVISO)
                        if (!e.nivelado) Text("Quedó algo inclinada (%.0f° hacia arriba/abajo, %.0f° de lado). Sirve; para medir, mejor de frente.".format(e.inclinacion, e.giro),
                            fontSize = 13.sp, color = AVISO)
                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedButton(onClick = { ctx.contentResolver.delete(u, null, null); tomada = null }) { Text("Repetir") }
                            Button(colors = ButtonDefaults.buttonColors(containerColor = if (n.buena && e.movimiento <= 0.35f) HECHO else AVISO), onClick = {
                                escribirRegistro(ctx.contentResolver, u, e, n, "${v.id} ${toma.name}${if (tipoDano.isNotEmpty()) " $tipoDano" else ""} zoom=%.2f".format(java.util.Locale.US, zoomFoto), "", app = "evaluacion-${BuildConfig.VERSION_NAME}")
                                alUsar(Foto("F" + System.currentTimeMillis(), toma, u.toString(), tipoDano, e.inclinacion, e.giro, e.movimiento, e.listo, n.buena,
                                    listOfNotNull(if (n.buena && e.listo) null else n.mensaje, if (zoomFoto < 0.95f) "Tomada con gran angular (%.1f×)".format(zoomFoto) else null).joinToString(" · ")))
                            }) { Text(if (n.buena && e.movimiento <= 0.35f) "Usar esta foto" else "Usar igual") }
                        }
                    }
                }
            }
        }
    }
}

// ------------------------------------------------------------------ análisis (paso 4)
@Composable
fun PantallaAnalisis(v: Vivienda, servidor: String, alServidor: (String) -> Unit, analizar: suspend (Boolean, (String) -> Unit) -> Unit, atras: () -> Unit) {
    var estado by remember { mutableStateOf<String?>(null) }
    var corriendo by remember { mutableStateOf(false) }
    var prueba by remember { mutableStateOf<String?>(null) }
    var lanzar by remember { mutableStateOf<Boolean?>(null) }       // null = nada; false = pendientes; true = todas
    var srv by remember { mutableStateOf(servidor) }
    var abrirCuenta by remember { mutableStateOf(Cliente.usuario.isBlank() || Cliente.contrasena.isBlank()) }
    LaunchedEffect(lanzar) {
        val todas = lanzar ?: return@LaunchedEffect
        corriendo = true
        try { analizar(todas) { estado = it } } finally { corriendo = false; lanzar = null }
    }
    val fs = v.fotos.filter { it.analizable }
    val modulo = v.respuestas["B8"]?.replace(',', '.')?.toDoubleOrNull()?.div(3)
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Análisis con los modelos", v.nombre, atras)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Tarjeta {
                Text("Fotos", fontWeight = FontWeight.Bold)
                if (fs.isEmpty()) Text("No hay fotos para analizar. Tome al menos la fachada completa.")
                fs.forEach { f ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Miniatura(f.uri, Modifier.size(64.dp, 48.dp))
                        Column(Modifier.weight(1f).padding(start = 10.dp)) {
                            Text(f.toma.nombre + if (f.tipoDano.isNotEmpty()) " (${f.tipoDano})" else "", fontSize = 14.sp)
                            Text(when { f.analizada -> "Analizada"; f.error != null -> "Error: ${f.error}"; else -> "Pendiente" }, fontSize = 13.sp,
                                color = when { f.analizada -> HECHO; f.error != null -> AVISO; else -> Color.Gray })
                        }
                    }
                }
            }
            if (corriendo) Cargando(estado ?: "Analizando…", enVentana = false, nota = "Cada foto tarda unos 15 segundos.")
            else estado?.let { Text(it, fontSize = 13.sp) }
            Button(enabled = !corriendo && fs.any { !it.analizada }, onClick = { lanzar = false }, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp).objetivoGuia("analizar")) {
                Icono(Iconos.paso(Destino.ANALISIS), Color.White, 20.dp); Spacer(Modifier.width(8.dp)); Text("Analizar los datos de la imagen", fontSize = 16.sp) }
            OutlinedButton(enabled = !corriendo && fs.isNotEmpty(), onClick = { lanzar = true }, modifier = Modifier.fillMaxWidth()) { Text("Volver a analizar la foto") }
            Text("Tarda unos 15 segundos. Puede salir de esta pantalla y volver: lo analizado queda guardado.", fontSize = 12.sp, color = Color.Gray)
            if (!abrirCuenta) Tarjeta {
                Text("Cuenta y conexión", fontWeight = FontWeight.Bold)
                Text("Conectado como ${Cliente.usuario}", fontSize = 14.sp, color = HECHO)
                Text("Las fotos que analice y sus correcciones se guardan en el servidor del proyecto para evaluar y mejorar los modelos. Avise al dueño de la casa.", fontSize = 13.sp, color = Color(0xFF8A4B00))
                OutlinedButton(onClick = { abrirCuenta = true }) { Text("Cambiar usuario o probar conexión") }
            } else Tarjeta {
                Text("Cuenta y conexión", fontWeight = FontWeight.Bold)
                CamposServidor(srv) { srv = it; alServidor(it) }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    OutlinedButton(onClick = { prueba = "probando…" }) { Text("Probar conexión") }
                    Spacer(Modifier.width(8.dp)); prueba?.let { Text(it, fontSize = 12.sp, modifier = Modifier.weight(1f)) }
                }
                LaunchedEffect(prueba) {
                    if (prueba == "probando…") prueba = withContext(Dispatchers.IO) { runCatching { "✓ " + Cliente.probar(srv) }.getOrElse { "✗ ${Ayudas.mensaje(it)}" } }
                }
                Text("La dirección ya viene puesta: solo escriba su usuario y contraseña. Funciona con Wi-Fi o datos.", fontSize = 13.sp, color = Color(0xFF5C6B7A))
                Text("Las fotos que analice y sus correcciones se guardan en el servidor del proyecto para evaluar y mejorar los modelos. Avise al dueño de la casa.", fontSize = 13.sp, color = Color(0xFF8A4B00))
            }
        }
    }
}

// revisión (paso 5): ver Revision.kt

// ------------------------------------------------------------------ ficha (paso 6)
// (17-dic: la ficha final pasó a Ficha.kt, con semáforo)

/** Usuario, contraseña y dirección del servidor. Se guardan en el celular (solo esta app los lee). */
@Composable
fun CamposServidor(servidor: String, alServidor: (String) -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("socis_eval", android.content.Context.MODE_PRIVATE)
    var usuario by remember { mutableStateOf(Cliente.usuario) }
    var contrasena by remember { mutableStateOf(Cliente.contrasena) }
    OutlinedTextField(usuario, { usuario = it; Cliente.usuario = it; prefs.edit().putString("usuario", it).apply() }, singleLine = true,
        label = { Text("Usuario") }, keyboardOptions = KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Email), modifier = Modifier.fillMaxWidth())
    OutlinedTextField(contrasena, { contrasena = it; Cliente.contrasena = it; prefs.edit().putString("contrasena", it).apply() }, singleLine = true,
        label = { Text("Contraseña") }, visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation(),
        keyboardOptions = KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Password), modifier = Modifier.fillMaxWidth())
    OutlinedTextField(servidor, alServidor, singleLine = true, label = { Text("Dirección del servidor") }, modifier = Modifier.fillMaxWidth())
}

/** Gestión de usuarios. No se muestra a quien no sea administrador (el servidor además lo exige en cada pedido). */
@Composable
fun TarjetaUsuarios(servidor: String) {
    val alcance = rememberCoroutineScope()
    var lista by remember { mutableStateOf<List<Pair<String, Boolean>>?>(null) }
    var aviso by remember { mutableStateOf("") }
    var nombre by remember { mutableStateOf("") }
    var clave by remember { mutableStateOf("") }
    var quitar by remember { mutableStateOf<String?>(null) }
    fun hacer(accion: String, n: String = "", c: String = "") {
        alcance.launch {
            aviso = if (accion.isEmpty()) "consultando…" else "guardando…"
            val r = withContext(Dispatchers.IO) { runCatching { Cliente.usuarios(servidor, accion, n, c) } }
            r.onSuccess {
                lista = it
                aviso = when (accion) { "agregar" -> "Listo: $n puede entrar con esa contraseña."; "quitar" -> "$n ya no puede entrar."; else -> "" }
                if (accion == "agregar") { nombre = ""; clave = "" }
            }.onFailure { aviso = "✗ ${it.message}" }
        }
    }
    Tarjeta {
        Text("Usuarios (solo administrador)", fontWeight = FontWeight.Bold)
        OutlinedButton(onClick = { hacer("") }) { Text("Ver usuarios") }
        lista?.let { us ->
            us.forEach { (n, admin) ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(if (admin) "$n  (administrador)" else n, modifier = Modifier.weight(1f))
                    if (!admin) TextButton(onClick = { quitar = n }) { Text("Quitar") }
                }
            }
            OutlinedTextField(nombre, { nombre = it.trim().lowercase() }, singleLine = true, label = { Text("Usuario nuevo") },
                keyboardOptions = KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Email), modifier = Modifier.fillMaxWidth())
            OutlinedTextField(clave, { clave = it }, singleLine = true, label = { Text("Su contraseña (mínimo 8)") },
                keyboardOptions = KeyboardOptions(autoCorrect = false), modifier = Modifier.fillMaxWidth())
            Button(onClick = { hacer("agregar", nombre, clave) }, enabled = nombre.length >= 3 && clave.length >= 8) { Text("Crear o cambiar contraseña") }
        }
        if (aviso.isNotEmpty()) Text(aviso, fontSize = 13.sp)
    }
    quitar?.let { n ->
        AlertDialog(onDismissRequest = { quitar = null }, title = { Text("¿Quitar a $n?") }, text = { Text("Ya no podrá usar el servidor.") },
            confirmButton = { TextButton(onClick = { quitar = null; hacer("quitar", n) }) { Text("Quitar") } },
            dismissButton = { TextButton(onClick = { quitar = null }) { Text("Cancelar") } })
    }
}

// ------------------------------------------------------------------ ajustes
@Composable
fun PantallaAjustes(servidor: String, nivel: Nivel, alServidor: (String) -> Unit, alNivel: (Nivel) -> Unit, alIntro: () -> Unit, atras: () -> Unit, alSalir: () -> Unit) {
    var srv by remember { mutableStateOf(servidor) }
    var esAdmin by remember { mutableStateOf(false) }
    LaunchedEffect(srv) { esAdmin = Cliente.usuario.isNotBlank() && withContext(Dispatchers.IO) { runCatching { Cliente.esAdmin(srv) }.getOrDefault(false) } }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Ajustes", atras = atras)
        Column(Modifier.verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Tarjeta {
                Text("Servidor de análisis", fontWeight = FontWeight.Bold)
                CamposServidor(srv) { srv = it; alServidor(it) }
                var salir by remember { mutableStateOf(false) }
                OutlinedButton(onClick = { salir = true }, modifier = Modifier.heightIn(min = 48.dp)) { Text("Cerrar sesión") }
                if (salir) AlertDialog(onDismissRequest = { salir = false }, title = { Text("¿Cerrar sesión?") }, text = { Text("Tendrá que volver a escribir su usuario y contraseña. Sus evaluaciones no se borran.") },
                    confirmButton = { TextButton(onClick = { salir = false; alSalir() }) { Text("Cerrar sesión") } }, dismissButton = { TextButton(onClick = { salir = false }) { Text("Cancelar") } })
            }
            if (esAdmin) TarjetaEquipo(srv)
            if (esAdmin) TarjetaUsuarios(srv)
            Tarjeta { SelectorNivel(nivel, alNivel) }
            Tarjeta {
                Text("Acerca de", fontWeight = FontWeight.Bold)
                Text("Evaluación Sísmica V1 (${BuildConfig.VERSION_NAME}). Modelos: elementos DINOv2 (v13d), grietas DeepLabV3+, humedad afinada con fotos de campo, acero expuesto U-Net. Normas: E.070 oficial (D.S. 011-2006-VIVIENDA) y E.030-2026.", fontSize = 13.sp)
                OutlinedButton(onClick = alIntro) { Text("Ver la introducción") }
            }
        }
    }
}
