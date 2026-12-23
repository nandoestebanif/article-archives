package pe.socis.estabilizador

import android.content.Context
import android.net.Uri
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private enum class Fase { APUNTANDO, REVISANDO, ANALIZANDO, FICHA, AJUSTES }

/**
 * App de CAPTURA para la ingeniera: fotos para validar las medidas con wincha.
 * v0.4: tres niveles de exigencia (por defecto "Suave", a mano), movimiento medido como media y no como pico,
 * y nunca bloquea: siempre se puede "Tomar igual" y "Guardar igual" (queda anotado en el EXIF).
 */
@Composable
fun PantallaCaptura(sensor: SensorEstabilidad) {
    val ctx = LocalContext.current
    val alcance = rememberCoroutineScope()
    val prefs = remember { ctx.getSharedPreferences("socis", Context.MODE_PRIVATE) }

    var fase by remember { mutableStateOf(Fase.APUNTANDO) }
    var auto by remember { mutableStateOf(prefs.getBoolean("auto", true)) }
    var nivel by remember { mutableStateOf(runCatching { Nivel.valueOf(prefs.getString("nivel", "SUAVE")!!) }.getOrDefault(Nivel.SUAVE)) }
    var foto by remember { mutableStateOf<Uri?>(null) }
    var estadoFoto by remember { mutableStateOf(Estado()) }       // cómo estaba el celular en el momento del disparo
    var nitidez by remember { mutableStateOf<Nitidez?>(null) }
    var resultado by remember { mutableStateOf<Resultado?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var ip by remember { mutableStateOf(prefs.getString("ip", "192.168.1.10") ?: "") }
    var pared by remember { mutableStateOf(prefs.getString("pared", "") ?: "") }
    var wincha by remember { mutableStateOf("") }
    var guardadas by remember { mutableIntStateOf(0) }
    var buenas by remember { mutableIntStateOf(0) }
    var conLaptop by remember { mutableStateOf(prefs.getBoolean("laptop", false)) }
    LaunchedEffect(nivel) { Umbrales.nivel = nivel }

    fun registrar(): Boolean {
        val ok = foto?.let { escribirRegistro(ctx.contentResolver, it, estadoFoto, nitidez, pared, wincha) } ?: false
        if (ok) { guardadas++; if (estadoFoto.listo && nitidez?.buena == true) buenas++ }
        return ok
    }

    Box(Modifier.fillMaxSize()) {
        VisorCamara(
            sensor, carpeta = "SOCIS", activo = fase == Fase.APUNTANDO,
            titulo = (if (pared.isBlank()) "Sin pared asignada" else "Pared: $pared") + "  ·  guardadas $guardadas (bien tomadas $buenas)  ·  ${nivel.nombre}",
            auto = auto, onAuto = { auto = it; prefs.edit().putBoolean("auto", it).apply() },
            alTomar = { uri, est ->
                foto = uri; estadoFoto = est; nitidez = null; error = null; fase = Fase.REVISANDO
                alcance.launch { nitidez = withContext(Dispatchers.Default) { medirNitidez(ctx.contentResolver, uri) } }
            },
            extra = { TextButton(onClick = { fase = Fase.AJUSTES }) { Text("Ajustes", color = Color.White) } },
        )

        // ---- ajustes: nivel de exigencia y laptop
        if (fase == Fase.AJUSTES) {
            Card(Modifier.align(Alignment.Center).padding(20.dp).widthIn(max = 560.dp)) {
                Column(Modifier.padding(20.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    SelectorNivel(nivel) { nivel = it; prefs.edit().putString("nivel", it.name).apply() }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(conLaptop, { conLaptop = it; prefs.edit().putBoolean("laptop", it).apply() })
                        Text("Analizar en la laptop (modo prueba, mismo Wi-Fi)", fontSize = 13.sp)
                    }
                    if (conLaptop) OutlinedTextField(ip, { ip = it; prefs.edit().putString("ip", it).apply() }, label = { Text("IP de la laptop") }, singleLine = true)
                    Button(onClick = { fase = Fase.APUNTANDO }) { Text("Listo") }
                }
            }
        }

        // ---- revisión de la foto
        if (fase == Fase.REVISANDO || fase == Fase.ANALIZANDO) {
            Card(Modifier.align(Alignment.Center).padding(20.dp).widthIn(max = 600.dp)) {
                Column(Modifier.padding(18.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val n = nitidez
                    if (n == null) { Text("Revisando si la foto salió nítida…"); LinearProgressIndicator(Modifier.fillMaxWidth()) }
                    else {
                        val bien = n.buena && estadoFoto.listo
                        Text(n.mensaje, fontSize = 19.sp, fontWeight = FontWeight.Bold, color = if (n.buena) VERDE else ROJO)
                        Text(
                            "Al disparar: inclinación %.1f° · giro %.1f° · movimiento %.2f %s".format(
                                estadoFoto.inclinacion, estadoFoto.giro, estadoFoto.movimiento,
                                if (estadoFoto.listo) "✓" else "(fuera de la tolerancia ${nivel.nombre.lowercase()}: igual se puede guardar)"),
                            fontSize = 13.sp, color = if (estadoFoto.listo) VERDE else AMBAR
                        )
                        OutlinedTextField(pared, { pared = it; prefs.edit().putString("pared", it).apply() },
                            label = { Text("Pared / casa (p. ej. Mz B Lt 4 - frente)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(wincha, { wincha = it },
                            label = { Text("Medidas con wincha (opcional): col izq 45, muro 290, ladrillo 23…") }, modifier = Modifier.fillMaxWidth())
                        if (fase == Fase.ANALIZANDO) { Text("La laptop está corriendo el modelo híbrido…"); LinearProgressIndicator(Modifier.fillMaxWidth()) }
                        error?.let { Text(it, color = ROJO) }
                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedButton(onClick = { foto?.let { ctx.contentResolver.delete(it, null, null) }; fase = Fase.APUNTANDO }) { Text("Descartar y repetir") }
                            Button(enabled = fase == Fase.REVISANDO, colors = ButtonDefaults.buttonColors(containerColor = if (bien) VERDE else AMBAR), onClick = {
                                if (registrar()) { wincha = ""; fase = Fase.APUNTANDO } else error = "No se pudo escribir el registro en la foto"
                            }) { Text(if (bien) "Guardar y seguir" else "Guardar igual") }
                            if (conLaptop) Button(enabled = fase == Fase.REVISANDO, onClick = {
                                registrar(); fase = Fase.ANALIZANDO; error = null
                                alcance.launch {
                                    try {
                                        resultado = withContext(Dispatchers.IO) { analizarEnLaptop(ctx.contentResolver, foto!!, ip.trim()) }
                                        fase = Fase.FICHA
                                    } catch (ex: Exception) { error = "No se pudo conectar con la laptop: ${ex.message}"; fase = Fase.REVISANDO }
                                }
                            }) { Text("Analizar en laptop") }
                        }
                    }
                }
            }
        }

        // ---- ficha preliminar (solo modo laptop)
        if (fase == Fase.FICHA) resultado?.let { r ->
            Row(Modifier.fillMaxSize().background(Color(0xFFF4F4F2)).padding(12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                r.imagen?.let { Image(it.asImageBitmap(), null, Modifier.weight(1.4f).fillMaxHeight(), contentScale = ContentScale.Fit) }
                Column(Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Ficha preliminar (borrador)", fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    r.aviso?.let { Text(it, color = AMBAR, fontSize = 13.sp) }
                    r.filas.forEach { f ->
                        val c = when (f.estado) { "cumple" -> VERDE; "no cumple" -> ROJO; "dudoso" -> AMBAR; else -> Color.DarkGray }
                        Column(Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(8.dp)).padding(10.dp)) {
                            Row { Text(f.dato, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f)); Text(f.valor) }
                            if (f.estado.isNotEmpty()) Text(f.estado.uppercase(), color = c, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            if (f.nota.isNotEmpty()) Text(f.nota, fontSize = 12.sp, color = Color.Gray)
                        }
                    }
                    Button(onClick = { fase = Fase.APUNTANDO; resultado = null }) { Text("Nueva foto") }
                }
            }
        }
    }
}
