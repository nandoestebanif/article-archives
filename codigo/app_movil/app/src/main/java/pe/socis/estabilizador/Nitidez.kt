package pe.socis.estabilizador

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import kotlin.math.abs

/**
 * Revisión de la foto ya tomada: ¿quedó movida?
 * Compara la fuerza de los bordes en horizontal y en vertical (en la prueba del 1-nov la foto movida tenía
 * bordes 1,5 veces más débiles en un eje) y el nivel general de detalle.
 */
data class Nitidez(val detalle: Float, val ejeH: Float, val ejeV: Float) {
    val proporcion get() = if (ejeV > 0f) ejeH / ejeV else 1f
    // NO se usa la proporción de bordes para decir "movida": una fachada de ladrillo siempre tiene más líneas horizontales
    // (13-dic: marcaba movidas 17 de 67 fotos buenas, incluida la de la validación con wincha). Lo movido lo dice el giroscopio.
    val movida get() = false
    val borrosa get() = detalle < 4f
    val buena get() = !movida && !borrosa
    val mensaje get() = when {
        borrosa -> "Foto borrosa (poco detalle). Repite y espera a que enfoque."
        movida && proporcion < 1f -> "Foto movida de lado a lado. Repite sin mover el celular."
        movida -> "Foto movida de arriba a abajo. Repite sin mover el celular."
        else -> "Foto nítida: sirve para medir."
    }
}

fun medirNitidez(cr: ContentResolver, uri: Uri): Nitidez? {
    // se lee reducida (~1000 px de ancho): basta para comparar ejes y es rápido
    val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    cr.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, o) }
    var paso = 1
    while (o.outWidth / (paso * 2) >= 1000) paso *= 2
    val bmp = cr.openInputStream(uri)?.use {
        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = paso })
    } ?: return null
    return medirNitidez(bmp).also { bmp.recycle() }
}

fun medirNitidez(bmp: Bitmap): Nitidez {
    val w = bmp.width; val h = bmp.height
    val px = IntArray(w * h); bmp.getPixels(px, 0, w, 0, 0, w, h)
    val y = FloatArray(w * h) { i -> val c = px[i]; 0.299f * (c shr 16 and 255) + 0.587f * (c shr 8 and 255) + 0.114f * (c and 255) }
    // percentil alto de |dI/dx| y |dI/dy| en la zona central (los bordes de la foto suelen ser cielo o suelo)
    val gx = ArrayList<Float>(); val gy = ArrayList<Float>()
    for (j in h / 6 until 5 * h / 6 step 2) for (i in w / 6 until 5 * w / 6 step 2) {
        val k = j * w + i
        gx.add(abs(y[k + 1] - y[k - 1])); gy.add(abs(y[k + w] - y[k - w]))
    }
    fun p95(a: ArrayList<Float>): Float { a.sort(); return a[(a.size * 0.95).toInt().coerceAtMost(a.size - 1)] }
    val ex = p95(gx); val ey = p95(gy)
    return Nitidez(detalle = (ex + ey) / 2f, ejeH = ex, ejeV = ey)
}
