package pe.socis.estabilizador

import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin

/** Geometría de la planta en metros (x al este, y hacia abajo desde la esquina noroeste del recorte). Sin Android. */
object GeometriaOrto {
    data class P(val x: Double, val y: Double)

    private fun lados(p: List<P>) = p.indices.map { p[it] to p[(it + 1) % p.size] }

    fun area(p: List<P>) = if (p.size < 3) 0.0 else abs(lados(p).sumOf { (a, b) -> a.x * b.y - b.x * a.y }) / 2

    fun perimetro(p: List<P>) = if (p.size < 2) 0.0 else lados(p).sumOf { (a, b) -> hypot(b.x - a.x, b.y - a.y) }

    fun dentro(p: List<P>, q: P): Boolean {
        var d = false
        for ((a, b) in lados(p)) if ((a.y > q.y) != (b.y > q.y) && q.x < (b.x - a.x) * (q.y - a.y) / (b.y - a.y) + a.x) d = !d
        return d
    }

    /** Lados (menor, mayor) del rectángulo de menor área que envuelve la planta: sirven para P6. */
    fun rectangulo(p: List<P>): Pair<Double, Double>? {
        if (p.size < 3) return null
        // el rectángulo mínimo se apoya en un lado de la envolvente convexa
        val o = p.sortedWith(compareBy({ it.x }, { it.y }))
        fun giro(a: P, b: P, c: P) = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
        fun media(s: List<P>): List<P> {
            val h = mutableListOf<P>()
            for (q in s) { while (h.size >= 2 && giro(h[h.size - 2], h.last(), q) <= 0) h.removeAt(h.lastIndex); h += q }
            return h.dropLast(1)
        }
        val env = media(o) + media(o.reversed())
        return lados(env).map { (a, b) ->
            val t = -atan2(b.y - a.y, b.x - a.x)
            val xs = env.map { it.x * cos(t) - it.y * sin(t) }; val ys = env.map { it.x * sin(t) + it.y * cos(t) }
            (xs.max() - xs.min()) to (ys.max() - ys.min())
        }.minByOrNull { it.first * it.second }?.let { minOf(it.first, it.second) to maxOf(it.first, it.second) }
    }
}
