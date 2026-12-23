package pe.socis.estabilizador

/**
 * Modelos de vivienda preparados por Civil (croquis generales, no de casas reales). El inspector elige el que más se
 * parece y sus datos se cargan como PUNTO DE PARTIDA; después corrige en campo.
 * Los muros se leyeron de los planos (14-dic-2026): los largos son APROXIMADOS (la mayoría de planos no trae cotas),
 * el espesor de 13 cm es supuesto y el confinamiento se infiere de las columnas dibujadas. Falta que Civil los valide.
 * Generado por script; no editar los números a mano sin avisar.
 */
class Tipologia(val modelo: Int, val pisos: Int, val menor: Double, val mayor: Double, val areaTechada: Int, val altura: String,
                val murosCsv: String,
                val tipicoCsv: String = "", val ultimoCsv: String = "",
                /** el último nivel de la lámina es una azotea sin piso habitable (Modelo 6): no se evalúa como piso */
                val ultimoAzotea: Boolean = false) {
    val nombre get() = "Modelo $modelo"
    val muros get() = murosCsv.split(';').map { val p = it.split(','); Reglas.Muro(p[0], p[1].toDouble(), p[2].toDouble(), p[3]) }
    val planta get() = "tipologias/m${modelo}_planta.png"
    val elevacion get() = "tipologias/m${modelo}_elevacion.png"

    /** Resumen por piso para mostrarlo ANTES de elegir el modelo: muros confinados (X / Y, en m de muro) y total de muros. */
    fun resumenPisos(): List<String> {
        fun resumen(csv: String): String? {
            if (csv.isEmpty()) return null
            val m = csv.split(';').map { val p = it.split(','); Reglas.Muro(p[0], p[1].toDouble(), p[2].toDouble(), p[3]) }
            fun l(d: String) = m.filter { it.dir == d && it.confinado == "Sí" }.sumOf { it.largo }
            return "%d muros · confinados %.1f m en X y %.1f m en Y".format(m.size, l("X"), l("Y"))
        }
        val tip = if (ultimoAzotea) (if (pisos <= 2) "piso 2" else "pisos 2 a $pisos") else if (pisos >= 3) (if (pisos == 3) "piso 2" else "pisos 2 a ${pisos - 1}") else null
        return buildList {
            add("1.er piso: " + (resumen(murosCsv) ?: "sin leer"))
            if (tip != null) add("Piso típico ($tip): " + (resumen(tipicoCsv) ?: "sin leer, lo llena el inspector con la lámina"))
            add(if (ultimoAzotea) "Último nivel: azotea, sin piso habitable" else "Último piso (piso $pisos): " + (resumen(ultimoCsv) ?: "sin leer, lo llena el inspector con la lámina"))
        }
    }

    /** Una lámina por piso, con su resumen, para verla en el croquis (pedido del 16-dic: imagen de cada piso, no solo texto). */
    class Piso(val titulo: String, val ruta: String, val resumen: String)
    fun pisosConImagen(): List<Piso> {
        val r = resumenPisos()
        val tip = if (ultimoAzotea) (if (pisos <= 2) "piso 2" else "pisos 2 a $pisos") else if (pisos >= 3) (if (pisos == 3) "piso 2" else "pisos 2 a ${pisos - 1}") else null
        return buildList {
            add(Piso("1.er piso", planta, r[0].substringAfter(": ")))
            if (tip != null) add(Piso("Piso típico ($tip)", "tipologias/m${modelo}_tipico.png", r[1].substringAfter(": ")))
            add(Piso(if (ultimoAzotea) "Azotea" else "Último piso (piso $pisos)", "tipologias/m${modelo}_ultimo.png", r.last().substringAfter(": ")))
            add(Piso("Vista de frente", elevacion, "$pisos pisos"))
        }
    }

    /** respuestas que se cargan al elegirlo */
    fun respuestas(): Map<String, String> = buildMap {
        put("IV_TIPOLOGIA", modelo.toString())
        put("IV_MUROS", Reglas.murosTexto(muros))
        put("IV_P3_N", pisos.toString())
        put("IV_P3_AT", areaTechada.toString())
        put("IV_P6_MENOR", menor.toString())
        put("IV_P6_MAYOR", mayor.toString())
        if (altura.isNotEmpty()) put("IV_P3_H", altura)
        // pisos superiores leídos de las láminas de Civil (solo los modelos que ya se leyeron): áreas de muro confinado por dirección y total
        fun piso(pref: String, csv: String) {
            if (csv.isEmpty()) return
            val m = csv.split(';').map { val p = it.split(','); Reglas.Muro(p[0], p[1].toDouble(), p[2].toDouble(), p[3]) }.filter { it.largo >= 1.2 }
            fun a(d: String) = m.filter { it.dir == d && it.confinado == "Sí" }.sumOf { it.largo * it.espesorCm / 100 }
            put(pref + "AX", "%.2f".format(java.util.Locale.US, a("X"))); put(pref + "AY", "%.2f".format(java.util.Locale.US, a("Y")))
            put(pref + "MT", "%.2f".format(java.util.Locale.US, m.sumOf { it.largo * it.espesorCm / 100 }))
        }
        if (pisos >= 3) { piso("IV_PC_", tipicoCsv); if (tipicoCsv.isNotEmpty()) put("IV_PC_PISO", "2") }
        piso("IV_PU_", ultimoCsv)
    }

    companion object {
        val TODAS = listOf(
        Tipologia(1, 3, 6.1, 13.0, 75, "",
            "Y,4.14,13,Sí;Y,4.69,13,Sí;Y,4.14,13,Sí;Y,4.14,13,Sí;Y,4.69,13,Sí;Y,4.14,13,Sí;X,2.81,13,Sí;X,2.81,13,Sí;X,2.17,13,No;X,2.07,13,No;X,2.07,13,No;X,2.7,13,No;Y,1.21,13,No;Y,1.05,13,No;Y,1.68,13,No",
            "Y,3.85,13,Sí;Y,4.49,13,Sí;Y,3.9,13,Sí;Y,3.85,13,Sí;Y,4.49,13,Sí;Y,3.9,13,Sí;Y,3.85,13,Sí;Y,3.9,13,Sí;X,2.88,13,Sí;X,2.88,13,Sí;X,2.88,13,Sí;X,2.88,13,Sí;X,2.88,13,?;X,2.88,13,?;X,2.78,13,?;X,2.63,13,No;X,2.83,13,No;Y,0.68,13,No;Y,1.02,13,No",
            "Y,3.85,13,Sí;Y,3.85,13,Sí;Y,2.0,13,?;Y,1.07,13,?;X,2.88,13,Sí;X,2.88,13,Sí;X,2.88,13,?;X,3.02,13,?;X,2.63,13,No"),
        Tipologia(2, 4, 11.1, 17.6, 160, "",
            "Y,3.67,13,Sí;Y,3.83,13,Sí;Y,2.3,13,Sí;Y,2.19,13,Sí;Y,2.3,13,Sí;Y,3.11,13,Sí;Y,4.23,13,Sí;Y,3.11,13,Sí;Y,2.4,13,Sí;Y,2.24,13,Sí;Y,2.3,13,Sí;Y,3.11,13,Sí;X,3.47,13,Sí;X,3.42,13,Sí;X,3.37,13,Sí;X,3.93,13,Sí;X,4.74,13,?;X,1.73,13,?;X,1.17,13,No;X,2.19,13,?;X,2.4,13,?;X,2.4,13,No;X,2.76,13,?;X,4.03,13,?;Y,3.83,13,Sí;Y,1.22,13,?;Y,2.96,13,?;Y,1.33,13,?;Y,0.97,13,No;Y,1.63,13,No;Y,1.2,13,No"),
        Tipologia(4, 3, 6.5, 21.8, 115, "",
            "Y,4.62,13,?;Y,2.19,13,Sí;Y,2.81,13,Sí;Y,2.62,13,Sí;Y,3.62,13,Sí;Y,2.62,13,Sí;Y,3.27,13,Sí;Y,3.69,13,?;Y,3.31,13,Sí;Y,2.19,13,Sí;Y,3.06,13,Sí;Y,3.62,13,Sí;Y,2.62,13,Sí;Y,3.27,13,Sí;X,3.9,13,?;X,2.62,13,?;X,2.9,13,?;X,1.73,13,No;X,1.73,13,No;X,2.09,13,No;X,3.05,13,?;X,3.09,13,?;X,1.38,13,No;Y,3.12,13,No;Y,1.88,13,No;Y,2.52,13,No"),
        Tipologia(6, 3, 5.9, 9.9, 52, "2.7",
            "Y,3.95,13,Sí;Y,2.99,13,Sí;Y,2.95,13,Sí;Y,3.95,13,Sí;Y,2.99,13,Sí;Y,2.95,13,Sí;X,2.66,13,Sí;X,2.63,13,Sí;X,2.66,13,Sí;X,1.63,13,No;X,1.65,13,No;Y,1.07,13,No",
            "Y,3.82,13,Sí;Y,2.94,13,Sí;Y,2.82,13,Sí;Y,3.82,13,Sí;Y,2.94,13,Sí;Y,2.82,13,Sí;Y,1.79,13,Sí;Y,2.52,13,Sí;X,2.79,13,Sí;X,2.9,13,Sí;X,2.79,13,Sí;X,2.79,13,Sí;X,2.86,13,Sí;X,1.76,13,?;X,1.3,13,?;X,2.82,13,No;Y,2.6,13,?;Y,1.91,13,?", "", true),
        Tipologia(8, 2, 7.6, 16.4, 100, "2.85",
            "Y,3.55,13,?;Y,1.93,13,?;Y,2.41,13,?;Y,2.74,13,?;Y,1.93,13,?;Y,3.87,13,?;Y,2.32,13,?;Y,3.96,13,?;Y,3.96,13,?;Y,4.25,13,?;X,3.44,13,?;X,3.0,13,?;X,2.98,13,?;X,1.75,13,No;X,1.65,13,No;X,3.0,13,?;X,3.44,13,?;X,2.41,13,?;Y,2.83,13,?;Y,2.88,13,?;Y,1.79,13,?"),
        )
        fun de(clave: String?) = TODAS.firstOrNull { it.modelo.toString() == clave }
    }
}
