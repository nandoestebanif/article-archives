package pe.socis.estabilizador

import android.content.ContentValues
import android.net.Uri
import android.provider.MediaStore
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.delay
import kotlin.math.abs

val VERDE = Color(0xFF2E9E5B)
val AMBAR = Color(0xFFE0A100)
val ROJO = Color(0xFFD64545)
fun colorDe(ok: Boolean, cerca: Boolean) = if (ok) VERDE else if (cerca) AMBAR else ROJO

/** Qué le decimos al usuario, en orden de prioridad (una sola instrucción a la vez). */
fun instruccion(e: Estado): String = when {
    !e.giroOk ->
        if (e.giro > 0) "Gira el celular un poco a la DERECHA (${"%.1f".format(abs(e.giro))}°)"
        else "Gira el celular un poco a la IZQUIERDA (${"%.1f".format(abs(e.giro))}°)"
    !e.inclinacionOk ->
        if (e.inclinacion > 0) "La cámara mira hacia ABAJO: endereza el celular (${"%.1f".format(abs(e.inclinacion))}°)"
        else "La cámara mira hacia ARRIBA: endereza el celular (${"%.1f".format(abs(e.inclinacion))}°)"
    !e.quieto -> "Quédate quieto un momento…"
    else -> "¡Así! No te muevas…"
}

/**
 * Cámara con guía de nivel y quietud, compartida por las dos apps.
 * - activo = false: la vista previa sigue viva (para no reabrir la cámara) pero sin guía ni disparo.
 * - tomar(): cambia cada vez que se quiere disparar a mano desde fuera (no se usa por ahora).
 * La foto se guarda en Pictures/<carpeta> y se entrega con el estado del celular en el momento del disparo.
 */
@androidx.annotation.OptIn(androidx.camera.camera2.interop.ExperimentalCamera2Interop::class)
@Composable
fun VisorCamara(
    sensor: SensorEstabilidad,
    carpeta: String,
    activo: Boolean,
    titulo: String,
    auto: Boolean,
    onAuto: (Boolean) -> Unit,
    alTomar: (Uri, Estado) -> Unit,
    extra: @Composable RowScope.() -> Unit = {},
    /** zoom con el que se tomó la foto (0,5 = gran angular), se avisa justo antes de alTomar */
    alZoom: (Float) -> Unit = {},
) {
    val ctx = LocalContext.current
    val dueno = LocalLifecycleOwner.current
    val vista = LocalView.current
    val e by sensor.estado.collectAsStateWithLifecycle()
    var progreso by remember { mutableFloatStateOf(0f) }
    var ocupado by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    // zoom: pellizcar la vista o tocar 0,5× / 1× / 2×. 0,5× usa la cámara ultra gran angular si el celular la tiene.
    var camara by remember { mutableStateOf<androidx.camera.core.Camera?>(null) }
    var zoom by remember { mutableFloatStateOf(1f) }
    var zMin by remember { mutableFloatStateOf(1f) }
    var zMax by remember { mutableFloatStateOf(1f) }
    var foco by remember { mutableStateOf<Offset?>(null) }          // dónde tocó para enfocar (se muestra un círculo un momento)
    LaunchedEffect(foco) { if (foco != null) { delay(1200); foco = null } }
    fun ponerZoom(z: Float) { val c = camara ?: return; zoom = z.coerceIn(zMin, zMax); c.cameraControl.setZoomRatio(zoom) }
    // estabilización óptica del lente (la misma que usa la app de cámara del celular), si el celular la tiene
    val captura = remember {
        val b = ImageCapture.Builder().setCaptureMode(ImageCapture.CAPTURE_MODE_MAXIMIZE_QUALITY)
        androidx.camera.camera2.interop.Camera2Interop.Extender(b).setCaptureRequestOption(
            android.hardware.camera2.CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE, android.hardware.camera2.CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE_ON)
        b.build()
    }

    // mientras la cámara está abierta, la pantalla gira con el celular (aunque el giro automático esté bloqueado)
    DisposableEffect(Unit) {
        val actividad = ctx as? android.app.Activity
        actividad?.requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR
        onDispose { actividad?.requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED }
    }

    fun disparar() {
        if (!activo || ocupado) return
        val estadoFoto = e
        ocupado = true; error = null
        vista.display?.rotation?.let { captura.targetRotation = it }
        val valores = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, "SOCIS_" + System.currentTimeMillis())
            put(MediaStore.MediaColumns.MIME_TYPE, "image/jpeg")
            put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/$carpeta")
        }
        val salida = ImageCapture.OutputFileOptions.Builder(ctx.contentResolver, MediaStore.Images.Media.EXTERNAL_CONTENT_URI, valores).build()
        captura.takePicture(salida, ContextCompat.getMainExecutor(ctx), object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(r: ImageCapture.OutputFileResults) { ocupado = false; r.savedUri?.let { alZoom(zoom); alTomar(it, estadoFoto) } }
            override fun onError(ex: ImageCaptureException) { ocupado = false; error = "No se pudo guardar: ${ex.message}" }
        })
    }

    // disparo automático: "listo" sostenido durante la espera del nivel elegido
    LaunchedEffect(e.listo, activo, auto) {
        progreso = 0f
        if (!e.listo || !activo || !auto) return@LaunchedEffect
        val pasos = 15
        repeat(pasos) { delay(Umbrales.esperaMs / pasos); progreso = (it + 1f) / pasos }
        disparar()
    }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        AndroidView(modifier = Modifier.fillMaxSize(), factory = { c ->
            PreviewView(c).also { pv ->
                val pellizco = android.view.ScaleGestureDetector(c, object : android.view.ScaleGestureDetector.SimpleOnScaleGestureListener() {
                    override fun onScale(d: android.view.ScaleGestureDetector): Boolean { ponerZoom(zoom * d.scaleFactor); return true }
                })
                // tocar la pantalla enfoca (y mide la luz) en ese punto; pellizcar hace zoom (16-dic)
                val toque = android.view.GestureDetector(c, object : android.view.GestureDetector.SimpleOnGestureListener() {
                    override fun onSingleTapUp(e: android.view.MotionEvent): Boolean {
                        val cam = camara ?: return false
                        val punto = pv.meteringPointFactory.createPoint(e.x, e.y)
                        val accion = androidx.camera.core.FocusMeteringAction.Builder(punto,
                            androidx.camera.core.FocusMeteringAction.FLAG_AF or androidx.camera.core.FocusMeteringAction.FLAG_AE)
                            .setAutoCancelDuration(4, java.util.concurrent.TimeUnit.SECONDS).build()
                        runCatching { cam.cameraControl.startFocusAndMetering(accion) }
                        foco = Offset(e.x, e.y); return true
                    }
                })
                pv.setOnTouchListener { _, ev -> pellizco.onTouchEvent(ev); if (!pellizco.isInProgress) toque.onTouchEvent(ev); true }
                val futuro = ProcessCameraProvider.getInstance(c)
                futuro.addListener({
                    val p = futuro.get()
                    // vista previa estabilizada (no tiembla con la mano) cuando el celular lo permite
                    val estable = runCatching { Preview.getPreviewCapabilities(p.getCameraInfo(CameraSelector.DEFAULT_BACK_CAMERA)).isStabilizationSupported }.getOrDefault(false)
                    val bp = Preview.Builder().setPreviewStabilizationEnabled(estable)
                    androidx.camera.camera2.interop.Camera2Interop.Extender(bp).setCaptureRequestOption(
                        android.hardware.camera2.CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE, android.hardware.camera2.CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE_ON)
                    val prev = bp.build().also { it.surfaceProvider = pv.surfaceProvider }
                    p.unbindAll(); val cam = p.bindToLifecycle(dueno, CameraSelector.DEFAULT_BACK_CAMERA, prev, captura)
                    camara = cam
                    cam.cameraInfo.zoomState.value?.let { zMin = it.minZoomRatio; zMax = it.maxZoomRatio; zoom = it.zoomRatio }
                }, ContextCompat.getMainExecutor(c))
            }
        })
        if (!activo) return@Box

        // ---- horizonte artificial + cuadrícula
        Canvas(Modifier.fillMaxSize()) {
            foco?.let { drawCircle(Color.White, 70f, it, style = Stroke(5f)); drawCircle(Color(0xFFFFC857), 8f, it) }
            val cx = size.width / 2; val cy = size.height / 2
            val gris = Color.White.copy(alpha = 0.35f)
            for (k in 1..2) {
                drawLine(gris, Offset(size.width * k / 3, 0f), Offset(size.width * k / 3, size.height), 2f)
                drawLine(gris, Offset(0f, size.height * k / 3), Offset(size.width, size.height * k / 3), 2f)
            }
            val cGiro = colorDe(e.giroOk, abs(e.giro) <= 2 * Umbrales.angulo)
            rotate(-e.giro, Offset(cx, cy)) { drawLine(cGiro, Offset(cx - size.width * 0.4f, cy), Offset(cx + size.width * 0.4f, cy), 6f) }
            drawLine(Color.White, Offset(cx - 60f, cy), Offset(cx - 20f, cy), 4f)
            drawLine(Color.White, Offset(cx + 20f, cy), Offset(cx + 60f, cy), 4f)
        }

        Column(Modifier.align(Alignment.TopCenter).padding(top = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(titulo, color = Color.White, fontSize = 14.sp,
                modifier = Modifier.background(Color.Black.copy(alpha = 0.5f), RoundedCornerShape(8.dp)).padding(horizontal = 10.dp, vertical = 4.dp))
            Spacer(Modifier.height(6.dp))
            Text(instruccion(e), color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.background(colorDe(e.listo, e.nivelado).copy(alpha = 0.85f), RoundedCornerShape(12.dp)).padding(horizontal = 18.dp, vertical = 8.dp))
        }

        // ---- burbuja de nivel
        Canvas(Modifier.align(Alignment.CenterEnd).padding(end = 20.dp).size(130.dp)) {
            val r = size.minDimension / 2; val c = Offset(size.width / 2, size.height / 2)
            drawCircle(Color.Black.copy(alpha = 0.45f), r, c)
            drawCircle(Color.White, r, c, style = Stroke(3f))
            drawCircle(VERDE, r * Umbrales.angulo / 10f, c, style = Stroke(4f))   // el círculo grande representa ±10°
            val dx = (e.giro / 10f).coerceIn(-1f, 1f) * r; val dy = (e.inclinacion / 10f).coerceIn(-1f, 1f) * r
            drawCircle(colorDe(e.nivelado, abs(e.giro) < 2 * Umbrales.angulo && abs(e.inclinacion) < 2 * Umbrales.angulo), r * 0.14f, Offset(c.x + dx, c.y + dy))
        }

        // ---- indicadores + botones
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().background(Color.Black.copy(alpha = 0.55f)).padding(10.dp)) {
            Row(Modifier.fillMaxWidth().padding(bottom = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally), verticalAlignment = Alignment.CenterVertically) {
                val opciones = listOfNotNull(if (zMin < 0.95f) zMin else null, 1f, if (zMax >= 2f) 2f else null)
                opciones.forEach { z ->
                    val sel = abs(zoom - z) < 0.05f
                    TextButton(onClick = { ponerZoom(z) }, modifier = Modifier.background(if (sel) Color.White else Color.Black.copy(alpha = 0.4f), RoundedCornerShape(50))) {
                        Text("%.1f×".format(z).replace(".0×", "×").replace('.', ','), color = if (sel) Color.Black else Color.White, fontWeight = FontWeight.Bold)
                    }
                }
                if (opciones.none { abs(zoom - it) < 0.05f }) Text("%.1f×".format(zoom).replace('.', ','), color = Color.White)
            }
            if (zoom < 0.95f) Text("Gran angular: los bordes de la foto se curvan. Deje la fachada al centro, sin pegarla a los bordes.", color = AMBAR, fontSize = 12.sp, modifier = Modifier.padding(bottom = 4.dp))
            // dos filas: en vertical una sola fila empujaba el botón de disparo fuera de la pantalla
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Indicador("Inclinación", "%.0f°".format(e.inclinacion), e.inclinacionOk)
                Indicador("Giro", "%.0f°".format(e.giro), e.giroOk)
                Indicador(if (e.conGiroscopio) "Movimiento" else "Mov. (sin giro.)", "%.2f".format(e.movimiento), e.quieto)
            }
            Row(Modifier.fillMaxWidth().padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                extra()
                Spacer(Modifier.weight(1f))
                Text("Auto", color = Color.White); Switch(checked = auto, onCheckedChange = onAuto)
                Button(onClick = { disparar() }, enabled = !ocupado,
                    colors = ButtonDefaults.buttonColors(containerColor = if (e.listo) VERDE else Color.Gray)) {
                    Text("Tomar foto")
                }
            }
            if (progreso > 0f) LinearProgressIndicator(progress = { progreso }, color = VERDE, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
            error?.let { Text(it, color = ROJO) }
        }
    }
}

@Composable
fun Indicador(nombre: String, valor: String, ok: Boolean) {
    Column(Modifier.background(if (ok) VERDE else ROJO, RoundedCornerShape(8.dp)).padding(horizontal = 8.dp, vertical = 3.dp)) {
        Text(nombre, color = Color.White, fontSize = 10.sp)
        Text(valor, color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Bold)
    }
}

/** Selector del nivel de exigencia (se guarda en las preferencias de la app). */
@Composable
fun SelectorNivel(nivel: Nivel, alCambiar: (Nivel) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("Exigencia de la guía", fontWeight = FontWeight.Bold)
        Nivel.entries.forEach { n ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                RadioButton(selected = n == nivel, onClick = { alCambiar(n) })
                Column {
                    Text("${n.nombre}: giro ±%.0f°, inclinación ±%.0f°".format(n.angulo, n.anguloVertical))
                    Text(n.ayuda, fontSize = 12.sp, color = Color.Gray)
                }
            }
        }
    }
}
