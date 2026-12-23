package pe.socis.estabilizador

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** Una fila de la ficha preliminar que devuelve la laptop. */
data class FilaFicha(val dato: String, val valor: String, val estado: String, val nota: String)

data class Resultado(val imagen: Bitmap?, val filas: List<FilaFicha>, val aviso: String?)

/**
 * Manda la foto a la laptop (servidor_app.py, mismo Wi-Fi) y recibe la foto marcada + la ficha.
 * Se llama desde un hilo de fondo.
 */
fun analizarEnLaptop(cr: ContentResolver, uri: Uri, ip: String): Resultado {
    val bytes = cr.openInputStream(uri)?.use { it.readBytes() } ?: error("No pude leer la foto")
    val con = (URL("http://$ip:8000/analizar").openConnection() as HttpURLConnection).apply {
        requestMethod = "POST"; doOutput = true
        connectTimeout = 5_000; readTimeout = 120_000
        setRequestProperty("Content-Type", "image/jpeg")
    }
    con.outputStream.use { it.write(bytes) }
    if (con.responseCode != 200) error("La laptop respondió ${con.responseCode}")
    val js = JSONObject(con.inputStream.bufferedReader().readText())
    val img = js.optString("imagen").takeIf { it.isNotEmpty() }?.let {
        val b = Base64.decode(it, Base64.DEFAULT); BitmapFactory.decodeByteArray(b, 0, b.size)
    }
    val arr = js.getJSONArray("ficha")
    val filas = (0 until arr.length()).map { i ->
        val o = arr.getJSONObject(i)
        FilaFicha(o.getString("dato"), o.getString("valor"), o.optString("estado"), o.optString("nota"))
    }
    return Resultado(img, filas, js.optString("aviso").takeIf { it.isNotEmpty() })
}
