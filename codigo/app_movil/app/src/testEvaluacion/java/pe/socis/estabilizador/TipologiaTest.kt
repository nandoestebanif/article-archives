package pe.socis.estabilizador

import org.junit.Assert.assertEquals
import org.junit.Test

class TipologiaTest {
    @Test fun cadaModeloCargaYCalcula() {
        Tipologia.TODAS.forEach { t ->
            val r = t.respuestas()
            assertEquals(t.muros.size, Reglas.muros(r).size)
            val iv = Indice.calcular(r)
            println("TIPO ${t.nombre}: pisos ${t.pisos} · salida ${iv.salida} · categoria ${iv.categoria} · ivn ${iv.ivnMin.toInt()}-${iv.ivnMax.toInt()} · " +
                "P3 ${Indice.clases(r, Indice.PARAMETROS[2])} · pendientes ${iv.pendientes.size}")
        }
    }
}
