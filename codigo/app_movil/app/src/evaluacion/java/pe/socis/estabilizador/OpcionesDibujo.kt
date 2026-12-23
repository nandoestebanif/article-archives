package pe.socis.estabilizador

import android.graphics.BitmapFactory
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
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

/** Dibujo de assets/opciones/<nombre>.png, o null si esa opción no tiene. */
@Composable
private fun dibujo(nombre: String) = LocalContext.current.let { ctx ->
    remember(nombre) { runCatching { ctx.assets.open("opciones/$nombre.png").use { BitmapFactory.decodeStream(it) }.asImageBitmap() }.getOrNull() }
}

/** Pregunta de opciones: tarjetas con dibujo cuando lo hay; si no, los botones de siempre con un esquema de la pregunta. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun OpcionesMetodo(d: Reglas.Dato, valor: String?, alElegir: (String) -> Unit) {
    val nose = dibujo("nose")
    val dibujos = d.opciones.indices.map { dibujo("${d.clave}_$it") ?: if (d.opciones[it].startsWith("No se")) nose else null }
    val ladrillo = d.clave in setOf("IV_P2_U", "IV_PC_U", "IV_PU_U")     // estas ofrecen además el ladrillo en 3D
    val hay = ladrillo || d.opciones.indices.any { dibujo("${d.clave}_$it") != null }
    var ver3d by remember { mutableStateOf<TipoLadrillo?>(null) }
    ver3d?.let { VentanaLadrillo3D(it) { ver3d = null } }
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(d.etiqueta, fontSize = 15.sp, fontWeight = FontWeight.Bold)
        Ayudas.de(d).takeIf { it.isNotEmpty() }?.let { Text(it, fontSize = 13.sp, color = Color(0xFF44505C)) }
        EsquemaPregunta(d.clave)
        if (!hay) {
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally)) {
                d.opciones.forEach { o -> FilterChip(selected = valor == o, onClick = { alElegir(o) }, label = { Text(o, fontSize = 14.sp) }, modifier = Modifier.heightIn(min = 40.dp)) }
            }
        } else {
            d.opciones.indices.chunked(2).forEach { par ->          // dos por fila: los dibujos de opción son simples (16-dic)
                Row(Modifier.fillMaxWidth().height(IntrinsicSize.Max), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    par.forEach { i ->
                        val o = d.opciones[i]; val elegida = valor == o
                        Card(Modifier.weight(1f).fillMaxHeight().clickable { alElegir(o) },
                            shape = RoundedCornerShape(12.dp), border = BorderStroke(if (elegida) 3.dp else 1.dp, if (elegida) AZUL else Color(0xFFD0D6DE)),
                            colors = CardDefaults.cardColors(containerColor = if (elegida) Color(0xFFE3F0FB) else Color.White)) {
                            Column(Modifier.fillMaxSize().padding(6.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                                // dibujo de la lámina (16-dic); si no hay, el ladrillo en 3D
                                val tl = if (ladrillo) tipoLadrilloDe(o) else null
                                dibujos[i]?.let { Image(it, o, Modifier.fillMaxWidth().aspectRatio(1.5f), contentScale = ContentScale.Fit) }
                                    ?: tl?.let { Ladrillo3D(it, Modifier.fillMaxWidth().aspectRatio(1.5f), interactivo = false, giroInicial = if (it == TipoLadrillo.PANDERETA || it == TipoLadrillo.MEZCLADAS) -52f else -35f) }
                                Text((if (elegida) "✓ " else "") + o, fontSize = 13.sp, textAlign = TextAlign.Center, color = Color(0xFF17222D),
                                    fontWeight = if (elegida) FontWeight.Bold else FontWeight.Normal)
                                if (ladrillo) tipoLadrilloDe(o)?.let { tl -> TextButton(onClick = { ver3d = tl }) { Text("Ver en 3D", fontSize = 13.sp) } }
                            }
                        }
                    }
                    if (par.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        }
    }
}

/** Datos nuevos que usan el dibujo de uno anterior. */
private val ALIAS = mapOf("IV_P7_AB_A" to "IV_P7_ABIERTO", "IV_P7_T" to "IV_P7_TORRE", "IV_P8_S" to "IV_P8_L", "IV_P11_TIPOS" to "IV_P11_DIAG")

/** Pregunta de «marque todas las que vea»: el valor es una lista separada por comas. «Ninguna» borra las demás. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun VariasMetodo(d: Reglas.Dato, valor: String, alCambiar: (String) -> Unit) {
    val marcadas = valor.split(',').map { it.trim() }.filter { it.isNotEmpty() }.toSet()
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(d.etiqueta, fontSize = 15.sp, fontWeight = FontWeight.Bold)
        Ayudas.de(d).takeIf { it.isNotEmpty() }?.let { Text(it, fontSize = 13.sp, color = Color(0xFF44505C)) }
        EsquemaPregunta(d.clave)
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally)) {
            d.opciones.forEach { o ->
                val sel = o in marcadas
                FilterChip(selected = sel, modifier = Modifier.heightIn(min = 44.dp), label = { Text((if (sel) "✓ " else "") + o, fontSize = 14.sp) }, onClick = {
                    val nuevo = when {
                        o == "Ninguna" -> if (sel) emptySet() else setOf("Ninguna")
                        sel -> marcadas - o
                        else -> marcadas - "Ninguna" + o
                    }
                    alCambiar(d.opciones.filter { it in nuevo }.joinToString(", "))
                })
            }
        }
    }
}

/** Qué vista muestra cada esquema, para que no se confunda planta con frente (pedido del 16-dic). */
private val VISTA = mapOf<String, String>(
    // los dibujos nuevos (16-dic) ya traen la vista escrita
)

/** Esquema q_<clave>.png (si existe) para una pregunta cualquiera, con el nombre de la vista debajo. */
@Composable
fun EsquemaPregunta(clave: String) {
    val c = ALIAS[clave] ?: clave
    dibujo("q_$c")?.let {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            Image(it, null, Modifier.fillMaxWidth().aspectRatio(1.5f), contentScale = ContentScale.Fit)
            VISTA[c]?.let { t -> Text(t, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF5C6B7A), textAlign = TextAlign.Center) }
        }
    }
}
