package pe.socis.estabilizador

import android.content.ContentResolver
import android.net.Uri
import android.util.Base64
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * Habla con Para_Colab/servidor_evaluacion.py (laptop con GPU en el mismo Wi-Fi; a futuro, un servidor en la nube).
 * Se llama desde un hilo de fondo.
 */
object Cliente {
    const val SERVIDOR_POR_DEFECTO = "[TACHADO]"

    @Volatile var usuario = ""
    @Volatile var contrasena = ""

    /** Toda conexión pasa por aquí: agrega el usuario y la contraseña si están escritos. */
    private fun conectar(url: String): HttpURLConnection = (URL(url).openConnection() as HttpURLConnection).apply {
        if (usuario.isNotBlank()) setRequestProperty("Authorization", "Basic " +
            java.util.Base64.getEncoder().encodeToString("${usuario.trim()}:$contrasena".toByteArray(Charsets.UTF_8)))
    }

    fun probar(servidor: String): String {
        val con = conectar("${base(servidor)}/").apply { connectTimeout = 8_000; readTimeout = 10_000 }
        val js = JSONObject((if (con.responseCode == 200) con.inputStream else con.errorStream).bufferedReader().readText())
        if (con.responseCode != 200) error(js.optString("error", "el servidor respondió ${con.responseCode}"))
        return js.optString("version", "conectado")
    }

    /** 17-dic: el servidor solo abre JPEG/PNG. Las fotos HEIC/HEIF (alta eficiencia de Samsung y otros), WebP, etc. se pasan
     *  a JPEG aquí (con el giro de la EXIF y como máximo 4000 px), así el servidor no responde «cannot identify image file». */
    fun jpegDe(cr: ContentResolver, uri: Uri): ByteArray {
        val bytes = cr.openInputStream(uri)?.use { it.readBytes() } ?: error("No pude leer la foto")
        val jpg = bytes.size > 3 && bytes[0] == 0xFF.toByte() && bytes[1] == 0xD8.toByte()
        val png = bytes.size > 8 && bytes[0] == 0x89.toByte() && bytes[1] == 'P'.code.toByte()
        if (jpg || png) return bytes
        val med = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
        android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size, med)
        var mu = 1; while (maxOf(med.outWidth, med.outHeight) / (mu * 2) >= 4000) mu *= 2
        var b = android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size, android.graphics.BitmapFactory.Options().apply { inSampleSize = mu })
            ?: error("Esta foto está en un formato que no se puede leer. Tómela con el botón «Tomar la foto» de la app.")
        val giro = runCatching { androidx.exifinterface.media.ExifInterface(java.io.ByteArrayInputStream(bytes)).rotationDegrees }.getOrDefault(0)
        if (giro != 0) b = android.graphics.Bitmap.createBitmap(b, 0, 0, b.width, b.height, android.graphics.Matrix().apply { postRotate(giro.toFloat()) }, true)
        val s = java.io.ByteArrayOutputStream(); b.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, s)
        return s.toByteArray()
    }

    /** Analiza una foto y deja el resultado dentro de la Foto (items, extra y la foto marcada en disco). */
    fun analizar(cr: ContentResolver, f: Foto, servidor: String, carpeta: File, moduloCm: Double?, idVivienda: String) {
        val bytes = jpegDe(cr, Uri.parse(f.uri))
        val ruta = if (f.toma.analisis == "fachada") "/v1/fachada" + (moduloCm?.let { "?modulo=%.2f".format(java.util.Locale.US, it) } ?: "")
        else "/v1/acercamiento?tipo=" + (f.tipoDano.ifEmpty { "otro" })
        val con = conectar(base(servidor) + ruta + (if ("?" in ruta) "&" else "?") + "id=" + java.net.URLEncoder.encode("${idVivienda}_${f.id}", "UTF-8")).apply {
            requestMethod = "POST"; doOutput = true
            connectTimeout = 5_000; readTimeout = 300_000
            setRequestProperty("Content-Type", "image/jpeg")
        }
        con.outputStream.use { it.write(bytes) }
        val texto = (if (con.responseCode == 200) con.inputStream else con.errorStream).bufferedReader().readText()
        val js = JSONObject(texto)
        if (con.responseCode != 200) error(js.optString("error", "el servidor respondió ${con.responseCode}"))
        js.optString("imagen").takeIf { it.isNotEmpty() }?.let {
            val archivo = File(carpeta, "capa_${f.id}.jpg"); archivo.writeBytes(Base64.decode(it, Base64.DEFAULT)); f.capa = archivo.absolutePath
        }
        js.remove("imagen")
        js.optString("base").takeIf { it.isNotEmpty() }?.let {
            val archivo = File(carpeta, "base_${f.id}.jpg"); archivo.writeBytes(Base64.decode(it, Base64.DEFAULT)); js.put("base_archivo", archivo.absolutePath)
        }
        js.remove("base")
        js.optJSONObject("mascara")?.let { m ->
            val w = m.getInt("w"); val h = m.getInt("h")
            val gz = Base64.decode(m.getString("gz"), Base64.DEFAULT)
            val cab = java.io.ByteArrayOutputStream(); java.io.DataOutputStream(cab).apply { writeInt(w); writeInt(h); flush() }
            Mascara.prediccion(carpeta, f.id).writeBytes(cab.toByteArray() + gz)
            Mascara.correccion(carpeta, f.id).let { if (it.exists()) it.renameTo(File(carpeta, it.name + ".anterior")) }
        }
        js.remove("mascara")
        val it = js.getJSONObject("items")
        f.items = it.keys().asSequence().associateWith { k -> Valor.de(it.getJSONObject(k)) }
        js.remove("items"); f.extra = js; f.error = null
    }

    /** Envía la máscara corregida al servidor (sirve para reentrenar). La copia del celular es la principal. */
    fun corregir(servidor: String, id: String, bytes: ByteArray) {
        val con = conectar("${base(servidor)}/v1/correccion?id=$id").apply {
            requestMethod = "POST"; doOutput = true; connectTimeout = 5_000; readTimeout = 30_000
            setRequestProperty("Content-Type", "application/octet-stream")
        }
        con.outputStream.use { it.write(bytes) }
        if (con.responseCode != 200) error("el servidor respondió ${con.responseCode}")
    }

    private fun pedir(servidor: String, ruta: String, cuerpo: ByteArray? = null, esperaMs: Int = 60_000): JSONObject {
        val con = conectar("${base(servidor)}$ruta").apply { connectTimeout = 8_000; readTimeout = esperaMs }
        if (cuerpo != null) { con.requestMethod = "POST"; con.doOutput = true; con.setRequestProperty("Content-Type", "application/json"); con.outputStream.use { it.write(cuerpo) } }
        val js = JSONObject((if (con.responseCode == 200) con.inputStream else con.errorStream).bufferedReader().readText())
        if (con.responseCode != 200) error(js.optString("error", "el servidor respondió ${con.responseCode}"))
        return js
    }

    /** ¿El usuario escrito es el administrador? Solo él ve la tarjeta "Usuarios". */
    fun esAdmin(servidor: String) = pedir(servidor, "/v1/yo").optBoolean("admin", false)

    /** accion = "" (solo listar), "agregar" (crea o cambia la contraseña) o "quitar". Devuelve los usuarios (nombre, ¿admin?). */
    fun usuarios(servidor: String, accion: String = "", nombre: String = "", clave: String = ""): List<Pair<String, Boolean>> {
        val cuerpo = if (accion.isEmpty()) null else JSONObject().put("accion", accion).put("nombre", nombre).put("contrasena", clave).toString().toByteArray()
        val a = pedir(servidor, "/v1/usuarios", cuerpo).getJSONArray("usuarios")
        return (0 until a.length()).map { a.getJSONObject(it).let { u -> u.getString("nombre") to u.optBoolean("admin") } }
    }

    /** 18-dic, solo administrador: evaluaciones de todos los inspectores, la ficha completa de una y marcarla como prueba o real. */
    fun evaluaciones(servidor: String) = pedir(servidor, "/v1/evaluaciones")
    fun evaluacionCompleta(servidor: String, id: String) = pedir(servidor, "/v1/evaluacion_completa?id=" + java.net.URLEncoder.encode(id, "UTF-8"))
    fun marcarPrueba(servidor: String, id: String, prueba: Boolean?) =
        pedir(servidor, "/v1/evaluacion_prueba", JSONObject().put("id", id).put("prueba", prueba ?: JSONObject.NULL).toString().toByteArray())

    fun ortofoto(servidor: String, lat: Double, lon: Double, ladoM: Int) = pedir(servidor, "/v1/ortofoto?lat=$lat&lon=$lon&lado=$ladoM")
    fun guardarEvaluacion(servidor: String, d: JSONObject) = pedir(servidor, "/v1/evaluacion", d.toString().toByteArray())
    fun mapa(servidor: String) = pedir(servidor, "/v1/mapa")
    fun zona(servidor: String) = pedir(servidor, "/v1/zona")
    /** 17-dic: marcas corregidas a mano (1 o 2) → ancho de columnas y paños con la perspectiva (servidor_evaluacion.medir_con_marcas). */
    fun medir(servidor: String, cuerpo: JSONObject): JSONObject = pedir(servidor, "/v1/medir", cuerpo.toString().toByteArray())
    /** Une 2 a 10 fotos de una fachada tomada en partes (JPEG en base64) y devuelve la imagen unida en base64. */
    fun unir(servidor: String, fotosB64: List<String>): JSONObject =
        pedir(servidor, "/v1/unir", JSONObject().put("fotos", org.json.JSONArray(fotosB64)).toString().toByteArray(), esperaMs = 180_000)

    /** Pendiente (%) y desnivel (m) alrededor del punto, desde el DTM del servidor. */
    class Terreno(val pendiente: Double?, val desnivel: Double?, val fuente: String, val geoTexto: String, val geoTerreno: String, val geoSuelo: String)

    fun terreno(servidor: String, lat: Double, lon: Double): Terreno {
        val con = conectar("${base(servidor)}/v1/terreno?lat=$lat&lon=$lon").apply { connectTimeout = 5_000; readTimeout = 30_000 }
        val texto = (if (con.responseCode == 200) con.inputStream else con.errorStream).bufferedReader().readText()
        val js = JSONObject(texto)
        if (con.responseCode != 200) error(js.optString("error", "el servidor respondió ${con.responseCode}"))
        val g = js.optJSONObject("geologia")
        return Terreno(if (js.has("pendiente")) js.getDouble("pendiente") else null, if (js.has("desnivel")) js.getDouble("desnivel") else null, js.optString("fuente"),
            g?.optString("texto").orEmpty(), g?.optString("terreno").orEmpty(), g?.optString("suelo").orEmpty())
    }

    /** "192.168.1.5" → http://192.168.1.5:8000 · "https://algo.trycloudflare.com/CLAVE" queda igual (internet, con clave). */
    private fun base(s: String): String {
        val u = s.trim().removeSuffix("/").let { if (it.startsWith("http")) it else "http://$it" }
        val resto = u.substringAfter("//"); val host = resto.substringBefore("/")
        if (u.startsWith("https") || host.contains(":")) return u
        return u.substringBefore("//") + "//" + host + ":8000" + resto.removePrefix(host)
    }
}
