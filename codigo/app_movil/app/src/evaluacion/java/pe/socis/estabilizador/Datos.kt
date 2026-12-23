package pe.socis.estabilizador

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Lo que dice un ítem: valor, estado (ok | revisar | problema | nd | info) y por qué. */
data class Valor(val valor: String, val estado: String, val porque: String = "") {
    fun json() = JSONObject().put("valor", valor).put("estado", estado).put("porque", porque)
    companion object {
        fun de(o: JSONObject) = Valor(o.optString("valor"), o.optString("estado"), o.optString("porque"))
    }
}

/** Decisión del inspector sobre un valor del modelo. Se guarda junto a la predicción (sirve para reentrenar). */
data class Revision(val decision: String, val valor: Valor)   // decision: confirmado | corregido | no_se_ve

class Foto(
    val id: String,
    val toma: Toma,
    val uri: String,
    val tipoDano: String = "",
    val inclinacion: Float = 0f,
    val giro: Float = 0f,
    val movimiento: Float = 0f,
    val listo: Boolean = false,
    val nitida: Boolean = true,
    val nota: String = "",
) {
    var items: Map<String, Valor> = emptyMap()     // lo que devolvió el servidor
    var extra: JSONObject? = null                  // grietas, medidas, fachada_completa…
    var capa: String? = null                       // archivo con la foto marcada
    var error: String? = null
    val analizada get() = items.isNotEmpty()
    val analizable get() = toma.analisis != null

    fun json(): JSONObject = JSONObject().put("id", id).put("toma", toma.name).put("uri", uri).put("tipoDano", tipoDano)
        .put("inclinacion", inclinacion.toDouble()).put("giro", giro.toDouble()).put("movimiento", movimiento.toDouble())
        .put("listo", listo).put("nitida", nitida).put("nota", nota)
        .put("items", JSONObject().also { o -> items.forEach { (k, v) -> o.put(k, v.json()) } })
        .put("extra", extra ?: JSONObject()).put("capa", capa ?: "").put("error", error ?: "")

    companion object {
        fun de(o: JSONObject) = Foto(
            o.getString("id"), Toma.valueOf(o.getString("toma")), o.getString("uri"), o.optString("tipoDano"),
            o.optDouble("inclinacion").toFloat(), o.optDouble("giro").toFloat(), o.optDouble("movimiento").toFloat(),
            o.optBoolean("listo"), o.optBoolean("nitida", true), o.optString("nota"),
        ).apply {
            val it = o.optJSONObject("items") ?: JSONObject()
            items = it.keys().asSequence().associateWith { k -> Valor.de(it.getJSONObject(k)) }
            extra = o.optJSONObject("extra")
            capa = o.optString("capa").ifEmpty { null }
            error = o.optString("error").ifEmpty { null }
        }
    }
}

class Vivienda(val id: String, val creada: Long) {
    val respuestas = mutableMapOf<String, String>()
    val fotos = mutableListOf<Foto>()
    val revisiones = mutableMapOf<String, Revision>()
    var lat: Double? = null
    var lon: Double? = null
    var precisionM: Float? = null

    val nombre get() = respuestas["A2"]?.takeIf { it.isNotBlank() } ?: "Vivienda sin dirección"
    val fachada get() = fotos.firstOrNull { it.toma == Toma.FRENTE && it.analizada && it.extra?.optBoolean("fachada_completa") == true }
        ?: fotos.firstOrNull { it.toma == Toma.FRENTE && it.analizada }

    fun json(): JSONObject = JSONObject().put("id", id).put("creada", creada)
        .put("respuestas", JSONObject(respuestas.toMap()))
        .put("fotos", JSONArray().also { a -> fotos.forEach { a.put(it.json()) } })
        .put("revisiones", JSONObject().also { o -> revisiones.forEach { (k, r) -> o.put(k, r.valor.json().put("decision", r.decision)) } })
        .put("lat", lat ?: JSONObject.NULL).put("lon", lon ?: JSONObject.NULL).put("precision_m", precisionM ?: JSONObject.NULL)

    companion object {
        fun de(o: JSONObject) = Vivienda(o.getString("id"), o.getLong("creada")).apply {
            // nombres viejos de opciones del método (No se ve, Industrial sólido…) → nombres nuevos de la norma
            o.optJSONObject("respuestas")?.let { r -> r.keys().forEach { k -> val x = r.getString(k); respuestas[k] = if (k.startsWith("IV_")) Reglas.RENOMBRES[x] ?: x else x } }
            o.optJSONArray("fotos")?.let { a -> for (i in 0 until a.length()) fotos.add(Foto.de(a.getJSONObject(i))) }
            o.optJSONObject("revisiones")?.let { r -> r.keys().forEach { k -> val x = r.getJSONObject(k); revisiones[k] = Revision(x.optString("decision"), Valor.de(x)) } }
            lat = o.optDouble("lat").takeUnless { it.isNaN() }; lon = o.optDouble("lon").takeUnless { it.isNaN() }
            precisionM = o.optDouble("precision_m").takeUnless { it.isNaN() }?.toFloat()
        }
    }
}

/** Una vivienda = un JSON en files/viviendas/<id>.json; sus fotos marcadas en files/viviendas/<id>/. */
class Almacen(private val ctx: Context) {
    private val dir = File(ctx.filesDir, "viviendas").apply { mkdirs() }
    fun carpeta(v: Vivienda) = File(dir, v.id).apply { mkdirs() }
    fun guardar(v: Vivienda) = File(dir, "${v.id}.json").writeText(v.json().toString(1))
    fun todas(): List<Vivienda> = dir.listFiles { f -> f.extension == "json" }.orEmpty()
        .mapNotNull { runCatching { Vivienda.de(JSONObject(it.readText())) }.getOrNull() }
        .sortedByDescending { it.creada }
    fun nueva(): Vivienda = Vivienda("V" + java.text.SimpleDateFormat("yyyyMMdd_HHmmss", java.util.Locale.US).format(java.util.Date()), System.currentTimeMillis())
    fun borrar(v: Vivienda) { File(dir, "${v.id}.json").renameTo(File(dir, "${v.id}.json.borrada")) }   // no se borra de verdad
}
