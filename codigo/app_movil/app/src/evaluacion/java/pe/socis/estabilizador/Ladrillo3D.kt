package pe.socis.estabilizador

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.*

/** Ladrillos en 3D que se giran con el dedo. Medidas aproximadas en cm: largo × ancho × alto. */
enum class TipoLadrillo(val titulo: String, val medidas: String, val texto: String) {
    INDUSTRIAL("Sólido industrial (King Kong 18 huecos)", "24 × 13 × 9 cm",
        "Hecho en fábrica: caras lisas, color parejo y tamaño igual. Tiene huecos verticales (de arriba hacia abajo), pero ocupan menos del 30 % de la cara de asiento: por eso la E.070 (art. 3.26) lo cuenta como SÓLIDO. Es el de los muros portantes."),
    ARTESANAL("Sólido artesanal", "aprox. 22–24 × 12 × 8 cm",
        "Hecho a mano o en horno artesanal: macizo, sin huecos, con tamaños y colores distintos entre piezas y caras irregulares. Según la E.070 (Tabla 2), en zona 4 solo se permite en muros portantes de hasta 2 pisos."),
    PANDERETA("Hueca o tubular (pandereta)", "aprox. 23 × 12 × 9 cm",
        "Tubular: huecos cuadrados que atraviesan el ladrillo a lo largo (paralelos a la cara de asiento) y rayas en todas sus caras. Se ven en el borde del muro. Según la E.070 (Tabla 2), en zona 4 NO se permite en muros portantes. Sirve solo para tabiques."),
    MEZCLADAS("Unidades mezcladas", "sólido y pandereta en el mismo muro",
        "Un mismo muro con ladrillo sólido en unas hileras y pandereta en otras (o en otro piso). El muro es tan débil como su peor unidad."),
}

private data class V3(val x: Float, val y: Float, val z: Float)
private class Poligono(val pts: List<V3>, val n: V3, val color: Color, val borde: Boolean = true, val extraZ: Float = 0f)

private fun caja(cx: Float, cy: Float, cz: Float, l: Float, a: Float, w: Float, base: Color, huecos: Boolean, manchas: Boolean): List<Poligono> {
    val hx = l / 2; val hy = a / 2; val hz = w / 2
    fun p(sx: Int, sy: Int, sz: Int) = V3(cx + sx * hx, cy + sy * hy, cz + sz * hz)
    val out = mutableListOf<Poligono>()
    // caras: +x/-x (cabeceras), +y/-y (arriba/abajo), +z/-z (frente/atrás)
    out += Poligono(listOf(p(1, -1, -1), p(1, 1, -1), p(1, 1, 1), p(1, -1, 1)), V3(1f, 0f, 0f), base)
    out += Poligono(listOf(p(-1, -1, 1), p(-1, 1, 1), p(-1, 1, -1), p(-1, -1, -1)), V3(-1f, 0f, 0f), base)
    out += Poligono(listOf(p(-1, 1, -1), p(-1, 1, 1), p(1, 1, 1), p(1, 1, -1)), V3(0f, 1f, 0f), base)
    out += Poligono(listOf(p(-1, -1, 1), p(-1, -1, -1), p(1, -1, -1), p(1, -1, 1)), V3(0f, -1f, 0f), base)
    out += Poligono(listOf(p(-1, -1, 1), p(1, -1, 1), p(1, 1, 1), p(-1, 1, 1)), V3(0f, 0f, 1f), base)
    out += Poligono(listOf(p(1, -1, -1), p(-1, -1, -1), p(-1, 1, -1), p(1, 1, -1)), V3(0f, 0f, -1f), base)
    val hueco = Color(0xFF572E22); val raya = Color(0x55000000)
    if (huecos) {
        // pandereta (tubular): 2 × 3 huecos CUADRADOS que atraviesan el ladrillo a lo largo (se ven en las cabeceras)
        for (sx in listOf(1, -1)) for (fila in 0..1) for (col in 0..2) {
            val yy = cy + (fila - 0.5f) * a * 0.46f; val zz = cz + (col - 1f) * w * 0.3f
            val m = min(w * 0.12f, a * 0.17f)
            out += Poligono(listOf(V3(cx + sx * (hx + 0.02f), yy - m, zz - m), V3(cx + sx * (hx + 0.02f), yy + m, zz - m),
                V3(cx + sx * (hx + 0.02f), yy + m, zz + m), V3(cx + sx * (hx + 0.02f), yy - m, zz + m)), V3(sx.toFloat(), 0f, 0f), hueco, borde = false, extraZ = 8f)
        }
        // rayas a lo largo en todas las caras largas (como el ladrillo real)
        for (k in 1..7) {
            val f = -1f + k * 0.25f
            out += Poligono(listOf(V3(cx - hx, cy + f * hy - 0.12f, cz + hz + 0.02f), V3(cx + hx, cy + f * hy - 0.12f, cz + hz + 0.02f),
                V3(cx + hx, cy + f * hy + 0.12f, cz + hz + 0.02f), V3(cx - hx, cy + f * hy + 0.12f, cz + hz + 0.02f)), V3(0f, 0f, 1f), raya, borde = false, extraZ = 8f)
            out += Poligono(listOf(V3(cx - hx, cy + hy + 0.02f, cz + f * hz - 0.12f), V3(cx + hx, cy + hy + 0.02f, cz + f * hz - 0.12f),
                V3(cx + hx, cy + hy + 0.02f, cz + f * hz + 0.12f), V3(cx - hx, cy + hy + 0.02f, cz + f * hz + 0.12f)), V3(0f, 1f, 0f), raya, borde = false, extraZ = 8f)
        }
    }
    if (manchas) {                                                   // grumos y manchas de hornada (fijos, no cambian al girar)
        val rnd = java.util.Random(7)
        repeat(45) {
            val u = rnd.nextFloat() * 2 - 1; val v = rnd.nextFloat() * 2 - 1; val tam = 0.35f + rnd.nextFloat() * 0.5f
            val c = if (rnd.nextBoolean()) Color(0xFF6B2E1F) else Color(0xFFD9A07A)
            fun mancha(f: (Float) -> V3, n: V3) { out += Poligono((0 until 6).map { k -> val t = k * 60f * PI.toFloat() / 180f; f(t) }, n, c, borde = false, extraZ = 8f) }
            when (it % 3) {
                0 -> mancha({ t -> V3(cx + u * hx * 0.9f + tam * cos(t), cy + v * hy * 0.9f + tam * sin(t), cz + hz + 0.02f) }, V3(0f, 0f, 1f))
                1 -> mancha({ t -> V3(cx + u * hx * 0.9f + tam * cos(t), cy + hy + 0.02f, cz + v * hz * 0.9f + tam * sin(t)) }, V3(0f, 1f, 0f))
                else -> mancha({ t -> V3(cx + hx + 0.02f, cy + u * hy * 0.9f + tam * cos(t), cz + v * hz * 0.9f + tam * sin(t)) }, V3(1f, 0f, 0f))
            }
        }
    }
    return out
}

/** King Kong industrial de 18 huecos: huecos VERTICALES (3 × 6) que se ven arriba y abajo; ocupan menos del 30 %, por eso la norma lo cuenta como sólido. */
private fun huecosVerticales(cx: Float, cy: Float, cz: Float, l: Float, a: Float, w: Float): List<Poligono> {
    val out = mutableListOf<Poligono>()
    val m = min(l / 22f, w / 12f)
    for (sy in listOf(1, -1)) for (fila in 0..2) for (col in 0..5) {
        val xx = cx + (col - 2.5f) * l * 0.15f; val zz = cz + (fila - 1f) * w * 0.28f; val yy = cy + sy * (a / 2 + 0.02f)
        out += Poligono(listOf(V3(xx - m, yy, zz - m), V3(xx + m, yy, zz - m), V3(xx + m, yy, zz + m), V3(xx - m, yy, zz + m)),
            V3(0f, sy.toFloat(), 0f), Color(0xFF572E22), borde = false, extraZ = 8f)
    }
    return out
}

private fun escena(t: TipoLadrillo): List<Poligono> = when (t) {
    TipoLadrillo.INDUSTRIAL -> caja(0f, 0f, 0f, 24f, 9f, 13f, Color(0xFFDB7954), false, false) + huecosVerticales(0f, 0f, 0f, 24f, 9f, 13f)
    TipoLadrillo.ARTESANAL -> caja(0f, 0f, 0f, 23f, 8f, 12f, Color(0xFFD27350), false, true)
    TipoLadrillo.PANDERETA -> caja(0f, 0f, 0f, 23f, 9f, 12f, Color(0xFFE08A60), true, false)
    TipoLadrillo.MEZCLADAS -> caja(-8f, -4.5f, 0f, 24f, 9f, 13f, Color(0xFFDB7954), false, false) + huecosVerticales(-8f, -4.5f, 0f, 24f, 9f, 13f) +
        caja(8f, 4.5f, 0f, 23f, 9f, 12f, Color(0xFFE08A60), true, false)
}

/** Lienzo con el ladrillo; se gira arrastrando. */
@Composable
fun Ladrillo3D(tipo: TipoLadrillo, modifier: Modifier = Modifier, interactivo: Boolean = true, giroInicial: Float = -35f) {
    var giro by remember { mutableStateOf(giroInicial) }
    var inclina by remember { mutableStateOf(25f) }
    val polis = remember(tipo) { escena(tipo) }
    Canvas(if (!interactivo) modifier else modifier.pointerInput(Unit) { detectDragGestures { _, d -> giro += d.x * 0.6f; inclina = (inclina - d.y * 0.5f).coerceIn(-80f, 80f) } }) {
        val ya = giro * PI.toFloat() / 180f; val pa = inclina * PI.toFloat() / 180f
        fun rot(p: V3): V3 {
            val x1 = p.x * cos(ya) + p.z * sin(ya); val z1 = -p.x * sin(ya) + p.z * cos(ya)           // giro alrededor del eje vertical
            val y2 = p.y * cos(pa) - z1 * sin(pa); val z2 = p.y * sin(pa) + z1 * cos(pa)               // inclinación
            return V3(x1, y2, z2)
        }
        val escala = size.width / (if (tipo == TipoLadrillo.MEZCLADAS) 46f else 32f); val ox = size.width / 2; val oy = size.height / 2
        val luz = V3(-0.35f, 0.8f, 0.5f).let { val m = sqrt(it.x * it.x + it.y * it.y + it.z * it.z); V3(it.x / m, it.y / m, it.z / m) }
        polis.map { p -> Triple(p, p.pts.map { rot(it) }, rot(p.n)) }
            .filter { (_, _, n) -> n.z > 0.01f }
            .sortedBy { (p, pts, _) -> pts.sumOf { it.z.toDouble() }.toFloat() / pts.size + p.extraZ }
            .forEach { (p, pts, n) ->
                val br = if (p.borde) 0.55f + 0.45f * max(0f, n.x * luz.x + n.y * luz.y + n.z * luz.z) else 1f
                val c = if (p.borde) Color(p.color.red * br, p.color.green * br, p.color.blue * br) else p.color
                val path = Path().apply { pts.forEachIndexed { i, q -> val x = ox + q.x * escala; val y = oy - q.y * escala; if (i == 0) moveTo(x, y) else lineTo(x, y) }; close() }
                drawPath(path, c)
                if (p.borde) drawPath(path, Color(0xFF2A1A12), style = Stroke(3.5f, join = androidx.compose.ui.graphics.StrokeJoin.Round))
            }
    }
}

/** Ventana con el ladrillo en 3D y su descripción. */
@Composable
fun VentanaLadrillo3D(tipo: TipoLadrillo, cerrar: () -> Unit) {
    AlertDialog(onDismissRequest = cerrar, confirmButton = { TextButton(onClick = cerrar) { Text("Cerrar") } },
        title = { Text(tipo.titulo, fontSize = 17.sp) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Ladrillo3D(tipo, Modifier.fillMaxWidth().height(230.dp), giroInicial = if (tipo == TipoLadrillo.PANDERETA || tipo == TipoLadrillo.MEZCLADAS) -52f else -35f)
                Text("Gire el ladrillo con el dedo. Medidas: ${tipo.medidas}.", fontSize = 12.sp, color = Color.Gray)
                Text(tipo.texto, fontSize = 14.sp)
            }
        })
}

fun tipoLadrilloDe(opcion: String): TipoLadrillo? = when (Reglas.RENOMBRES[opcion] ?: opcion) {
    Reglas.U_IND -> TipoLadrillo.INDUSTRIAL; Reglas.U_ART -> TipoLadrillo.ARTESANAL
    Reglas.U_HUE -> TipoLadrillo.PANDERETA; "Mezcladas" -> TipoLadrillo.MEZCLADAS; else -> null
}
