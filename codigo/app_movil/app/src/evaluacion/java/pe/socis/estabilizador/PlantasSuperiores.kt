package pe.socis.estabilizador

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Láminas del piso típico y del último piso del modelo elegido (de Civil), para llenar los datos de esos pisos mirándolas. */
@Composable
fun PlantasSuperiores(r: Map<String, String>) {
    val t = Tipologia.de(r["IV_TIPOLOGIA"])
    if (t == null) { Text("Elija un modelo de vivienda arriba (Croquis) para ver las láminas del piso típico y del último piso.", fontSize = 13.sp, color = Color.Gray); return }
    val n = r["IV_P3_N"]?.toIntOrNull() ?: t.pisos
    val tipico = if (t.ultimoAzotea) (if (n <= 2) "piso 2" else "pisos 2 a $n") else if (n >= 3) (if (n == 3) "piso 2" else "pisos 2 a ${n - 1}") else null
    val ctx = LocalContext.current
    fun carga(ruta: String) = runCatching { ctx.assets.open(ruta).use { BitmapFactory.decodeStream(it) }.asImageBitmap() }.getOrNull()
    Text("${t.nombre} · $n pisos: " + (tipico?.let { "el piso típico es el $it; " } ?: "") +
        (if (t.ultimoAzotea) "el último nivel de la lámina es la azotea, que no es un piso habitable: no llene el último piso. " else "el último es el piso $n. ") +
        "Mire cada lámina y llene el área de muros confinados en X y en Y.", fontSize = 13.sp)
    Column(verticalArrangement = Arrangement.spacedBy(12.dp), modifier = Modifier.fillMaxWidth()) {
        listOfNotNull(tipico?.let { "Piso típico ($it)" to "tipologias/m${t.modelo}_tipico.png" }, (if (t.ultimoAzotea) "Azotea (no es un piso)" else "Último piso") to "tipologias/m${t.modelo}_ultimo.png").forEach { (titulo, ruta) ->
            val img = remember(ruta) { carga(ruta) }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(titulo, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                if (img != null) Image(img, titulo, Modifier.fillMaxWidth().heightIn(max = 340.dp), contentScale = ContentScale.Fit)
            }
        }
    }
}
