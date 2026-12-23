package pe.socis.estabilizador

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ReglasTest {
    /** Ejemplo de la sección 9 del método, con el croquis muro por muro: α de 0.62 a 0.82 → B (C̄ = 0,40). */
    @Test fun p3DesdeCroquis() {
        val muros = listOf(Reglas.Muro("X", 6.0, 13.0, "Sí"), Reglas.Muro("X", 1.2, 13.0, "Sí"), Reglas.Muro("X", 1.2, 13.0, "Sí"),
            Reglas.Muro("Y", 12.0, 13.0, "Sí"), Reglas.Muro("Y", 12.0, 13.0, "Sí"), Reglas.Muro("Y", 4.0, 13.0, "Sí"))
        val r = mapOf("IV_MUROS" to Reglas.murosTexto(muros), "IV_P3_AT" to "72", "IV_P3_N" to "2", "IV_P3_H" to "2.5", "IV_P2_U" to "Artesanal sólido")
        val p = Indice.p3(r)!!
        assertEquals(0.617, p.alfaMin, 0.002); assertEquals(0.818, p.alfaMax, 0.002); assertEquals("B", p.clases)
        assertEquals("B", Indice.clases(r, Indice.PARAMETROS[2]))
    }

    @Test fun p1() {
        val base = mapOf("IV_P1_SOLERA" to "Sí", "IV_P1_ENC" to "Sí", "IV_P1_AMARRE" to "Sí")
        fun conMuros(vararg c: String) = base + ("IV_MUROS" to Reglas.murosTexto(c.map { Reglas.Muro("X", 5.0, 13.0, it) }))
        assertEquals("A", Reglas.p1(conMuros("Sí", "Sí", "Sí", "Sí")))
        assertEquals("C", Reglas.p1(conMuros("Sí", "No")))                    // f = 0,5
        assertEquals("D", Reglas.p1(conMuros("Sí", "No", "No")))              // f = 0,33
        assertEquals("AD", Reglas.p1(conMuros("Sí", "?", "?")))               // f entre 0,33 y 1
        assertEquals("C", Reglas.p1(conMuros("Sí", "Sí") + ("IV_P1_SOLERA" to "No")))
    }

    @Test fun p4() {
        fun r(p: String, vararg x: Pair<String, String>) = mapOf("IV_P4_P" to p, "IV_P4_TERRENO" to "Suelo", "IV_P4_CIM" to "Sí", "IV_P4_EMP" to "No", "IV_P4_DH" to "0") + x
        assertEquals("A", Reglas.p4(r("5")))
        assertEquals("B", Reglas.p4(r("25")))
        assertEquals("C", Reglas.p4(r("40")))
        assertEquals("D", Reglas.p4(r("60")))
        assertEquals("D", Reglas.p4(r("5", "IV_P4_DH" to "1.5")))
        assertEquals("C", Reglas.p4(r("25", "IV_P4_EMP" to "Sí")))
        assertEquals("BC", Reglas.p4(r("25", "IV_P4_CIM" to "No se ve")))   // con cimiento B, sin cimiento C
        assertNull(Reglas.p4(emptyMap()))
    }

    @Test fun otros() {
        assertEquals("A", Reglas.p2(mapOf("IV_P2_U" to "Industrial sólido", "IV_P2_J" to "10–15 mm, llenas")))
        assertEquals("D", Reglas.p2(mapOf("IV_P2_U" to "Pandereta o hueco")))
        assertEquals("ABD", Reglas.p5(mapOf("IV_P5_TIPO" to "Losa de concreto", "IV_P5_CON" to "No se ve")))
        assertEquals("CD", Reglas.p7(mapOf("IV_P7_ABIERTO" to "15")))              // faltan retiro, torre y material
        assertEquals("CD", Reglas.p7(mapOf("IV_P7_MAT" to "Sí")))
        assertEquals("ABCD", Reglas.p7(mapOf("IV_P7_MAT" to "No")))              // un "No" suelto no da A
        assertEquals("ABCD", Reglas.p11(mapOf("IV_P11_HUM" to "No")))
        assertEquals("ABD", Reglas.p4(mapOf("IV_P4_P" to "5", "IV_P4_TERRENO" to "Suelo", "IV_P4_CIM" to "Sí", "IV_P4_EMP" to "No")))
        assertEquals("BC", Reglas.p9(mapOf("IV_P9_CUB" to "Liviana inclinada sobre vigas", "IV_P9_SOL" to "No se ve")))
        assertEquals("D", Reglas.p10(mapOf("IV_P10_TAN" to "Sin anclaje")))
        assertEquals("ABCD", Reglas.p10(mapOf("IV_P10_PAR" to "No hay")))   // falta tanque y sueltos
        assertEquals("CD", Reglas.p11(mapOf("IV_P11_ANCHO" to "2.5")))           // falta plomo y acero
        assertEquals("D", Reglas.p11(mapOf("IV_P11_ACE" to "Con pérdida de sección")))
        assertEquals("A", Reglas.p11(mapOf("IV_P11_ANCHO" to "0", "IV_P11_DIAG" to "No", "IV_P11_PLOMO" to "No", "IV_P11_HUM" to "No", "IV_P11_ACE" to "No")))
    }

    @Test fun manoMandaYAlertas() {
        val p11 = Indice.PARAMETROS[10]
        val r = mapOf("IV_P11_ANCHO" to "4", "IV_P11" to "B", "IV_P11_M" to "1")
        assertEquals("B", Indice.clases(r, p11))                               // el inspector cambió a mano
        assertEquals("D", Indice.clases(r - "IV_P11_M", p11))                  // sin cambio a mano manda el cálculo
        assertTrue(Indice.calcular(r).alertas.any { it.startsWith("Grietas de 3 mm") })
    }
}
