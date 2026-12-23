package pe.socis.estabilizador

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.cos
import kotlin.math.sin

class GeometriaTest {
    /** Casa de 6 × 12 m girada 30°: el área, el perímetro y los lados no dependen del giro. */
    @Test fun casaGirada() {
        val t = Math.PI / 6
        val p = listOf(0.0 to 0.0, 6.0 to 0.0, 6.0 to 12.0, 0.0 to 12.0).map { (x, y) -> GeometriaOrto.P(20 + x * cos(t) - y * sin(t), 20 + x * sin(t) + y * cos(t)) }
        assertEquals(72.0, GeometriaOrto.area(p), 1e-6); assertEquals(36.0, GeometriaOrto.perimetro(p), 1e-6)
        val (a, b) = GeometriaOrto.rectangulo(p)!!
        assertEquals(6.0, a, 1e-6); assertEquals(12.0, b, 1e-6)
    }

    @Test fun puntoDentro() {
        val ele = listOf(0.0 to 0.0, 4.0 to 0.0, 4.0 to 2.0, 2.0 to 2.0, 2.0 to 4.0, 0.0 to 4.0).map { GeometriaOrto.P(it.first, it.second) }
        assertTrue(GeometriaOrto.dentro(ele, GeometriaOrto.P(1.0, 3.0))); assertFalse(GeometriaOrto.dentro(ele, GeometriaOrto.P(3.0, 3.0)))
        assertEquals(12.0, GeometriaOrto.area(ele), 1e-9)
    }
}
