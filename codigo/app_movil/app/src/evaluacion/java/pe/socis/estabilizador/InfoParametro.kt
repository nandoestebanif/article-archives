package pe.socis.estabilizador

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** «ⓘ»: qué mide el parámetro y cuánto vale cada clase en el método (puntos × peso). */
@Composable
fun InfoParametro(n: Int, cerrar: () -> Unit) {
    val p = Indice.PARAMETROS.firstOrNull { it.n == n } ?: return
    AlertDialog(onDismissRequest = cerrar, confirmButton = { TextButton(onClick = cerrar) { Text("Cerrar") } },
        title = { Text("P$n · ${p.nombre}", fontSize = 17.sp) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(p.ayuda, fontSize = 14.sp)
                Text("Cada clase suma puntos al índice: puntos × peso (peso de este parámetro: ${"%.2f".format(java.util.Locale.US, p.peso)}).", fontSize = 12.sp, color = androidx.compose.ui.graphics.Color.Gray)
                p.criterios.forEachIndexed { i, texto ->
                    val pts = p.k[i]
                    Text("Clase ${"ABCD"[i]} · $pts puntos × ${"%.2f".format(java.util.Locale.US, p.peso)} = ${"%.2f".format(java.util.Locale.US, pts * p.peso)}", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    Text(texto, fontSize = 13.sp)
                }
            }
        })
}
