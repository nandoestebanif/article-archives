package pe.socis.estabilizador

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Ingreso: comprueba usuario y contraseña con el servidor. Sin señal se puede entrar igual y analizar después. */
@Composable
fun PantallaIngreso(servidor: String, alEntrar: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("socis_eval", android.content.Context.MODE_PRIVATE)
    val alcance = rememberCoroutineScope()
    var usuario by remember { mutableStateOf(Cliente.usuario) }
    var clave by remember { mutableStateOf("") }
    var aviso by remember { mutableStateOf("") }
    var probando by remember { mutableStateOf(false) }
    var verClave by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().background(FONDO).verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Spacer(Modifier.height(36.dp))
        MarcaSocis(88.dp)
        Text("Evaluación Sísmica V1", fontSize = 28.sp, fontWeight = FontWeight.Bold, color = AZUL)
        Text("Tamizaje de vulnerabilidad sísmica en viviendas de ladera", fontSize = 14.sp, color = Color(0xFF5C6B7A), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(usuario, { usuario = it.trim() }, singleLine = true, label = { Text("Usuario") },
            keyboardOptions = KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Email), modifier = Modifier.fillMaxWidth())
        OutlinedTextField(clave, { clave = it }, singleLine = true, label = { Text("Contraseña") },
            visualTransformation = if (verClave) androidx.compose.ui.text.input.VisualTransformation.None else PasswordVisualTransformation(),
            trailingIcon = { TextButton(onClick = { verClave = !verClave }) { Text(if (verClave) "Ocultar" else "Ver", fontSize = 13.sp) } },
            keyboardOptions = KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Password), modifier = Modifier.fillMaxWidth())
        Button(enabled = !probando && usuario.isNotEmpty() && clave.isNotEmpty(), modifier = Modifier.fillMaxWidth().height(52.dp), onClick = {
            probando = true; aviso = ""
            Cliente.usuario = usuario; Cliente.contrasena = clave
            alcance.launch {
                withContext(Dispatchers.IO) { runCatching { Cliente.probar(servidor) } }
                    .onSuccess { prefs.edit().putString("usuario", usuario).putString("contrasena", clave).remove("sin_conexion").apply(); alEntrar() }
                    .onFailure { Cliente.contrasena = ""; aviso = "No se pudo entrar. " + (if (it.message?.contains("incorrect") == true) "Usuario o contraseña incorrectos." else Ayudas.mensaje(it)) }
                probando = false
            }
        }) { Text(if (probando) "Entrando…" else "Entrar", fontSize = 17.sp) }
        if (aviso.isNotEmpty()) Text(aviso, fontSize = 13.sp, color = AVISO)
        OutlinedButton(onClick = { Cliente.usuario = ""; Cliente.contrasena = ""; prefs.edit().putBoolean("sin_conexion", true).apply(); alEntrar() }, modifier = Modifier.fillMaxWidth().height(48.dp)) { Text("Entrar sin conexión") }
        Text("Sin conexión puede llenar datos y tomar fotos. El análisis automático (paso 3) se hace después, cuando tenga señal.", fontSize = 13.sp, color = Color(0xFF44505C))
    }
}

/** Marca de la app: casa con una grieta, igual que el ícono. */
@Composable
fun MarcaSocis(tam: androidx.compose.ui.unit.Dp, fondo: Color = AZUL) {
    androidx.compose.foundation.Canvas(Modifier.size(tam).background(fondo, androidx.compose.foundation.shape.RoundedCornerShape(tam * 0.24f))) {
        val u = size.width / 108f
        fun p(x: Float, y: Float) = androidx.compose.ui.geometry.Offset(x * u, y * u)
        val casa = androidx.compose.ui.graphics.Path().apply { moveTo(54f * u, 27f * u); lineTo(82f * u, 50f * u); lineTo(82f * u, 78f * u); lineTo(26f * u, 78f * u); lineTo(26f * u, 50f * u); close() }
        drawPath(casa, Color.White)
        val techo = androidx.compose.ui.graphics.Path().apply { moveTo(54f * u, 22f * u); lineTo(88f * u, 50f * u); lineTo(82f * u, 54f * u); lineTo(54f * u, 31f * u); lineTo(26f * u, 54f * u); lineTo(20f * u, 50f * u); close() }
        drawPath(techo, Color(0xFF7FD8A6))
        drawRect(AZUL, p(48f, 60f), androidx.compose.ui.geometry.Size(12f * u, 18f * u))
        val g = androidx.compose.ui.graphics.Path().apply { moveTo(70f * u, 50f * u); lineTo(66f * u, 58f * u); lineTo(71f * u, 63f * u); lineTo(67f * u, 71f * u) }
        drawPath(g, Color(0xFFE8A317), style = androidx.compose.ui.graphics.drawscope.Stroke(2.6f * u, cap = androidx.compose.ui.graphics.StrokeCap.Round, join = androidx.compose.ui.graphics.StrokeJoin.Round))
    }
}
