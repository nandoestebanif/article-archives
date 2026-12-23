package pe.socis.estabilizador

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.border
import androidx.compose.ui.draw.clip
import kotlinx.coroutines.launch
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Paso 3: los datos que pide el método v4. Primero un tablero de zonas (botones con su avance); cada zona se abre sola, sin un scroll infinito. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaDatos(v: Vivienda, alCambiar: (String, String) -> Unit, traerPendiente: (() -> Unit)?, verOrtofoto: () -> Unit, atras: () -> Unit, alHallazgos: (() -> Unit)? = null,
                  zona: Int = -1, alZona: (Int) -> Unit = {}) {
    val r = v.respuestas
    var abierta by rememberSaveable { mutableStateOf(zona) }          // la zona abierta sobrevive a ir a la foto de daños y volver
    LaunchedEffect(abierta) { alZona(abierta) }
    androidx.activity.compose.BackHandler(enabled = abierta >= 0) { abierta = -1 }
    Column(Modifier.fillMaxSize().background(FONDO)) {
        if (abierta < 0) {
            Encabezado("Datos del método", "${Reglas.respondidosPrincipales(r)} de ${Reglas.totalPrincipales(r)} datos principales", atras)
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Ayuda("Elija una zona. Llene lo que pueda ver o medir; lo que quede vacío sale como «sin dato» y el índice da un rango. La ubicación y el techo de la casa se marcan en el paso 1: de ahí salen el área, los lados de la planta, la pendiente y el terreno.")
                // la casa se ubica una sola vez, en el paso 1 (Datos de la vivienda); aquí solo se muestra lo que trajo
                r["IV_ORTO_AREA"]?.takeIf { it.isNotEmpty() }?.let { Text("Techo marcado: $it m² · perímetro ${r["IV_ORTO_PERIM"]} m", fontSize = 12.sp, color = AZUL) }
                Reglas.SECCIONES.indices.chunked(2).forEach { par ->
                    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Max), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        par.forEach { i -> BotonZona(i, r, Modifier.weight(1f).fillMaxHeight()) { abierta = i } }
                        if (par.size == 1) Spacer(Modifier.weight(1f))
                    }
                }
            }
        } else {
            val s = Reglas.SECCIONES[abierta]
            val pr = Reglas.principales(s, r); val ok = pr.count { !r[it.clave].isNullOrBlank() }
            Encabezado(s.titulo, "Zona ${abierta + 1} de ${Reglas.SECCIONES.size} · " + if (pr.isEmpty()) "opcional" else "$ok de ${pr.size} datos", atras = { abierta = -1 })
            // fijo arriba mientras se baja: las clases de los parámetros y qué se toma en esta zona
            Surface(shadowElevation = 3.dp, color = Color.White) { Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                ChipsParametros(s, r)
                RESUMEN_ZONA[s.titulo]?.let { Text(it, fontSize = 13.sp, color = Color(0xFF2B3A48)) }
            } }
            val scroll = rememberScrollState()
            LaunchedEffect(abierta) { scroll.scrollTo(0) }
            Column(Modifier.weight(1f).verticalScroll(scroll).padding(12.dp)) {
                Tarjeta { ContenidoZona(s, v, alCambiar, traerPendiente, alHallazgos) }
            }
            Surface(shadowElevation = 6.dp) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedButton(onClick = { abierta = -1 }, modifier = Modifier.weight(1f)) { Text("‹ Zonas") }
                    if (abierta < Reglas.SECCIONES.size - 1) Button(onClick = { abierta += 1 }, modifier = Modifier.weight(1.4f)) { Text("Siguiente zona ›", maxLines = 1) }
                    else Button(onClick = { abierta = -1 }, modifier = Modifier.weight(1.4f)) { Text("Listo") }
                }
            }
        }
    }
}

/** Las clases de los parámetros de la zona (fijas arriba). Tocar una explica el parámetro. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ChipsParametros(s: Reglas.Seccion, r: Map<String, String>) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        s.parametros.forEach { n ->
            val c = Reglas.automatica(r, n)
            var info by remember { mutableStateOf(false) }
            if (info) InfoParametro(n) { info = false }
            Text("P$n: " + (c?.toList()?.joinToString("/") ?: "—") + "  ⓘ", fontSize = 13.sp, fontWeight = FontWeight.Bold,
                color = if (c?.length == 1) Color.White else Color(0xFF17222D),
                modifier = Modifier.clickable { info = true }.background(if (c?.length == 1) HECHO else MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(50))
                    .padding(horizontal = 10.dp, vertical = 4.dp))
        }
    }
}

/** En pocas palabras, qué se toma en cada zona (para explicarlo en campo). */
private val RESUMEN_ZONA = mapOf(
    "Planta del 1.er piso: densidad de muros" to "Cuántos muros hay en el 1.er piso y dónde. Se elige el modelo de casa que más se parece.",
    "Pisos superiores (típico y último)" to "Los muros de los pisos de arriba, si son distintos al 1.er piso.",
    "Material de los muros" to "De qué ladrillo son los muros que cargan la casa.",
    "Terreno" to "Sobre qué está apoyada la casa y cuánta pendiente tiene. Se llena solo con el mapa.",
    "Entrepiso y techo" to "Cómo son las losas entre pisos y el techo.",
    "Configuración en planta y en elevación" to "La forma de la casa: vista desde arriba (largo, ancho, rincones) y de frente (pisos abiertos, volados, partes más altas).",
    "Parapetos y tanques" to "Lo que está encima del techo y se puede caer: parapetos, tanques, cosas sueltas.",
    "Daños (del análisis de la foto)" to "Grietas, humedad y acero a la vista. Se llena solo con lo que marcó el modelo y lo que usted confirmó en la foto.",
)

/** Título corto antes de cada grupo de preguntas. */
private val GRUPO = mapOf(
    "IV_P6_MENOR" to "Configuración en planta (vista desde arriba)",
    "IV_P7_AB_A" to "Piso blando (E.030, irregularidad en altura)",
    "IV_P7_RET" to "Irregularidad geométrica vertical (E.030)",
    "IV_P7_T" to "Torre: una parte de la casa más alta que el resto",
    "IV_P7_MAT" to "Discontinuidad en los sistemas resistentes (E.030)",
    "IV_P11_ANCHO" to "Grietas",
    "IV_P11_PLOMO" to "Muros inclinados",
    "IV_P11_HUM" to "Humedad y acero",
)

/** Botón de una zona: título, avance y la clase de sus parámetros. */
@Composable
private fun BotonZona(i: Int, r: Map<String, String>, modifier: Modifier, alTocar: () -> Unit) {
    val s = Reglas.SECCIONES[i]
    val pr = Reglas.principales(s, r)
    val ok = pr.count { !r[it.clave].isNullOrBlank() }
    val lista = (pr.isNotEmpty() && ok == pr.size) || (s.datos.any { it.tipo == Reglas.Tipo.MUROS } && Reglas.muros(r).isNotEmpty())
    val forma = RoundedCornerShape(16.dp)
    Box(modifier.clip(forma).background(Color.White, forma)
        .border(if (lista) 2.dp else 1.dp, if (lista) HECHO else Color(0xFFD0D6DE), forma)
        .clickable { alTocar() }) {
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(34.dp).background(if (lista) HECHO else Color(0xFFE3F0FB), RoundedCornerShape(50)), contentAlignment = Alignment.Center) {
                    Icono(if (lista) Iconos.listo else Iconos.zona(s.titulo), if (lista) Color.White else AZUL, 20.dp)
                }
                Spacer(Modifier.width(8.dp))
                Text(s.titulo, fontWeight = FontWeight.Bold, fontSize = 15.sp, color = AZUL)
            }
            LinearProgressIndicator(progress = { if (pr.isEmpty()) 1f else ok / pr.size.toFloat() }, modifier = Modifier.fillMaxWidth().height(6.dp),
                color = HECHO, trackColor = Color(0xFFE3E8EE), drawStopIndicator = {}, gapSize = 0.dp)
            Text(if (pr.isEmpty()) "Opcional" else "$ok de ${pr.size} datos", fontSize = 12.sp, color = Color(0xFF5C6B7A))
            if (s.parametros.isNotEmpty()) Text(s.parametros.joinToString("  ") { n -> "P$n: " + (Reglas.automatica(r, n)?.toList()?.joinToString("/") ?: "—") },
                fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF17222D))
        }
    }
}

/** Contenido de una zona (lo que antes era cada tarjeta del scroll largo). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ContenidoZona(s: Reglas.Seccion, v: Vivienda, alCambiar: (String, String) -> Unit, traerPendiente: (() -> Unit)?, alHallazgos: (() -> Unit)? = null) {
    val r = v.respuestas
    if (false) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        s.parametros.forEach { n ->
            val c = Reglas.automatica(r, n)
            var info by remember { mutableStateOf(false) }
            if (info) InfoParametro(n) { info = false }
            Text("P$n: " + (c?.toList()?.joinToString("/") ?: "—") + "  ⓘ", fontSize = 12.sp, fontWeight = FontWeight.Bold,
                color = if (c?.length == 1) Color.White else Color(0xFF17222D),
                modifier = Modifier.clickable { info = true }.background(if (c?.length == 1) HECHO else MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(50))
                    .padding(horizontal = 10.dp, vertical = 4.dp))
        }
    }
    if (s.nota.isNotEmpty() && (s.datos.none { it.tipo == Reglas.Tipo.MUROS } || Reglas.muros(r).isEmpty())) Text(s.nota, fontSize = 13.sp, color = AVISO)
    if (s.datos.any { it.tipo == Reglas.Tipo.MUROS } && Reglas.muros(r).isNotEmpty()) Text("✓ Planta cargada (${Reglas.muros(r).size} muros).", fontSize = 13.sp, color = HECHO)
    if (s.titulo.startsWith("Pisos superiores")) PlantasSuperiores(r)
    // Daños: se llenan con lo que se confirma del análisis de la foto (no hace falta medir todo a mano)
    if (s.parametros == listOf(11)) Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(12.dp)).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)) {
        val todos = v.fotos.flatMap { f -> Hallazgos.de(f) }
        if (todos.isEmpty()) Text(if (v.fotos.any { it.analizada }) "El análisis de la fachada no encontró grietas, humedad ni acero a la vista. Si usted ve alguno, llénelo abajo."
            else "Primero analice la fachada (paso 3): el modelo busca grietas, humedad y acero, y al confirmarlos esta zona se llena sola.", fontSize = 13.sp)
        else {
            Text("El análisis encontró: " + listOfNotNull(
                todos.count { it.tipo == "grieta" }.takeIf { it > 0 }?.let { "$it grieta(s)" },
                todos.count { it.tipo == "humedad" }.takeIf { it > 0 }?.let { "$it mancha(s) de humedad" },
                todos.count { it.tipo != "grieta" && it.tipo != "humedad" }.takeIf { it > 0 }?.let { "$it zona(s) de acero" }).joinToString(", ") + ".",
                fontSize = 14.sp, fontWeight = FontWeight.Bold, color = AZUL)
            val faltan = Hallazgos.pendientes(v)
            Text(if (faltan > 0) "Confírmelos en la foto ($faltan sin decidir): las respuestas de abajo se llenan solas." else "✓ Todos revisados: las respuestas de abajo ya salen de lo que confirmó.", fontSize = 13.sp)
            if (alHallazgos != null) Button(onClick = alHallazgos, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text("Revisar los daños en la foto") }
        }
    }
    // en el croquis, lo principal es elegir el modelo; los números quedan plegados
    val croquis = s.datos.any { it.tipo == Reglas.Tipo.MUROS }
    var ajustar by rememberSaveable(s.titulo) { mutableStateOf(false) }
    if (croquis) {
        SelectorTipologia(r, alCambiar)
        OutlinedButton(onClick = { ajustar = !ajustar }, modifier = Modifier.fillMaxWidth()) {
            Text(if (ajustar) "▲ Ocultar las medidas" else "▼ Ajustar medidas y muros (opcional)")
        }
    }
    // cada pregunta en su propio cuadro (16-dic): antes todo iba en un solo bloque y se confundían
    // 17-dic: lo de detalle va plegado al final (si falta, el índice sale como rango)
    val extras = s.datos.filter { Reglas.esExtra(it.clave, r) }
    var mas by rememberSaveable(s.titulo + "_mas") { mutableStateOf(false) }
    (Reglas.principales(s, r) + if (mas) extras else emptyList()).filter { !croquis || ajustar || it.tipo == Reglas.Tipo.OPCIONES }.forEach { d ->
        GRUPO[d.clave]?.let { Text(it, fontWeight = FontWeight.Bold, fontSize = 16.sp, color = AZUL, modifier = Modifier.padding(top = 8.dp)) }
        Column(Modifier.fillMaxWidth().background(Color(0xFFF7F9FB), RoundedCornerShape(12.dp))
        .border(1.dp, Color(0xFFDDE3EA), RoundedCornerShape(12.dp)).padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        when (d.tipo) {
            Reglas.Tipo.MUROS -> EditorMuros(r, alCambiar)
            Reglas.Tipo.NUMERO -> Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                EsquemaPregunta(d.clave)
                val entero = d.clave in setOf("IV_P3_N", "A4", "A4b")
                OutlinedTextField(
                    value = r[d.clave] ?: "",
                    onValueChange = { n -> if (Regex(if (entero) "^\\d{0,3}$" else "^\\d{0,4}([.,]\\d{0,2})?$").matches(n)) alCambiar(d.clave, n) },
                    label = { Text(d.etiqueta + if (d.unidad.isNotEmpty()) "  (${d.unidad})" else "") }, placeholder = { Text(if (entero) "0" else "0,00") },
                    supportingText = Ayudas.de(d).takeIf { it.isNotEmpty() }?.let { t -> ({ Text(t, fontSize = 13.sp) }) },
                    singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = if (entero) KeyboardType.Number else KeyboardType.Decimal), modifier = Modifier.fillMaxWidth())
                // lo que la app calcula sola a partir de los metros
                when (d.clave) {
                    "IV_P7_AB_F" -> Reglas.abiertoPct(r)?.let { Text("= %.0f %% del área del 1.er piso sin muros".format(it), fontSize = 13.sp, fontWeight = FontWeight.Bold, color = AZUL) }
                        ?: if (!r["IV_P7_AB_A"].isNullOrBlank()) Text("Para calcular el % falta el área techada (zona Planta del 1.er piso) o los lados a y b.", fontSize = 12.sp, color = AVISO) else Unit
                    "IV_P7_HT" -> Reglas.torrePct(r)?.let { Text("T ÷ H = %.0f %%".format(it), fontSize = 13.sp, fontWeight = FontWeight.Bold, color = AZUL) }
                    "IV_P11_ANCHO" -> androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        (listOf("Sin grietas" to "0") + ANCHOS_GRIETA).forEach { (texto, mm) ->
                            FilterChip(selected = r[d.clave] == mm, onClick = { alCambiar(d.clave, mm) }, label = { Text(texto, fontSize = 12.sp) })
                        }
                    }
                    "IV_P7_RET" -> Indice.num(r, "IV_P7_RET")?.let { m -> Indice.num(r, "IV_P6_MENOR")?.takeIf { it > 0 }?.let { a -> Text("= %.0f %% del lado menor".format(100 * m / a), fontSize = 13.sp, fontWeight = FontWeight.Bold, color = AZUL) } }
                    else -> Unit
                }
            }
            Reglas.Tipo.OPCIONES -> OpcionesMetodo(d, r[d.clave]) { o -> alCambiar(d.clave, if (r[d.clave] == o) "" else o) }
            Reglas.Tipo.VARIAS -> VariasMetodo(d, r[d.clave].orEmpty()) { nuevo ->
                alCambiar(d.clave, nuevo)
                if (d.clave == "IV_P11_TIPOS") alCambiar("IV_P11_DIAG", Reglas.diagonalDe(nuevo) ?: "")   // el sistema lo convierte en Sí/No
            }
        }
        if (d.clave == "IV_P4_TERRENO") {
            val mapa = r["IV_GEO_TERRENO"].orEmpty()
            if (mapa.isNotEmpty()) Column {
                Text("Según el mapa geológico (GPS): $mapa. " + limpiarTexto(r["IV_GEO_TEXTO"].orEmpty()), fontSize = 12.sp, color = Color(0xFF44505C))
                if (!r[d.clave].isNullOrEmpty() && r[d.clave] != mapa) {
                    Text("⚠ Usted eligió «${r[d.clave]}», distinto de lo que dice el mapa ($mapa). Anote en observaciones por qué.", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = AVISO)
                    OutlinedButton(onClick = { alCambiar(d.clave, mapa) }) { Text("Volver a lo del mapa: $mapa") }
                }
            }
        }
        if (d.clave == "IV_P4_P") {
            if (traerPendiente != null) OutlinedButton(onClick = traerPendiente) { Text(if (v.lat == null) "Traer pendiente y geología del mapa (falta la ubicación)" else "Traer pendiente y geología del mapa (necesita internet)") }
            r["IV_P4_FUENTE"]?.takeIf { it.isNotEmpty() }?.let { Text(limpiarTexto(it), fontSize = 11.sp, color = Color.Gray) }
        }
    } }
    if (extras.isNotEmpty() && (!croquis || ajustar || extras.any { it.tipo == Reglas.Tipo.OPCIONES })) OutlinedButton(onClick = { mas = !mas }, modifier = Modifier.fillMaxWidth()) {
        Text(if (mas) "▲ Ocultar el detalle" else "▼ Más detalle (opcional · ${extras.size} dato${if (extras.size > 1) "s" else ""})")
    }
}

/** Croquis del 1.er piso: lista de muros (dirección, largo, espesor, confinado). */
@Composable
private fun EditorMuros(r: Map<String, String>, alCambiar: (String, String) -> Unit) {
    val muros = Reglas.muros(r)
    var dir by remember { mutableStateOf("X") }
    var largo by remember { mutableStateOf("") }
    var esp by remember { mutableStateOf("13") }
    var conf by remember { mutableStateOf("Sí") }
    Text("Muros del 1.er piso", fontSize = 15.sp, fontWeight = FontWeight.Bold)
    EsquemaPregunta("IV_MUROS")
    Text("Anote también los que no resisten (sin columnas, cortos, tabiques) con «Confinado: No»: pesan, pero no suman resistencia.", fontSize = 12.sp, color = Color.Gray)
    Text("X = paralelo a la fachada, Y = perpendicular. Confinado (E.070): columnas a los dos lados, separadas 5 m o menos, y viga arriba.", fontSize = 12.sp, color = Color.Gray)
    if (muros.any { it.confinado == "Sí" && it.largo > 5 }) Text("Hay un muro confinado de más de 5 m: si tiene columna en medio, anótelo como dos muros; si no, márquelo como no confinado.", fontSize = 12.sp, color = AVISO)
    muros.forEachIndexed { i, m ->
        Row(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(10.dp)).padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Text("Muro ${i + 1} · ${if (m.dir == "X") "paralelo a la fachada" else "perpendicular a la fachada"} · %.2f m de largo × %.0f cm de espesor · confinado: ${m.confinado}".format(m.largo, m.espesorCm), fontSize = 14.sp, modifier = Modifier.weight(1f))
            TextButton(onClick = { alCambiar("IV_MUROS", Reglas.murosTexto(muros.filterIndexed { k, _ -> k != i })) }) { Text("Quitar") }
        }
    }
    if (muros.isNotEmpty()) {
        val x = muros.filter { it.dir == "X" }.sumOf { it.largo }; val y = muros.filter { it.dir == "Y" }.sumOf { it.largo }
        Text("Total: X %.1f m · Y %.1f m".format(x, y), fontSize = 12.sp, color = AZUL)
    }
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
        listOf("X", "Y").forEach { d -> FilterChip(selected = dir == d, onClick = { dir = d }, label = { Text(d) }) }
        OutlinedTextField(largo, { largo = it.filter { c -> c.isDigit() || c == '.' || c == ',' } }, label = { Text("Largo m") }, singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.weight(1f))
        OutlinedTextField(esp, { esp = it.filter { c -> c.isDigit() } }, label = { Text("cm") }, singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.width(72.dp))
    }
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("Confinado:", fontSize = 13.sp)
        listOf("Sí", "No", "?").forEach { c -> FilterChip(selected = conf == c, onClick = { conf = c }, label = { Text(c) }) }
        Spacer(Modifier.weight(1f))
        Button(onClick = {
            val l = largo.replace(',', '.').toDoubleOrNull(); val t = esp.toDoubleOrNull()
            if (l != null && l > 0 && t != null && t > 0) { alCambiar("IV_MUROS", Reglas.murosTexto(muros + Reglas.Muro(dir, l, t, conf))); largo = "" }
        }) { Text("+ Agregar") }
    }
}
