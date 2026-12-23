package pe.socis.estabilizador

import kotlin.math.abs

/** Una fila de la ficha final. */
data class Fila(val item: Item, val valor: Valor, val origen: String)

object Estados {
    val orden = listOf("problema", "revisar", "nd", "ok", "info")
    fun peor(a: String, b: String) = if (orden.indexOf(a).let { if (it < 0) 9 else it } <= orden.indexOf(b).let { if (it < 0) 9 else it }) a else b
    fun etiqueta(e: String) = when (e) {
        "ok" -> "Cumple"; "revisar" -> "Dudoso"; "problema" -> "No cumple"
        "nd" -> "No se pudo determinar"; else -> "Dato"
    }
    /** 17-dic («no se entiende»): en irregularidades y daños lo que importa es si HAY o no, no si «cumple». */
    fun etiqueta(codigo: String, e: String) = if (codigo.startsWith("D") || codigo.startsWith("F")) when (e) {
        "ok" -> "No hay"; "revisar" -> "Dudoso"; "problema" -> "Sí hay"; "nd" -> "No se pudo determinar"; else -> "Dato" } else etiqueta(e)
}

private fun num(s: String?) = s?.replace(',', '.')?.trim()?.toDoubleOrNull()
private fun f1(x: Double) = "%.1f".format(x)

object Evaluar {
    /** Qué dice el modelo de un ítem (antes de la revisión). La fachada principal da los ítems de la fachada;
     *  grietas y humedad juntan TODAS las fotos analizadas. */
    fun delModelo(v: Vivienda, codigo: String): Valor? {
        if (codigo == "F1" || codigo == "F2") {
            val fs = v.fotos.filter { it.analizada && it.items.containsKey(codigo) }
            if (fs.isEmpty()) return null
            var estado = "info"; val partes = mutableListOf<String>()
            fs.forEachIndexed { i, f ->
                val x = f.items.getValue(codigo); estado = Estados.peor(x.estado, estado)
                partes += "${f.toma.nombre}${if (f.tipoDano.isNotEmpty()) " (${f.tipoDano})" else ""} ${i + 1}: ${x.valor}"
            }
            return Valor(partes.joinToString("\n"), estado, fs.first().items.getValue(codigo).porque)
        }
        return v.fachada?.items?.get(codigo)
    }

    /** Valor final de un ítem: revisión del inspector > modelo; respuestas del formulario; cálculos. */
    fun final(v: Vivienda, item: Item): Fila? {
        val r = v.respuestas
        return when (item.fuente) {
            Fuente.FORMULARIO -> r[item.codigo]?.takeIf { it.isNotBlank() }?.let { Fila(item, Valor(it + (if (item.unidad.isNotEmpty()) " ${item.unidad}" else ""), estadoRespuesta(item, it)), "Inspector") }
            Fuente.SENSOR -> v.lat?.let { Fila(item, Valor("%.6f, %.6f".format(v.lat, v.lon) + (v.precisionM?.let { " (±%.0f m)".format(it) } ?: ""), "info"), "GPS del celular") }
            Fuente.MODELO -> {
                val rev = v.revisiones[item.codigo]
                val mod = delModelo(v, item.codigo)
                when {
                    rev != null -> Fila(item, rev.valor, if (rev.decision == "confirmado") "Modelo, confirmado por el inspector" else "Corregido por el inspector")
                    mod != null -> Fila(item, mod, "Modelo (sin revisar)")
                    item.codigo == "A6" && num(r["A8"]) != null -> Fila(item, Valor(r["A8"]!!, "info", "Dato del propietario"), "Inspector")
                    else -> null
                }
            }
            Fuente.CALCULO -> calcular(v, item)?.let { Fila(item, it, "Cálculo") }
        }
    }

    /** Respuestas que por sí solas ya son un hallazgo. */
    private fun estadoRespuesta(item: Item, s: String) = when (item.codigo) {
        "B4" -> if (s == "Sí") "problema" else "info"
        "D6" -> if (s == "No") "revisar" else "info"
        "D7" -> when (s) { "Ninguno" -> "problema"; "Algunos" -> "revisar"; else -> "info" }
        "D8" -> if (s == "No") "problema" else "info"
        "E2" -> if (s != "No") "revisar" else "info"
        "E3" -> "revisar"
        "T1" -> if (s == "No verificado") "nd" else "info"
        else -> "info"
    }

    fun pisos(v: Vivienda): Int? {
        val m = v.revisiones["A6"]?.valor?.valor ?: delModelo(v, "A6")?.valor
        return num(m?.filter { it.isDigit() || it == '.' })?.toInt() ?: num(v.respuestas["A8"])?.toInt()
    }

    /** altura libre del 1er piso en cm: wincha > revisión > modelo ("P1 2.42 m") */
    private fun alturaPiso(v: Vivienda): Double? {
        num(v.respuestas["W4"])?.let { return it }
        val s = v.revisiones["C7"]?.valor?.valor ?: delModelo(v, "C7")?.valor ?: return null
        return Regex("P1 ([0-9.]+)").find(s)?.groupValues?.get(1)?.toDoubleOrNull()?.times(100)
    }

    fun calcular(v: Vivienda, item: Item): Valor? {
        val r = v.respuestas
        return when (item.codigo) {
            "B11" -> {
                val h5 = num(r["B7"]) ?: return null; val hl = num(r["B6h"]) ?: return null
                val j = (h5 - 5 * hl) / 5 * 10                     // mm
                val e = when { j in 10.0..15.0 -> "ok"; j in 8.0..20.0 -> "revisar"; else -> "problema" }
                Valor("${f1(j)} mm", e, "E.070-2006 4.1.2: mínimo 10 mm, máximo 15 mm (o 2 × tolerancia + 4 mm). Juntas gruesas debilitan el muro.")
            }
            "B12" -> {
                val b1 = r["B1"] ?: return null
                when {
                    b1 == "Pandereta" || r["B4"] == "Sí" -> Valor("pandereta en muro portante", "problema", "E.070 Tabla 2: la unidad tubular no se permite en muros portantes en zonas 2 a 4.")
                    b1 == "King Kong 18 huecos industrial" -> Valor("unidad hueca (≈ 40–45 % de vacíos)", "revisar",
                        "E.070 (numeral por confirmar) 3.24: hueca si el área neta < 70 %. La Tabla 2 la restringe en muros portantes de zona 4: lo define el ingeniero.")
                    b1 == "King Kong artesanal" -> Valor("sólido artesanal", if ((pisos(v) ?: 1) >= 4) "problema" else "ok", "E.070 Tabla 2: artesanal sí hasta 3 pisos; no en 4 pisos a más.")
                    else -> Valor(b1, "ok", "Unidad sólida industrial o bloque: permitida.")
                }
            }
            "C8" -> {
                val t = num(r["B5"]) ?: return null; val h = alturaPiso(v) ?: return null
                Valor("t = ${f1(t)} cm · h/20 = ${f1(h / 20)} cm", if (t >= h / 20) "ok" else "problema", "E.070 Art. 19: t ≥ h/20 (h = altura libre entre arriostres).")
            }
            "C9" -> {
                val n = pisos(v) ?: return null
                val liviano = r["C10"] == "Calamina o eternit"
                val max = if (liviano) 3 else 5
                Valor("$n pisos (máximo $max${if (liviano) " con techo liviano" else ""})", if (n <= max) "ok" else "problema",
                    "E.070 Art. 22.f: confinada ≤ 5 pisos o 15 m; Art. 16: diafragma flexible ≤ 3 pisos.")
            }
            "C12" -> {
                val ap = num(r["A7"]) ?: return null; val t = (num(r["B5"]) ?: return null) / 100
                val lx = num(r["G1"]); val ly = num(r["G2"]); if (lx == null && ly == null) return null
                val n = pisos(v) ?: return null
                val s = when (r["E1"]) { "Roca" -> 1.0; "Grava" -> 1.1; else -> 1.2 }       // sin Vs se usa el mayor del rango
                val k = if (r["B1"] == "King Kong artesanal") 40.0 else 60.0
                val req = 0.45 * 1.0 * s * n / k
                val dx = lx?.let { it * t / ap }; val dy = ly?.let { it * t / ap }
                val ok = listOfNotNull(dx, dy).all { it >= req }
                Valor(listOfNotNull(dx?.let { "X ${"%.2f".format(100 * it)} %" }, dy?.let { "Y ${"%.2f".format(100 * it)} %" }).joinToString(" · ") +
                    " · requerida ${"%.2f".format(100 * req)} %", if (ok) "ok" else "problema",
                    "Z = 0,45 · U = 1 · S = $s (por el suelo observado) · N = $n · k = ${k.toInt()}. Verificar con Civil.")
            }
            "F3" -> when (r["B10"]) {
                "Con acero expuesto" -> Valor("acero expuesto", "problema", "Marcado por el inspector.")
                "Con cangrejeras" -> Valor("cangrejeras", "revisar", "Marcado por el inspector.")
                "Buena" -> Valor("no se observa", "ok", "Marcado por el inspector.")
                else -> null
            }
            else -> null
        }
    }

    /** Comparación wincha vs modelo (sale en el bloque de validación). */
    fun validacion(v: Vivienda): List<String> {
        val med = v.fachada?.extra?.optJSONObject("medidas") ?: return emptyList()
        fun cm(arr: String, i: Int): Double? {
            val a = med.optJSONArray(arr) ?: return null
            if (a.length() == 0) return null
            val o = a.getJSONObject(if (i < 0) a.length() - 1 else i).optJSONArray("cm") ?: return null
            return (o.getDouble(0) + o.getDouble(1)) / 2
        }
        val out = mutableListOf<String>()
        fun par(nombre: String, w: String, m: Double?) {
            val x = num(v.respuestas[w]) ?: return
            out += if (m == null) "$nombre: wincha ${f1(x)} cm · modelo sin medida"
            else "$nombre: wincha ${f1(x)} · modelo ${f1(m)} → ${if (m >= x) "+" else "−"}${f1(abs(m - x))} cm (${"%.1f".format(100 * (m - x) / x)} %)"
        }
        par("Columna izquierda", "W1", cm("columnas", 0)); par("Columna derecha", "W2", cm("columnas", -1)); par("Paño de muro", "W3", cm("muros", 0))
        return out
    }

    fun ficha(v: Vivienda): Map<Bloque, List<Fila>> =
        Catalogo.items.filter { it.visible(v.respuestas) && it.codigo != "A0" }.mapNotNull { final(v, it) }.groupBy { it.item.bloque }

    /** Ítems con hallazgo (no cumple / dudoso), para el resumen de arriba. */
    fun hallazgos(v: Vivienda) = ficha(v).values.flatten().filter { it.valor.estado == "problema" || it.valor.estado == "revisar" }
        .sortedBy { Estados.orden.indexOf(it.valor.estado) }

    fun pendientesRevision(v: Vivienda) = Catalogo.delModelo.count { delModelo(v, it.codigo) != null && v.revisiones[it.codigo] == null }

    fun faltanObligatorias(v: Vivienda, p: Paso) = Catalogo.delPaso(p).filter { it.obligatorio && it.visible(v.respuestas) && v.respuestas[it.codigo].isNullOrBlank() }
}
