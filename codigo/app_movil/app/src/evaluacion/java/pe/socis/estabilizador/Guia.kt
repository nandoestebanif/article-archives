package pe.socis.estabilizador

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInWindow
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 17-dic: RECORRIDO GUIADO con la casa de práctica. En cada pantalla oscurece todo menos el botón que hay que tocar
 * (borde amarillo que late) y muestra una tarjeta con la explicación. Avanza solo al llegar al paso siguiente o con
 * «Siguiente ›». No bloquea nada: los toques pasan a la app. Sale la primera vez y se repite desde el Inicio.
 */
object Guia {
    class PasoGuia(val pantalla: String, val objetivo: String?, val titulo: String, val texto: String)

    val PASOS = listOf(
        PasoGuia("inicio", "crear_ejemplo", "Bienvenido",
            "Para aprender, practique con una casa de ejemplo: toque «Crear una vivienda de ejemplo para practicar». Si ya existe, ábrala tocándola."),
        PasoGuia("vivienda", "continuar", "Los 7 pasos",
            "Cada casa se evalúa en 7 pasos, de arriba hacia abajo. Los que tienen ✓ ya están listos. El botón azul lleva al paso que falta."),
        PasoGuia("paso_DATOS", null, "Paso 1 · Vivienda",
            "Dirección, permiso del propietario y ubicación en el mapa. En la casa de práctica ya está lleno: toque «Siguiente» abajo."),
        PasoGuia("paso_FOTOS", "tomar_foto", "Paso 2 · Fotos",
            "Pegue 2 marcas, una en cada extremo de la pared, y tome la foto de frente con toda la fachada (techo y base). Para practicar puede elegir una foto de la galería."),
        PasoGuia("paso_ANALISIS", "analizar", "Paso 3 · Análisis",
            "Los modelos revisan la foto: elementos, grietas, humedad y acero. Tarda unos segundos y necesita internet."),
        PasoGuia("paso_REVISION", "aceptar_bien", "Paso 4 · Revisar",
            "Acepte de una vez lo que salió bien con el botón verde. «Elementos» se revisa en 6 pasos cortos sobre la foto: escala, pisos, columnas y vigas."),
        PasoGuia("paso_INSPECTOR", null, "Paso 5 · Datos del método",
            "Llene lo principal de cada zona. Lo que está en «Más detalle» es opcional: si falta, el índice sale como rango."),
        PasoGuia("paso_INDICE", null, "Paso 6 · Vulnerabilidad",
            "Sale sola con los 11 parámetros del método. Si falta un dato, se muestra el rango posible."),
        PasoGuia("paso_FICHA", "pdf", "Paso 7 · Ficha final",
            "El resultado con semáforo por parámetro. Compártala en PDF. ¡Eso es todo! Ya puede evaluar una casa real con «Nueva evaluación»."),
    )

    var activo by mutableStateOf(false)
    var i by mutableIntStateOf(0)
    /** dónde está cada botón marcado con [objetivoGuia] (en coordenadas de la ventana) */
    val rects = mutableStateMapOf<String, Rect>()

    fun iniciar() { i = 0; activo = true }
}

/** Marca un botón como objetivo del recorrido (se resalta cuando toca). */
fun Modifier.objetivoGuia(id: String): Modifier = this.onGloballyPositioned { if (Guia.activo) Guia.rects[id] = it.boundsInWindow() }

/** La capa del recorrido, encima de toda la app. [pantalla] = clave de la pantalla actual («inicio», «vivienda», «paso_FOTOS»…).
 *  En cada pantalla del recorrido muestra SU explicación (también si se vuelve atrás); «Entendido» la achica a una barrita
 *  arriba; en las demás pantallas solo queda la barrita (tocarla abre la explicación, × sale del recorrido). */
@Composable
fun GuiaCapa(pantalla: String, alTerminar: () -> Unit, modifier: Modifier = Modifier) {
    if (!Guia.activo) return
    LaunchedEffect(pantalla) { Guia.PASOS.indexOfFirst { it.pantalla == pantalla }.takeIf { it >= 0 }?.let { Guia.i = it } }
    val paso = Guia.PASOS.getOrNull(Guia.i) ?: run { Guia.activo = false; alTerminar(); return }
    val aqui = paso.pantalla == pantalla
    var abierta by remember(pantalla) { mutableStateOf(Guia.PASOS.any { it.pantalla == pantalla }) }          // la tarjeta grande, abierta al llegar a una pantalla del recorrido
    var origen by remember { mutableStateOf(Offset.Zero) }
    var altoCapa by remember { mutableFloatStateOf(2000f) }
    val r = if (aqui && abierta) paso.objetivo?.let { Guia.rects[it] }?.translate(-origen) else null
    val latido by rememberInfiniteTransition(label = "guia").animateFloat(0.35f, 1f, infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "latido")
    val ultimo = Guia.i == Guia.PASOS.size - 1
    fun salir() { Guia.activo = false; alTerminar() }
    Box(modifier.fillMaxSize().onGloballyPositioned { origen = it.positionInWindow(); altoCapa = it.size.height.toFloat() }) {
        if (r != null) Canvas(Modifier.fillMaxSize().graphicsLayer(compositingStrategy = CompositingStrategy.Offscreen)) {
            val m = 8.dp.toPx()
            drawRect(Color.Black.copy(alpha = 0.55f))
            drawRoundRect(Color.Transparent, Offset(r.left - m, r.top - m), androidx.compose.ui.geometry.Size(r.width + 2 * m, r.height + 2 * m),
                CornerRadius(18.dp.toPx()), blendMode = BlendMode.Clear)
            drawRoundRect(RESALTE.copy(alpha = latido), Offset(r.left - m, r.top - m), androidx.compose.ui.geometry.Size(r.width + 2 * m, r.height + 2 * m),
                CornerRadius(18.dp.toPx()), style = Stroke(4.dp.toPx()))
        }
        if (abierta && aqui) {
            // la tarjeta va abajo si el botón está arriba, y al revés
            val abajo = r == null || r.center.y < altoCapa / 2
            Column(Modifier.align(if (abajo) Alignment.BottomCenter else Alignment.TopCenter).padding(horizontal = 14.dp, vertical = if (abajo) 96.dp else 90.dp)
                .fillMaxWidth().shadow(8.dp, RoundedCornerShape(16.dp)).background(Color.White, RoundedCornerShape(16.dp))
                .pointerInput(Unit) { detectTapGestures { } }          // la tarjeta no deja pasar toques a la app de atrás
                .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Recorrido · ${Guia.i + 1} de ${Guia.PASOS.size}", fontSize = 12.sp, color = Color(0xFF5C6B7A))
                Text(paso.titulo, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = AZUL)
                Text(paso.texto, fontSize = 15.sp, color = Color(0xFF17222D))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = { salir() }) { Text("Salir del recorrido") }
                    Spacer(Modifier.weight(1f))
                    Button(onClick = { if (ultimo) salir() else abierta = false }) { Text(if (ultimo) "Terminar" else "Entendido") }
                }
            }
        } else {
            // barrita arriba: recuerda que el recorrido sigue, sin tapar botones
            Row(Modifier.align(Alignment.TopCenter).padding(top = 6.dp).shadow(6.dp, RoundedCornerShape(50)).background(Color.White, RoundedCornerShape(50))
                .pointerInput(Unit) { detectTapGestures { } }.padding(start = 14.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(if (aqui) "ⓘ Recorrido · ${paso.titulo}" else "Recorrido · ${Guia.i + 1} de ${Guia.PASOS.size}: siga con «${paso.titulo}»",
                    fontSize = 13.sp, color = AZUL, fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.pointerInput(aqui) { detectTapGestures { if (aqui) abierta = true } }.padding(vertical = 8.dp))
                TextButton(onClick = { salir() }) { Text("×", fontSize = 18.sp) }
            }
        }
    }
}
