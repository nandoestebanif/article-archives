package pe.socis.estabilizador

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

/** 17-dic («colores con un solo significado»): VERDE, AMBAR y ROJO son SOLO cumple / dudoso / no cumple (semáforo).
 *  Todo lo demás usa estos: */
val HECHO = Color(0xFF2F6FA8)       // listo, hecho, conectado, analizada
val AVISO = Color(0xFF6A4C93)       // notas, lo que falta, lo pendiente
val RESALTE = Color(0xFF00E5FF)     // lo marcado o elegido sobre la foto (marca, puntos, recorrido)

/** Aspecto de la app: un solo lugar para colores y formas. */
val TEMA_COLORES = lightColorScheme(
    primary = Color(0xFF17496E), onPrimary = Color.White,
    primaryContainer = Color(0xFFD7E8F6), onPrimaryContainer = Color(0xFF082C47),
    secondaryContainer = Color(0xFFD7E8F6), onSecondaryContainer = Color(0xFF082C47),
    background = Color(0xFFF3F5F8), surface = Color.White, surfaceVariant = Color(0xFFE9EDF2), outline = Color(0xFFC3CCD6),
)
val TEMA_FORMAS = Shapes(
    small = RoundedCornerShape(10.dp), medium = RoundedCornerShape(16.dp), large = RoundedCornerShape(20.dp),
)

/** Poppins en toda la app (pedido del usuario, 16-dic). Licencia OFL: se puede incluir en la app. */
val POPPINS = androidx.compose.ui.text.font.FontFamily(
    androidx.compose.ui.text.font.Font(R.font.poppins_regular, FontWeight.Normal),
    androidx.compose.ui.text.font.Font(R.font.poppins_medium, FontWeight.Medium),
    androidx.compose.ui.text.font.Font(R.font.poppins_semibold, FontWeight.SemiBold),
    androidx.compose.ui.text.font.Font(R.font.poppins_bold, FontWeight.Bold),
)

/** Letra más compacta: sin separación extra entre letras y con interlínea proporcional al tamaño (antes se veía "aireada"). */
private fun ajustado(e: androidx.compose.ui.text.TextStyle) = e.copy(fontFamily = POPPINS, letterSpacing = 0.sp, lineHeight = 1.32.em)
val TEMA_TIPOGRAFIA = Typography().let { t ->
    t.copy(bodyLarge = ajustado(t.bodyLarge), bodyMedium = ajustado(t.bodyMedium), bodySmall = ajustado(t.bodySmall),
        labelLarge = ajustado(t.labelLarge), labelMedium = ajustado(t.labelMedium), labelSmall = ajustado(t.labelSmall),
        titleLarge = ajustado(t.titleLarge), titleMedium = ajustado(t.titleMedium), titleSmall = ajustado(t.titleSmall),
        headlineLarge = ajustado(t.headlineLarge), headlineMedium = ajustado(t.headlineMedium), headlineSmall = ajustado(t.headlineSmall),
        displaySmall = ajustado(t.displaySmall))
}

/** Un paso del recorrido y cómo va. */
class PasoInfo(val destino: Destino, val titulo: String, val corto: String, val ayuda: String, val estado: String, val hecho: Boolean, val habilitado: Boolean = true)

fun pasosDe(v: Vivienda): List<PasoInfo> {
    val falta = Evaluar.faltanObligatorias(v, Paso.DATOS)
    val resp = Reglas.respondidosPrincipales(v.respuestas)
    val totalDatos = Reglas.totalPrincipales(v.respuestas)
    val analizables = v.fotos.filter { it.analizable }
    val analizadas = analizables.count { it.analizada }
    val pend = Evaluar.pendientesRevision(v)
    val hayModelo = v.fotos.any { it.analizada }
    val h = Evaluar.hallazgos(v)
    val iv = Indice.calcular(v.respuestas)
    val autorizado = v.respuestas["A0"] == "Sí"
    val fachada = v.fotos.any { it.toma == Toma.FRENTE }
    return listOf(
        PasoInfo(Destino.DATOS, "Datos de la vivienda", "1 · Vivienda", "Dirección, permiso y ubicación",
            if (falta.isEmpty()) "Completo" else "Falta: " + falta.joinToString { it.nombre }, falta.isEmpty()),
        PasoInfo(Destino.FOTOS, "Fotos", "2 · Fotos", "Fachada de frente con la marca",
            if (!autorizado) "Primero el permiso del propietario (paso 1)" else if (fachada) "${v.fotos.size} foto(s) · fachada lista" else "Falta la fachada",
            fachada, autorizado),
        // 16-dic: primero el análisis de la fachada y su revisión; de ahí salen datos del método (ancho de columnas, daños…)
        PasoInfo(Destino.ANALISIS, "Análisis automático", "3 · Análisis", "Los modelos revisan la foto",
            if (analizables.isEmpty()) "Sin fotos para analizar" else "$analizadas de ${analizables.size} analizadas",
            analizables.isNotEmpty() && analizadas == analizables.size),
        PasoInfo(Destino.REVISION, "Revisar y corregir", "4 · Revisión", "Confirme o corrija al modelo",
            if (!hayModelo) "Primero analice las fotos" else if (pend == 0) "Todo revisado" else "$pend por revisar", hayModelo && pend == 0, hayModelo),
        PasoInfo(Destino.INSPECTOR, "Datos del método", "5 · Datos del método", "Planta, terreno, materiales y daños",
            "$resp de $totalDatos datos" + if (Reglas.muros(v.respuestas).isEmpty()) " · falta el croquis" else "", resp >= totalDatos / 2 && Reglas.muros(v.respuestas).isNotEmpty()),
        PasoInfo(Destino.INDICE, "Vulnerabilidad", "6 · Vulnerabilidad", "11 parámetros",
            iv.categoria ?: "${iv.salida} · ${iv.pendientes.size} sin dato", iv.categoria != null),
        PasoInfo(Destino.FICHA, "Ficha final", "7 · Ficha final", "Resultado y PDF",
            if (!hayModelo && iv.categoria == null) "Se habilita al completar los pasos anteriores"
            else "${h.count { it.valor.estado == "problema" }} no cumple · ${h.count { it.valor.estado == "revisar" }} dudosos", false),
    )
}

@Composable
private fun Circulo(n: Int, hecho: Boolean, actual: Boolean, icono: androidx.compose.ui.graphics.vector.ImageVector) {
    val fondo = if (hecho) HECHO else if (actual) MaterialTheme.colorScheme.primary else Color(0xFFD5DCE4)
    val tinta = if (hecho || actual) Color.White else Color(0xFF51606F)
    // ícono del paso; el número queda en una pastilla chica (o ✓ si está listo)
    Box(Modifier.size(44.dp)) {
        Box(Modifier.size(40.dp).clip(CircleShape).background(fondo).align(Alignment.Center), contentAlignment = Alignment.Center) { Icono(icono, tinta, 22.dp) }
        Box(Modifier.size(18.dp).clip(CircleShape).background(Color.White).align(Alignment.BottomEnd), contentAlignment = Alignment.Center) {
            Text(if (hecho) "✓" else "$n", color = if (hecho) HECHO else Color(0xFF17222D), fontWeight = FontWeight.Bold, fontSize = 10.sp)
        }
    }
}

@Composable
fun PantallaVivienda(v: Vivienda, ir: (Destino) -> Unit, atras: () -> Unit, alDetalle: (() -> Unit)? = null) {
    val pasos = pasosDe(v)
    val hechos = pasos.dropLast(1).count { it.hecho }
    val siguiente = pasos.firstOrNull { !it.hecho && it.habilitado } ?: pasos.last()
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        Encabezado(v.nombre, v.id, atras)
        Column(Modifier.fillMaxWidth().background(AZUL).padding(start = 20.dp, end = 20.dp, bottom = 18.dp)) {
            Text("$hechos de ${pasos.size - 1} pasos listos · el paso 7 es la ficha final", color = Color.White, fontSize = 13.sp)
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(progress = { hechos / (pasos.size - 1f) }, modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
                color = Color(0xFF7FD8A6), trackColor = Color.White.copy(alpha = 0.25f), drawStopIndicator = {}, gapSize = 0.dp)
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 14.dp, vertical = 14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            pasos.forEachIndexed { i, p ->
                val actual = p === siguiente
                Row(
                    Modifier.fillMaxWidth().shadow(if (actual) 4.dp else 1.dp, RoundedCornerShape(16.dp))
                        .background(if (actual) MaterialTheme.colorScheme.primaryContainer else Color.White, RoundedCornerShape(16.dp))
                        .clickable(enabled = p.habilitado) { ir(p.destino) }.padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Circulo(i + 1, p.hecho, actual, Iconos.paso(p.destino))
                    Column(Modifier.weight(1f).padding(start = 14.dp)) {
                        Text(p.titulo, fontWeight = FontWeight.Bold, fontSize = 16.sp, color = if (p.habilitado) Color(0xFF17222D) else Color(0xFF9AA5B1))
                        Text(p.estado, fontSize = 13.sp, color = if (p.hecho) HECHO else Color(0xFF5C6B7A), maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    Text("›", fontSize = 24.sp, color = if (p.habilitado) Color(0xFF8A97A5) else Color(0xFFCBD2D9))
                }
            }
            if (alDetalle != null) OutlinedCard(Modifier.fillMaxWidth().clickable { alDetalle() }, shape = RoundedCornerShape(16.dp)) {
                Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Mediciones de detalle (opcional)", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = Color(0xFF17222D))
                        Text("Medidas con wincha, calidad del concreto, marca del ladrillo y observaciones. No entran al índice: sirven para una evaluación exacta después.", fontSize = 13.sp, color = Color(0xFF5C6B7A))
                    }
                    Text("›", fontSize = 24.sp, color = Color(0xFF8A97A5))
                }
            }
        }
        Surface(shadowElevation = 8.dp) {
            Button(onClick = { ir(siguiente.destino) }, modifier = Modifier.fillMaxWidth().padding(14.dp).height(54.dp).objetivoGuia("continuar")) {
                Text(if (hechos == 0) "Empezar" else "Continuar: paso ${siguiente.corto}", fontSize = 16.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

/** Barra fija al pie de cada paso: avanzar o retroceder sin volver al menú. */
@Composable
fun BarraPasos(v: Vivienda, actual: Destino, ir: (Destino) -> Unit, alMenu: () -> Unit) {
    val pasos = pasosDe(v)
    val i = pasos.indexOfFirst { it.destino == actual }
    val antes = pasos.take(i).lastOrNull { it.habilitado }
    val despues = pasos.drop(i + 1).firstOrNull { it.habilitado }
    Surface(shadowElevation = 8.dp) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                pasos.forEachIndexed { k, p ->
                    Box(Modifier.weight(1f).height(5.dp).clip(RoundedCornerShape(3.dp))
                        .background(if (k == i) MaterialTheme.colorScheme.primary else if (p.hecho) HECHO else Color(0xFFD5DCE4)))
                }
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { if (antes != null) ir(antes.destino) else alMenu() }, modifier = Modifier.weight(1f).height(48.dp)) {
                    Text(if (antes != null) "‹ Anterior" else "‹ Menú")
                }
                Button(onClick = { if (despues != null) ir(despues.destino) else alMenu() }, modifier = Modifier.weight(2f).height(48.dp)) {
                    Text(if (despues != null) "Siguiente: paso ${despues.corto.substringBefore(" ·")} ›" else "Menú", fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}
