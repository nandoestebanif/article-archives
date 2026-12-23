package pe.socis.estabilizador

/**
 * Vivienda de EJEMPLO para practicar la app sin salir a campo (16-dic): datos inventados pero coherentes, a partir del
 * Modelo 6 de la tipología. No tiene fotos: para practicar los pasos 2 a 4 hay que tomar una foto de cualquier pared.
 * Su nombre empieza con «EJEMPLO» para que nunca se confunda con una casa real.
 */
object Ejemplo {
    fun respuestas(): Map<String, String> = buildMap {
        put("A0", "Sí"); put("A2", "EJEMPLO para practicar (no es una casa real)"); put("A3", "Vivienda"); put("A9", "Ladrillo visto")
        put("A4", "2008"); put("A4b", "2"); put("A5", "Maestro de obra"); put("A8", "3")
        Indice.ADMISION.forEach { (k, _) -> put(k, "Sí") }
        Tipologia.de("6")?.let { putAll(it.respuestas()) }
        put("IV_P1_SOLERA", "Sí"); put("IV_P1_ENC", Reglas.NO_OBS); put("IV_P1_AMARRE", "Sí")
        put("IV_P8_L", "4.2"); put("IV_P8_S", "13")
        put("IV_P2_U", Reglas.U_IND); put("IV_P2_J", "Fuera de rango en menos del 25 %")
        put("IV_P4_TERRENO", "Suelo"); put("IV_P4_P", "28"); put("IV_P4_DH", "1.2"); put("IV_P4_CIM", "Sí"); put("IV_P4_EMP", "No")
        put("IV_P5_TIPO", "Losa de concreto"); put("IV_P5_CON", "Sí"); put("IV_P5_DES", "No")
        put("IV_P9_CUB", "Losa de concreto"); put("IV_P9_SOL", "Sí")
        put("IV_P7_AB_A", "3"); put("IV_P7_AB_F", "5"); put("IV_P7_RET", "0"); put("IV_P7_T", "0"); put("IV_P7_HT", "8.1"); put("IV_P7_MAT", "No")
        put("IV_P6_SAL", "0")
        put("IV_P10_PAR", "Hasta 1 m sin arriostre"); put("IV_P10_TAN", "Sin anclaje"); put("IV_P10_SUE", "No")
        put("IV_P11_ANCHO", "0.5"); put("IV_P11_TIPOS", "Vertical"); put("IV_P11_DIAG", "No"); put("IV_P11_DIF", "No")
        put("IV_P11_PLOMO", "No"); put("IV_P11_HUM", "Superficial"); put("IV_P11_ACE", "No")
    }
}
