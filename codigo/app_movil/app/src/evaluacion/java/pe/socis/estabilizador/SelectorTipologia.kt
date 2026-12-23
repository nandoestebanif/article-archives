package pe.socis.estabilizador

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@Composable
private fun Plano(ruta: String, modifier: Modifier) {
    val ctx = LocalContext.current
    val img = remember(ruta) { runCatching { ctx.assets.open(ruta).use { BitmapFactory.decodeStream(it) }.asImageBitmap() }.getOrNull() }
    if (img != null) Image(img, null, modifier, contentScale = ContentScale.Fit) else Text("Lámina no disponible", fontSize = 12.sp, color = Color.Gray)
}

/** Pestañas por piso (1.er piso, típico, último, frente): una lámina grande a la vez, con su resumen. Tocar la lámina la amplía. */
@Composable
fun LaminasPorPiso(t: Tipologia, alto: Int, ampliar: (String) -> Unit) {
    val pisos = t.pisosConImagen()
    var k by remember(t.modelo) { mutableStateOf(0) }
    val p = pisos[k.coerceIn(0, pisos.size - 1)]
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        pisos.forEachIndexed { i, x -> FilterChip(selected = i == k, onClick = { k = i }, label = { Text(x.titulo.substringBefore(" ("), fontSize = 12.sp) }) }
    }
    // solo el croquis: sin título de piso ni resumen (pedido de campo 16-dic: «para que no se confundan»)
    Plano(p.ruta, Modifier.fillMaxWidth().height(alto.dp).clickable { ampliar(p.ruta) })
    Text("Toque el croquis para ampliarlo.", fontSize = 12.sp, color = Color(0xFF44505C))
}

/** Botón "Elegir el modelo que más se parece" + galería de croquis. Al elegir, carga sus datos en la ficha. */
@Composable
fun SelectorTipologia(r: Map<String, String>, alCambiar: (String, String) -> Unit) {
    var abierto by remember { mutableStateOf(false) }
    var porConfirmar by remember { mutableStateOf<Tipologia?>(null) }
    var ver by remember { mutableStateOf<String?>(null) }
    val elegido = Tipologia.de(r["IV_TIPOLOGIA"])

    fun cargar(t: Tipologia) {
        if (t.altura.isEmpty()) alCambiar("IV_P3_H", "")          // no dejar la altura de un modelo anterior
        t.respuestas().forEach { (k, v) -> alCambiar(k, v) }
        abierto = false
    }

    Text("Elija el modelo que más se parece", fontWeight = FontWeight.Bold, fontSize = 16.sp)
    if (elegido == null || abierto) {
        Text("Deslice para ver los ${Tipologia.TODAS.size}. Son modelos generales: compare la forma, el ancho y los pisos.", fontSize = 12.sp)
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Tipologia.TODAS.forEach { t ->
                Card(Modifier.width(300.dp)) {
                    Column(Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("${t.nombre} · ${t.pisos} pisos", fontWeight = FontWeight.Bold)
                        Text("aprox. ${t.menor} × ${t.mayor} m · techo del 1.er piso ${t.areaTechada} m²", fontSize = 12.sp)
                        LaminasPorPiso(t, 240) { ver = it }
                        Button(onClick = { if (Reglas.muros(r).isEmpty() || elegido?.modelo == t.modelo) cargar(t) else porConfirmar = t }, modifier = Modifier.fillMaxWidth()) { Text("Usar este") }
                    }
                }
            }
        }
        if (elegido != null) OutlinedButton(onClick = { abierto = false }, modifier = Modifier.fillMaxWidth()) { Text("Dejar el ${elegido.nombre}") }
    } else {
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("✓ ${elegido.nombre} · ${elegido.pisos} pisos · aprox. ${elegido.menor} × ${elegido.mayor} m", fontWeight = FontWeight.Bold)
                LaminasPorPiso(elegido, 300) { ver = it }
                OutlinedButton(onClick = { abierto = true }, modifier = Modifier.fillMaxWidth()) { Text("Cambiar de modelo") }
            }
        }
    }
    porConfirmar?.let { t ->
        AlertDialog(onDismissRequest = { porConfirmar = null }, title = { Text("¿Reemplazar los muros?") },
            text = { Text("Ya hay muros anotados. Con el ${t.nombre} se reemplazan.") },
            confirmButton = { TextButton(onClick = { porConfirmar = null; cargar(t) }) { Text("Reemplazar") } },
            dismissButton = { TextButton(onClick = { porConfirmar = null }) { Text("Cancelar") } })
    }
    ver?.let { ruta ->
        Dialog(onDismissRequest = { ver = null }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(Modifier.fillMaxSize()) {
                Column(Modifier.padding(8.dp)) {
                    Plano(ruta, Modifier.weight(1f).fillMaxWidth())
                    Button(onClick = { ver = null }, modifier = Modifier.fillMaxWidth()) { Text("Cerrar") }
                }
            }
        }
    }
}
