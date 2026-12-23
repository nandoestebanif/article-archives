package pe.socis.estabilizador

import android.content.ContentResolver
import android.net.Uri
import androidx.exifinterface.media.ExifInterface

/**
 * Deja escrito DENTRO de la foto (EXIF) cómo se tomó: inclinación, giro, movimiento, nitidez, el nivel de exigencia,
 * la pared y las medidas de wincha que anotó el inspector. Así cualquiera puede comprobar después
 * que la foto se tomó bien, sin depender de notas aparte. ingresar_fotos.py lo lee (columna registro_app).
 */
fun escribirRegistro(cr: ContentResolver, uri: Uri, e: Estado, n: Nitidez?, pared: String, wincha: String, app: String = "captura-0.4"): Boolean = try {
    val texto = buildString {
        append("SOCIS ").append(app)
        append(" | pared=").append(pared.trim().replace('|', '/'))
        append(" | nivel=").append(Umbrales.nivel.name.lowercase())
        append(" | inclinacion=%.2f".format(e.inclinacion))
        append(" | giro=%.2f".format(e.giro))
        append(" | movimiento=%.3f".format(e.movimiento))
        append(" | listo=").append(if (e.listo) "si" else "no")
        n?.let { append(" | nitidez_HV=%.2f | detalle=%.0f | movida=%s".format(it.proporcion, it.detalle, if (it.movida) "si" else "no")) }
        if (wincha.isNotBlank()) append(" | wincha=").append(wincha.trim().replace('|', '/'))
    }
    cr.openFileDescriptor(uri, "rw")?.use { pfd ->
        val ex = ExifInterface(pfd.fileDescriptor)
        ex.setAttribute(ExifInterface.TAG_IMAGE_DESCRIPTION, texto)
        ex.setAttribute(ExifInterface.TAG_USER_COMMENT, texto)
        ex.saveAttributes()
    }
    true
} catch (ex: Exception) {
    false
}
