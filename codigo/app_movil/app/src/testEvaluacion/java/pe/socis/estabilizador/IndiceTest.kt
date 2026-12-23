package pe.socis.estabilizador

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class IndiceTest {
    private val admitida = mapOf("IV_ADM1" to "Sí", "IV_ADM2" to "Sí", "IV_ADM3" to "Sí")
    private fun todo(c: String) = admitida + (1..11).associate { "IV_P$it" to c }

    @Test fun extremos() {
        assertEquals(0.0, Indice.calcular(todo("A")).ivnMax, 1e-9)
        assertEquals(100.0, Indice.calcular(todo("D")).ivnMin, 1e-9)
        assertEquals("Índice completo", Indice.calcular(todo("B")).salida)
    }

    @Test fun cortes() {
        assertEquals("BAJA", Indice.categoria(14.99)); assertEquals("MEDIA", Indice.categoria(15.0))
        assertEquals("MEDIA", Indice.categoria(34.99)); assertEquals("ALTA", Indice.categoria(35.0))
    }

    @Test fun sinDatosEsIndeterminada() {
        val r = Indice.calcular(admitida)
        assertEquals("Indeterminada", r.salida); assertNull(r.categoria); assertEquals(11, r.pendientes.size)
    }

    @Test fun parcialRobusta() {          // todo D menos P3 y P8 sin croquis: igual queda ALTA
        val r = Indice.calcular(todo("D") - "IV_P3" - "IV_P8")
        assertEquals("ALTA", r.categoria); assertEquals("Categoría robusta parcial", r.salida)
    }

    @Test fun fueraDeAlcance() = assertEquals("Fuera de alcance", Indice.calcular(todo("A") + ("IV_ADM3" to "No")).salida)

    /** Ejemplo de la sección 9 del método (v4, C̄ = 0,40): α de 0.62 a 0.82 → P3 = B (planta de 6 m de frente). */
    @Test fun ejemploP3() {
        val p = Indice.p3(mapOf("IV_P3_AX" to "1.092", "IV_P3_AY" to "3.64", "IV_P3_AT" to "72", "IV_P3_N" to "2",
            "IV_P3_H" to "2,5", "IV_P3_U" to "King Kong artesanal"))!!
        assertEquals(0.617, p.alfaMin, 0.002); assertEquals(0.818, p.alfaMax, 0.002); assertEquals("B", p.clases)
        assertEquals("X", p.gobierna); assertEquals(p.alfaMin, p.x!!.first, 1e-9)
    }

    @Test fun pisoAltoDePandereta() {
        val base = mapOf("IV_P3_AX" to "1.092", "IV_P3_AY" to "3.64", "IV_P3_AT" to "72", "IV_P3_N" to "2",
            "IV_P3_H" to "2.5", "IV_P3_U" to "King Kong artesanal")
        val p = Indice.p3(base + mapOf("IV_PC_PISO" to "2", "IV_PC_AX" to "1.95", "IV_PC_AY" to "3.64", "IV_PC_U" to "Pandereta o hueco"))!!
        assertEquals("D", p.clases); assertEquals(2, p.piso)
        assertTrue(Indice.calcular(admitida + base + mapOf("IV_PC_PISO" to "2", "IV_PC_AX" to "0", "IV_PC_AY" to "0")).alertas.any { it.startsWith("Condición crítica") })
    }

    @Test fun pisoDeclaradoSinMedirNoCierra() {
        val base = mapOf("IV_P3_AX" to "1.092", "IV_P3_AY" to "3.64", "IV_P3_AT" to "72", "IV_P3_N" to "2", "IV_P3_H" to "2.5", "IV_P3_U" to "King Kong artesanal")
        assertEquals("BCD", Indice.p3(base + ("IV_PC_PISO" to "2"))!!.clases)
    }

    @Test fun sinAdmisionNoHayCategoria() = assertNull(Indice.calcular((1..11).associate { "IV_P$it" to "A" }).categoria)

    @Test fun juntaSegunAltura() {          // E.030-2026 Art. 52: 0,02·0,45·1,1·7,8 m = 7,7 cm
        fun al(j: String) = Indice.calcular(admitida + mapOf("IV_GOL_DESNIVEL" to "Sí", "IV_GOL_JUNTA" to j, "IV_GOL_H" to "7.8")).alertas
        assertTrue(al("4").any { it.startsWith("Golpeteo") }); assertTrue(al("9").none { it.startsWith("Golpeteo") })
    }

    @Test fun murosQueNoResistenPesan() {
        val base = mapOf("IV_P3_AX" to "1.092", "IV_P3_AY" to "3.64", "IV_P3_AT" to "72", "IV_P3_N" to "2", "IV_P3_H" to "2.5", "IV_P3_U" to "King Kong artesanal")
        val sin = Indice.p3(base)!!; val con = Indice.p3(base + ("IV_P3_MT" to "7.3"))!!      // 2,6 m² más de muro que no resiste
        assertTrue(con.alfaMin < sin.alfaMin && con.alfaMax < sin.alfaMax)
    }

    @Test fun sinNingunMuroConfinadoQuedaFuera() {
        fun r(vararg c: String) = admitida + ("IV_MUROS" to Reglas.murosTexto(c.map { Reglas.Muro("X", 3.0, 13.0, it) }))
        assertEquals("Fuera de alcance", Indice.calcular(r("No", "No")).salida)
        assertTrue(Indice.calcular(r("No", "?")).salida != "Fuera de alcance")          // en duda: no se confirma
        assertTrue(Indice.calcular(r("No", "Sí")).salida != "Fuera de alcance")
    }

    @Test fun artesanalTresPisosAlerta() {
        fun al(n: String) = Indice.calcular(admitida + mapOf("IV_P2_U" to "Artesanal sólido", "IV_P3_N" to n)).alertas
        assertTrue(al("3").any { it.startsWith("Ladrillo artesanal") }); assertTrue(al("2").none { it.startsWith("Ladrillo artesanal") })
    }

    @Test fun alertasNuevas() {
        fun al(vararg x: Pair<String, String>) = Indice.calcular(admitida + mapOf(*x)).alertas
        assertTrue(al("IV_GOL_DESNIVEL" to "Sí", "IV_GOL_JUNTA" to "0").any { it.startsWith("Golpeteo") })
        assertTrue(al("IV_GOL_DESNIVEL" to "Sí", "IV_GOL_JUNTA" to "8").none { it.startsWith("Golpeteo") })
        assertTrue(al("IV_VUELCO" to "Sí", "IV_CC" to "Sí").size == 2)
        assertTrue(al("IV_P1" to "D").any { it.startsWith("Condición crítica") })
        assertTrue(al("IV_P1" to "CD").none { it.startsWith("Condición crítica") })
    }

    @Test fun plantaYMuros() {
        assertEquals("C", Indice.p6(mapOf("IV_P6_MENOR" to "6", "IV_P6_MAYOR" to "15", "IV_P6_SAL" to "0")))
        assertEquals("D", Indice.p6(mapOf("IV_P6_MENOR" to "5", "IV_P6_MAYOR" to "15", "IV_P6_SAL" to "0")))
        assertEquals("D", Indice.p8(mapOf("IV_P8_L" to "3.5", "IV_P8_S" to "13")))
        assertEquals("A", Indice.p8(mapOf("IV_P8_L" to "1.9", "IV_P8_S" to "13")))
    }
}
