package pe.socis.estabilizador

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.view.Surface
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.sqrt

/** Lo que la pantalla necesita saber del celular en cada momento. */
data class Estado(
    val inclinacion: Float = 0f,   // grados: + = la cámara mira hacia abajo, − = hacia arriba (0 = paralela a un muro vertical)
    val giro: Float = 0f,          // grados: rotación alrededor del eje de la cámara (0 = horizonte derecho)
    val movimiento: Float = 0f,    // rad/s: velocidad angular media de los últimos ~0,4 s
    val conGiroscopio: Boolean = true,
    val holgura: Float = 1f,       // > 1 cuando ya estaba "listo": evita que parpadee entre verde y rojo
) {
    val giroOk get() = abs(giro) <= Umbrales.angulo * holgura
    val inclinacionOk get() = abs(inclinacion) <= Umbrales.anguloVertical * holgura
    val nivelado get() = giroOk && inclinacionOk
    val quieto get() = movimiento <= Umbrales.movimiento * holgura
    val listo get() = nivelado && quieto
}

/**
 * Qué tan exigente es la guía. En v0.3 un solo nivel (3°, 0,06 rad/s de PICO) resultó demasiado estricto a mano:
 * ahora el movimiento es la MEDIA de la ventana (el pulso normal no la sube) y hay tres niveles.
 * Desenfoque a 1/100 s con f ≈ 3000 px: 0,12 rad/s ≈ 3,6 px; 0,07 ≈ 2 px; 0,03 ≈ 1 px. La foto se revisa después igual.
 * Inclinación: 5° cambia la escala vertical < 0,4 % (cos) → sin efecto práctico en cm.
 */
enum class Nivel(val nombre: String, val angulo: Float, val anguloVertical: Float, val movimiento: Float, val esperaMs: Long, val ayuda: String) {
    SUAVE("Suave (a mano)", 8f, 20f, 0.45f, 500L, "Para tomar a mano. Permite inclinar un poco hacia arriba. Recomendado."),
    NORMAL("Normal", 3f, 5f, 0.07f, 500L, "Apoyando los codos o el celular en algo."),
    TRIPODE("Trípode", 2f, 2f, 0.03f, 800L, "Solo con trípode o el celular apoyado fijo."),
}

object Umbrales {
    var nivel = Nivel.SUAVE
    val angulo get() = nivel.angulo
    val anguloVertical get() = nivel.anguloVertical
    val movimiento get() = nivel.movimiento
    val esperaMs get() = nivel.esperaMs
}

/**
 * Lee la gravedad (inclinación y giro) y el giroscopio (movimiento).
 * Sin giroscopio, el movimiento se estima con cuánto cambia la gravedad entre lecturas.
 */
class SensorEstabilidad(context: Context, private val rotacionPantalla: () -> Int) : SensorEventListener {
    private val sm = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val gravedad = sm.getDefaultSensor(Sensor.TYPE_GRAVITY) ?: sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
    private val giroscopio = sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE)

    private val _estado = MutableStateFlow(Estado(conGiroscopio = giroscopio != null))
    val estado: StateFlow<Estado> = _estado

    private val g = FloatArray(3)
    private var gPrevio: FloatArray? = null
    private val ventana = ArrayDeque<Pair<Long, Float>>()   // (tiempo, velocidad) de los últimos ~0,4 s

    fun iniciar() {
        gravedad?.let { sm.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME) }
        giroscopio?.let { sm.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME) }
    }

    fun detener() = sm.unregisterListener(this)

    override fun onSensorChanged(e: SensorEvent) {
        when (e.sensor.type) {
            Sensor.TYPE_GRAVITY, Sensor.TYPE_ACCELEROMETER -> {
                // filtro suave: con el acelerómetro crudo la mano mete ruido
                val a = if (e.sensor.type == Sensor.TYPE_GRAVITY) 1f else 0.15f
                for (i in 0..2) g[i] = a * e.values[i] + (1 - a) * g[i]
                if (giroscopio == null) {
                    gPrevio?.let { p ->
                        val d = sqrt((g[0] - p[0]).let { it * it } + (g[1] - p[1]).let { it * it } + (g[2] - p[2]).let { it * it })
                        registrarMovimiento(e.timestamp, d / 9.81f * 50f)   // cambio de gravedad → rad/s aproximado a 50 Hz
                    }
                    gPrevio = g.copyOf()
                }
                publicar()
            }
            Sensor.TYPE_GYROSCOPE -> {
                val w = sqrt(e.values[0] * e.values[0] + e.values[1] * e.values[1] + e.values[2] * e.values[2])
                registrarMovimiento(e.timestamp, w)
                publicar()
            }
        }
    }

    private fun registrarMovimiento(t: Long, v: Float) {
        ventana.addLast(t to v)
        while (ventana.isNotEmpty() && t - ventana.first().first > 800_000_000L) ventana.removeFirst()
    }

    private fun publicar() {
        val n = sqrt(g[0] * g[0] + g[1] * g[1] + g[2] * g[2]).takeIf { it > 1f } ?: return
        // Inclinación: componente de la gravedad sobre el eje de la cámara (z del celular).
        val inclinacion = Math.toDegrees(asin((g[2] / n).toDouble().coerceIn(-1.0, 1.0))).toFloat()
        // Giro: ángulo de la gravedad en el plano de la pantalla, respecto al "arriba" de la orientación actual.
        val theta = Math.toDegrees(atan2(g[0].toDouble(), g[1].toDouble())).toFloat()   // 0 = vertical natural
        val esperado = when (rotacionPantalla()) {
            Surface.ROTATION_90 -> 90f
            Surface.ROTATION_180 -> 180f
            Surface.ROTATION_270 -> -90f
            else -> 0f
        }
        var giro = theta - esperado
        while (giro > 180f) giro -= 360f
        while (giro < -180f) giro += 360f
        // suavizado: la guía no salta con el pulso de la mano (un salto grande, p. ej. al voltear, pasa directo)
        val antes = _estado.value
        fun suave(nuevo: Float, viejo: Float) = if (abs(nuevo - viejo) > 45f) nuevo else viejo + 0.04f * (nuevo - viejo)
        val sig = antes.copy(
            inclinacion = suave(inclinacion, antes.inclinacion),
            giro = suave(giro, antes.giro),
            movimiento = if (ventana.isEmpty()) 0f else ventana.sumOf { it.second.toDouble() }.toFloat() / ventana.size,
            holgura = if (antes.listo) 1.4f else 1f,
        )
        _estado.value = sig
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
}
