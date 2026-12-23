package pe.socis.estabilizador

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** 18-dic: una evaluación enviada al servidor, como la ve el administrador. prueba = null mientras no se decide. */
class EvalEquipo(val id: String, val categoria: String, val ivnMin: Double, val ivnMax: Double, val usuario: String, val fecha: String,
                 val direccion: String, val completa: Boolean, val prueba: Boolean?, val sugerida: Boolean) {
    companion object {
        fun de(o: JSONObject) = EvalEquipo(o.optString("id"), o.optString("categoria"), o.optDouble("ivn_min", 0.0), o.optDouble("ivn_max", 0.0),
            o.optString("usuario"), o.optString("fecha"), o.optString("direccion"), o.optBoolean("completa"),
            if (o.isNull("prueba") || !o.has("prueba")) null else o.optBoolean("prueba"), o.optBoolean("sugerida_prueba"))
    }
    val indice: String get() = if (ivnMax - ivnMin < 0.5) "%.0f".format(ivnMin) else "%.0f–%.0f".format(ivnMin, ivnMax)
}

/** Evaluaciones de todo el equipo (solo administrador): ver quién evaluó qué y separar las pruebas de las evaluaciones reales.
 *  Las marcadas como prueba no se pintan en el mapa ni se cuentan para el artículo. */
@Composable
fun TarjetaEquipo(servidor: String) {
    val alcance = rememberCoroutineScope()
    var lista by remember { mutableStateOf<List<EvalEquipo>?>(null) }
    var aviso by remember { mutableStateOf("") }
    var abierta by remember { mutableStateOf<EvalEquipo?>(null) }
    var filtro by remember { mutableStateOf("todas") }
    fun cargar() = alcance.launch {
        aviso = "consultando…"
        withContext(Dispatchers.IO) { runCatching { Cliente.evaluaciones(servidor) } }
            .onSuccess { js -> val a = js.getJSONArray("evaluaciones"); lista = (0 until a.length()).map { EvalEquipo.de(a.getJSONObject(it)) }; aviso = "" }
            .onFailure { aviso = if (it.message.orEmpty().contains("ruta desconocida")) "El servidor todavía no tiene esta función." else "✗ ${Ayudas.mensaje(it)}" }
    }
    fun marcar(e: EvalEquipo, prueba: Boolean?) = alcance.launch {
        withContext(Dispatchers.IO) { runCatching { Cliente.marcarPrueba(servidor, e.id, prueba) } }
            .onSuccess { lista = lista?.map { x -> if (x.id == e.id) EvalEquipo(x.id, x.categoria, x.ivnMin, x.ivnMax, x.usuario, x.fecha, x.direccion, x.completa, prueba, x.sugerida) else x } }
            .onFailure { aviso = "✗ ${Ayudas.mensaje(it)}" }
    }
    Tarjeta {
        Text("Evaluaciones del equipo (solo administrador)", fontWeight = FontWeight.Bold)
        Text("Marque cada una como real o prueba. Las pruebas no salen en el mapa ni cuentan en los resultados.", fontSize = 13.sp)
        OutlinedButton(onClick = { cargar() }) { Text(if (lista == null) "Ver evaluaciones" else "Actualizar") }
        lista?.let { ls ->
            val reales = ls.count { it.prueba == false }; val pruebas = ls.count { it.prueba == true }; val sin = ls.count { it.prueba == null }
            Text("${ls.size} en total · $reales reales · $pruebas pruebas · $sin sin decidir", fontSize = 13.sp, fontWeight = FontWeight.Bold)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                listOf("todas", "sin decidir", "reales", "pruebas").forEach { f -> FilterChip(selected = filtro == f, onClick = { filtro = f }, label = { Text(f) }) }
            }
            ls.filter { when (filtro) { "sin decidir" -> it.prueba == null; "reales" -> it.prueba == false; "pruebas" -> it.prueba == true; else -> true } }.forEach { e ->
                HorizontalDivider()
                Column(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                    Text("${e.categoria.ifEmpty { "sin clase" }} · índice ${e.indice}", fontWeight = FontWeight.Bold)
                    Text(listOf(e.direccion.ifEmpty { e.id }, e.usuario.ifEmpty { "inspector sin registrar" }, e.fecha).joinToString(" · "), fontSize = 12.sp)
                    if (e.prueba == null && e.sugerida) Text("Parece prueba: casi sin datos", fontSize = 12.sp, color = Color(0xFF5E35B1))
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        FilterChip(selected = e.prueba == false, onClick = { marcar(e, if (e.prueba == false) null else false) }, label = { Text("Real") })
                        FilterChip(selected = e.prueba == true, onClick = { marcar(e, if (e.prueba == true) null else true) }, label = { Text("Prueba") })
                        Spacer(Modifier.weight(1f))
                        TextButton(onClick = { abierta = e }) { Text("Ver") }
                    }
                }
            }
        }
        if (aviso.isNotEmpty()) Text(aviso, fontSize = 13.sp)
    }
    abierta?.let { e -> DialogoEvaluacion(servidor, e) { abierta = null } }
}

/** Lo esencial de la ficha que mandó el inspector: datos, clase por parámetro y alertas. */
@Composable
private fun DialogoEvaluacion(servidor: String, e: EvalEquipo, cerrar: () -> Unit) {
    var datos by remember { mutableStateOf<JSONObject?>(null) }
    var error by remember { mutableStateOf("") }
    LaunchedEffect(e.id) {
        withContext(Dispatchers.IO) { runCatching { Cliente.evaluacionCompleta(servidor, e.id) } }
            .onSuccess { datos = it }.onFailure { error = Ayudas.mensaje(it) }
    }
    AlertDialog(onDismissRequest = cerrar, confirmButton = { TextButton(onClick = cerrar) { Text("Cerrar") } },
        title = { Text("${e.categoria.ifEmpty { "sin clase" }} · índice ${e.indice}") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Inspector: ${e.usuario.ifEmpty { "sin registrar" }}", fontSize = 13.sp)
                Text("Enviada: ${e.fecha}", fontSize = 13.sp)
                Text("Código: ${e.id}", fontSize = 12.sp)
                val viv = datos?.optJSONObject("vivienda")
                when {
                    viv != null -> {
                        val r = viv.optJSONObject("respuestas")
                        val dir = viv.optString("nombre").ifEmpty { r?.optString("A2").orEmpty() }
                        if (dir.isNotEmpty()) Text("Dirección: $dir", fontSize = 13.sp)
                        Text("Fotos: ${viv.optJSONArray("fotos")?.length() ?: 0}", fontSize = 13.sp)
                        viv.optJSONObject("vulnerabilidad")?.let { vu ->
                            Text("Clase por parámetro", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 6.dp))
                            val cl = vu.optJSONObject("clases")
                            Indice.PARAMETROS.forEach { p ->
                                val c = cl?.optJSONObject("P${p.n}")
                                Text("P${p.n} ${p.nombre}: ${c?.optString("usada").orEmpty().ifEmpty { "sin dato" }}" + (if (c?.optBoolean("a_mano") == true) " (a mano)" else ""), fontSize = 12.sp)
                            }
                            if (vu.optInt("alertas") > 0) Text("Alertas: ${vu.optInt("alertas")}", fontSize = 13.sp)
                        }
                    }
                    error.isNotEmpty() -> Text(error, fontSize = 13.sp)
                    else -> Text("cargando…", fontSize = 13.sp)
                }
            }
        })
}
