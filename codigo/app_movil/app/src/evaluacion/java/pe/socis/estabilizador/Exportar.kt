package pe.socis.estabilizador

import android.content.Context
import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import androidx.core.content.FileProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Ficha en PDF (para el ingeniero) y JSON completo (predicción + corrección: sirve para reentrenar los modelos). */
object Exportar {
    private const val W = 595; private const val H = 842; private const val M = 40   // A4 en puntos

    private fun color(e: String) = when (e) {
        "ok" -> 0xFF2E9E5B.toInt(); "revisar" -> 0xFFC98F00.toInt(); "problema" -> 0xFFD64545.toInt(); "nd" -> 0xFF777777.toInt(); else -> 0xFF333333.toInt()
    }

    fun pdf(ctx: Context, v: Vivienda): File {
        val doc = PdfDocument()
        var n = 0
        var pag = doc.startPage(PdfDocument.PageInfo.Builder(W, H, ++n).create())
        var c: Canvas = pag.canvas
        var y = M.toFloat()
        val txt = Paint().apply { textSize = 9.5f; isAntiAlias = true }
        val neg = Paint(txt).apply { typeface = Typeface.DEFAULT_BOLD }
        val tit = Paint(neg).apply { textSize = 15f }
        val sub = Paint(neg).apply { textSize = 11.5f }
        val gris = Paint(txt).apply { color = 0xFF777777.toInt(); textSize = 8.5f }

        fun nuevaPagina() { doc.finishPage(pag); pag = doc.startPage(PdfDocument.PageInfo.Builder(W, H, ++n).create()); c = pag.canvas; y = M.toFloat() }
        fun lineas(s: String, p: Paint, ancho: Float): List<String> = s.split('\n').flatMap { parrafo ->
            val out = mutableListOf<String>(); var l = ""
            parrafo.split(' ').forEach { w -> val t = if (l.isEmpty()) w else "$l $w"; if (p.measureText(t) > ancho && l.isNotEmpty()) { out += l; l = w } else l = t }
            out += l; out
        }
        fun escribir(s: String, p: Paint, x: Float = M.toFloat(), ancho: Float = (W - 2 * M).toFloat(), salto: Float = 3f) {
            lineas(s, p, ancho).forEach { if (y > H - M) nuevaPagina(); c.drawText(it, x, y + p.textSize, p); y += p.textSize * 1.3f }
            y += salto
        }

        escribir("Ficha de evaluación de vulnerabilidad sísmica", tit)
        escribir("${v.nombre} · ${v.id} · ${SimpleDateFormat("d MMM yyyy, HH:mm", Locale("es")).format(Date(v.creada))}", txt)
        escribir("Tamizaje preliminar a partir de fotos de celular y de la inspección. No reemplaza la evaluación de un ingeniero.", gris, salto = 8f)

        // foto marcada de la fachada
        v.fachada?.capa?.let { BitmapFactory.decodeFile(it) }?.let { bmp ->
            val ancho = W - 2 * M; val alto = (ancho * bmp.height / bmp.width).coerceAtMost(300)
            val anchoReal = alto * bmp.width / bmp.height
            c.drawBitmap(bmp, null, Rect(M, y.toInt(), M + anchoReal, y.toInt() + alto), null); y += alto + 8
        }

        // 17-dic: resultado con SEMÁFORO, igual que la pantalla de la ficha (Ficha.kt)
        val iv = Indice.calcular(v.respuestas)
        val colCat = when (iv.categoria) { "BAJA" -> 0xFF2E9E5B.toInt(); "MEDIA" -> 0xFFC98F00.toInt(); "ALTA" -> 0xFFD64545.toInt(); else -> 0xFF777777.toInt() }
        val colClase = mapOf('A' to 0xFF2E9E5B.toInt(), 'B' to 0xFF8BC34A.toInt(), 'C' to 0xFFF08C00.toInt(), 'D' to 0xFFD64545.toInt())
        if (y > H - 260) nuevaPagina()
        escribir("VULNERABILIDAD SÍSMICA (SOCIS-IVA v4.1)", Paint(neg).apply { textSize = 9f; color = 0xFF44505C.toInt() }, salto = 0f)
        escribir(iv.categoria ?: iv.salida.uppercase(), Paint(neg).apply { textSize = 26f; color = colCat }, salto = 2f)
        if (iv.salida != "Fuera de alcance") {
            escribir(if (iv.ivnMax - iv.ivnMin < 0.5) "Índice %.0f de 100".format(iv.ivnMin) else "Índice entre %.0f y %.0f de 100".format(iv.ivnMin, iv.ivnMax), txt, salto = 4f)
            // barra 0–100: BAJA · MEDIA · ALTA y el índice (punto o tramo)
            val x0 = M.toFloat(); val ancho = 300f; val yb = y + 6f; val alto = 8f
            fun xi(d: Double) = x0 + (d.coerceIn(0.0, 100.0) / 100 * ancho).toFloat()
            val p = Paint().apply { isAntiAlias = true }
            p.color = 0xFF2E9E5B.toInt(); c.drawRect(x0, yb, xi(Indice.CORTE_MEDIA), yb + alto, p)
            p.color = 0xFFC98F00.toInt(); c.drawRect(xi(Indice.CORTE_MEDIA), yb, xi(Indice.CORTE_ALTA), yb + alto, p)
            p.color = 0xFFD64545.toInt(); c.drawRect(xi(Indice.CORTE_ALTA), yb, x0 + ancho, yb + alto, p)
            if (iv.ivnMax - iv.ivnMin >= 0.5) { p.color = 0x5517222D; c.drawRect(xi(iv.ivnMin), yb - 4, xi(iv.ivnMax), yb + alto + 4, p) }
            listOf(iv.ivnMin, iv.ivnMax).distinct().forEach { d -> p.color = android.graphics.Color.WHITE; c.drawCircle(xi(d), yb + alto / 2, 7f, p); p.color = 0xFF17222D.toInt(); c.drawCircle(xi(d), yb + alto / 2, 4.5f, p) }
            val chico = Paint(txt).apply { textSize = 7.5f }
            chico.color = 0xFF2E9E5B.toInt(); c.drawText("BAJA", x0, yb + alto + 11, chico)
            chico.color = 0xFFC98F00.toInt(); c.drawText("MEDIA", xi(Indice.CORTE_MEDIA), yb + alto + 11, chico)
            chico.color = 0xFFD64545.toInt(); c.drawText("ALTA", x0 + ancho - chico.measureText("ALTA"), yb + alto + 11, chico)
            y = yb + alto + 18
        }
        iv.alertas.forEach { escribir("ALERTA: $it", Paint(neg).apply { color = 0xFFD64545.toInt() }, salto = 0f) }
        y += 4
        // semáforo de los 11 parámetros: círculo de color (gajos si es rango, gris sin dato), parámetro, clase y peso
        escribir("Semáforo de los 11 parámetros", sub, salto = 0f)
        escribir("A mejor · B · C · D peor · gris = sin dato · varios colores = clase aún no definida", gris, salto = 3f)
        val r = 7f
        Indice.PARAMETROS.forEach { par ->
            if (y > H - M - 20) nuevaPagina()
            val cl = Indice.clases(v.respuestas, par)
            val sinDato = iv.pendientes.any { it.n == par.n }
            val cx = M + r; val cy = y + r + 1
            val p = Paint().apply { isAntiAlias = true }
            val ov = android.graphics.RectF(cx - r, cy - r, cx + r, cy + r)
            if (sinDato || cl.isEmpty()) { p.color = 0xFFBDBDBD.toInt(); c.drawCircle(cx, cy, r, p) }
            else { val pasoA = 360f / cl.length; cl.forEachIndexed { i, l -> p.color = colClase[l] ?: 0xFFBDBDBD.toInt(); c.drawArc(ov, -90f + i * pasoA, pasoA, true, p) } }
            if (!sinDato && cl.length == 1) c.drawText(cl, cx - Paint(neg).apply { textSize = 8f }.measureText(cl) / 2, cy + 3, Paint(neg).apply { textSize = 8f; color = android.graphics.Color.WHITE })
            val clase = when { sinDato -> "sin dato"; cl.length == 1 -> "clase $cl"; else -> "entre ${cl.first()} y ${cl.last()}" } + (if (Indice.aMano(v.respuestas, par)) " (cambiado a mano)" else "")
            c.drawText("P${par.n} · ${par.nombre}", M + 2 * r + 8, y + 9, neg)
            c.drawText("$clase · peso %.2f".format(par.peso).replace('.', ','), M + 2 * r + 8 + 260f, y + 9, txt)
            y += 2 * r + 5
        }
        y += 4
        // por qué sale así: los 3 que más pesan
        val aporte = Indice.PARAMETROS.map { par -> val cl = Indice.clases(v.respuestas, par); par to cl.maxOf { par.k[Indice.LETRAS.indexOf(it)] * par.peso } }
            .filter { it.second > 0 }.sortedByDescending { it.second }.take(3)
        if (iv.salida != "Fuera de alcance" && aporte.isNotEmpty()) {
            escribir("Por qué sale así: lo que más pesa en el índice", sub, salto = 2f)
            aporte.forEachIndexed { i, (par, _) -> val cl = Indice.clases(v.respuestas, par)
                escribir("${i + 1}. P${par.n} ${par.nombre} (${if (cl.length == 1) cl else "${cl.first()}–${cl.last()}"})", txt, salto = 0f) }
            y += 4
        }
        v.respuestas["IV_TIPOLOGIA"]?.takeIf { it.isNotEmpty() }?.let { escribir("Datos de partida: modelo de vivienda $it (croquis general, medidas aproximadas; revisados por el inspector)", txt, salto = 0f) }
        Indice.p3(v.respuestas)?.detalle()?.takeIf { it.isNotEmpty() }?.let { escribir("Resistencia $it", txt, salto = 0f) }
        v.respuestas["IV_ORTO_AREA"]?.takeIf { it.isNotEmpty() }?.let { escribir("Techo en ortofoto: $it m², perímetro ${v.respuestas["IV_ORTO_PERIM"]} m", txt, salto = 0f) }
        v.respuestas["IV_SUELO"]?.takeIf { it.isNotEmpty() }?.let { escribir("Suelo (no entra en el índice): $it", txt, salto = 0f) }
        if (v.respuestas["IV_TORSION"] == "Sí") escribir("Indicio de torsión en planta", txt, salto = 0f)
        listOf("IV_V_H" to "altura libre (m)", "IV_V_L" to "longitud libre (m)", "IV_V_E" to "espesor (cm)", "IV_V_SUP" to "apoyo arriba", "IV_V_BOR" to "bordes con columna", "IV_V_LAD" to "ladrillo")
            .mapNotNull { (k, t) -> v.respuestas[k]?.takeIf { it.isNotEmpty() }?.let { "$t: $it" } }.takeIf { it.isNotEmpty() }
            ?.let { escribir("Muro con riesgo de volcar · " + it.joinToString(" · "), txt, salto = 0f) }
        y += 8

        // lo que se vio en la casa, por zona (como en la pantalla)
        escribir("Lo que se vio en la casa", sub, salto = 2f)
        val fichaZ = Evaluar.ficha(v)
        listOf(Bloque.ELEMENTOS to "Elementos y confinamiento", Bloque.IRREGULARIDADES to "Irregularidades", Bloque.PATOLOGIAS to "Daños").forEach { (bq, nom) ->
            val fs = fichaZ[bq].orEmpty().filter { it.valor.estado in setOf("ok", "revisar", "problema") }
            if (fs.isEmpty()) return@forEach
            val mal = fs.count { it.valor.estado == "problema" }; val duda = fs.count { it.valor.estado == "revisar" }; val bien = fs.count { it.valor.estado == "ok" }
            val elem = bq == Bloque.ELEMENTOS
            escribir("$nom: " + listOfNotNull(if (mal > 0) "$mal ${if (elem) "no cumple" else "sí hay"}" else null, if (duda > 0) "$duda dudoso(s)" else null,
                if (bien > 0) "$bien ${if (elem) "cumple(n)" else "no hay"}" else null).joinToString(" · "),
                Paint(neg).apply { color = color(if (mal > 0) "problema" else if (duda > 0) "revisar" else "ok") }, salto = 0f)
            fs.filter { it.valor.estado != "ok" }.forEach { escribir("   • ${it.item.nombre}: ${it.valor.valor.replace('\n', ' ')}", Paint(txt).apply { color = color(it.valor.estado) }, salto = 0f) }
        }
        y += 8

        Evaluar.ficha(v).forEach { (b, filas) ->
            if (y > H - 120) nuevaPagina()
            escribir(b.titulo, sub, salto = 4f)
            filas.forEach { f ->
                if (y > H - 60) nuevaPagina()
                val y0 = y
                escribir(f.item.nombre, neg, ancho = 190f, salto = 0f); val y1 = y; y = y0
                escribir(f.valor.valor, txt, x = M + 200f, ancho = 210f, salto = 0f); val y2 = y; y = y0
                if (f.valor.estado != "info") escribir(Estados.etiqueta(f.item.codigo, f.valor.estado), Paint(neg).apply { color = color(f.valor.estado); textSize = 8.5f }, x = M + 420f, ancho = 95f, salto = 0f)
                y = maxOf(y, y1, y2)
                val nota = listOf(f.item.norma, f.valor.porque, f.origen).filter { it.isNotBlank() }.joinToString(" · ")
                escribir(nota, gris, x = M + 10f, salto = 5f)
            }
            if (b == Bloque.VALIDACION) Evaluar.validacion(v).forEach { escribir(it, txt) }
            y += 6
        }
        escribir("Generado con Evaluación Sísmica V1 (${BuildConfig.VERSION_NAME}). Modelos: ${v.fotos.firstOrNull { it.analizada }?.extra?.optString("version") ?: "sin analizar"}.", gris)
        doc.finishPage(pag)
        val f = File(File(ctx.filesDir, "fichas").apply { mkdirs() }, "ficha_${v.id}.pdf")
        f.outputStream().use { doc.writeTo(it) }; doc.close()
        return f
    }

    fun json(ctx: Context, v: Vivienda): File {
        val o = v.json().put("ficha", org.json.JSONObject().also { fo ->
            Evaluar.ficha(v).values.flatten().forEach { fo.put(it.item.codigo, it.valor.json().put("origen", it.origen)) }
        })
        val iv = Indice.calcular(v.respuestas)       // para el mapa: junto con lat/lon de la vivienda
        o.put("vulnerabilidad", org.json.JSONObject().put("metodo", "SOCIS-IVA v4.1").put("categoria", iv.categoria ?: "no determinable")
            .put("salida", iv.salida).put("ivn_min", iv.ivnMin).put("ivn_max", iv.ivnMax).put("alertas", iv.alertas.size)
            .put("clases", org.json.JSONObject().also { j -> Indice.PARAMETROS.forEach { p -> j.put("P${p.n}", org.json.JSONObject()
                .put("usada", Indice.clases(v.respuestas, p)).put("calculada", Reglas.automatica(v.respuestas, p.n) ?: "").put("a_mano", Indice.aMano(v.respuestas, p))) } }))
        return File(File(ctx.filesDir, "fichas").apply { mkdirs() }, "vivienda_${v.id}.json").apply { writeText(o.toString(1)) }
    }

    fun compartir(ctx: Context, archivos: List<File>) {
        val uris = ArrayList(archivos.map { FileProvider.getUriForFile(ctx, ctx.packageName + ".archivos", it) })
        val i = Intent(if (uris.size == 1) Intent.ACTION_SEND else Intent.ACTION_SEND_MULTIPLE).apply {
            type = if (uris.size == 1 && archivos[0].extension == "pdf") "application/pdf" else "*/*"
            if (uris.size == 1) putExtra(Intent.EXTRA_STREAM, uris[0]) else putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        ctx.startActivity(Intent.createChooser(i, "Compartir ficha"))
    }
}
