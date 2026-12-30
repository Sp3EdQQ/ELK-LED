package io.github.sp3edqq.elkled.core

import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt

/** Kolor światła. Liczony tak samo jak w wersji na Windows, żeby oba programy świeciły identycznie. */
data class Rgb(val r: Int, val g: Int, val b: Int) {
    val hex: String get() = "#%02x%02x%02x".format(r, g, b)
    val argb: Int get() = (0xFF shl 24) or (r shl 16) or (g shl 8) or b
    /** Czy na tym kolorze czytelny jest ciemny tekst. */
    val isBright: Boolean get() = 0.299 * r + 0.587 * g + 0.114 * b > 150

    /** Odcień, nasycenie i jasność, każde w zakresie 0..1. */
    fun toHsv(): Triple<Double, Double, Double> {
        val rf = r / 255.0
        val gf = g / 255.0
        val bf = b / 255.0
        val hi = max(rf, max(gf, bf))
        val lo = min(rf, min(gf, bf))
        if (hi == lo) return Triple(0.0, 0.0, hi)
        val d = hi - lo
        val h = when (hi) {
            rf -> (gf - bf) / d
            gf -> 2.0 + (bf - rf) / d
            else -> 4.0 + (rf - gf) / d
        } / 6.0
        return Triple(((h % 1.0) + 1.0) % 1.0, d / hi, hi)
    }

    companion object {
        fun parse(text: String): Rgb? {
            val t = text.trim().removePrefix("#")
            if (t.length != 6) return null
            val v = t.toIntOrNull(16) ?: return null
            return Rgb(v shr 16 and 255, v shr 8 and 255, v and 255)
        }

        fun hsv(h: Double, s: Double, v: Double = 1.0): Rgb {
            val h6 = (((h % 1.0) + 1.0) % 1.0) * 6.0
            val i = h6.toInt()
            val f = h6 - i
            val p = v * (1 - s)
            val q = v * (1 - s * f)
            val t = v * (1 - s * (1 - f))
            val (r, g, b) = when (i % 6) {
                0 -> Triple(v, t, p)
                1 -> Triple(q, v, p)
                2 -> Triple(p, v, t)
                3 -> Triple(p, q, v)
                4 -> Triple(t, p, v)
                else -> Triple(v, p, q)
            }
            return Rgb((r * 255).roundToInt(), (g * 255).roundToInt(), (b * 255).roundToInt())
        }

        /** Przybliżenie barwy ciała doskonale czarnego (T. Helland): biel na taśmie RGB. */
        fun kelvin(kelvin: Int): Rgb {
            val t = kelvin.coerceIn(1000, 40000) / 100.0
            val r: Double
            val g: Double
            val b: Double
            if (t <= 66) {
                r = 255.0
                g = 99.4708025861 * ln(t) - 161.1195681661
                b = if (t <= 19) 0.0 else 138.5177312231 * ln(t - 10) - 305.0447927307
            } else {
                r = 329.698727446 * (t - 60).pow(-0.1332047592)
                g = 288.1221695283 * (t - 60).pow(-0.0755148492)
                b = 255.0
            }
            return Rgb(r.coerceIn(0.0, 255.0).toInt(), g.coerceIn(0.0, 255.0).toInt(), b.coerceIn(0.0, 255.0).toInt())
        }
    }
}

const val KELVIN_MIN = 2700
const val KELVIN_MAX = 6500

val PALETTE = listOf(
    "Czerwony" to Rgb(255, 0, 0), "Pomarańczowy" to Rgb(255, 80, 0), "Żółty" to Rgb(255, 200, 0),
    "Limonkowy" to Rgb(140, 255, 0), "Zielony" to Rgb(0, 255, 40), "Morski" to Rgb(0, 255, 170),
    "Błękitny" to Rgb(0, 190, 255), "Niebieski" to Rgb(0, 50, 255), "Indygo" to Rgb(80, 0, 255),
    "Fioletowy" to Rgb(170, 0, 255), "Różowy" to Rgb(255, 0, 190), "Malinowy" to Rgb(255, 0, 80),
)
val WHITES = listOf("Ciepła" to 2700, "Neutralna" to 4000, "Dzienna" to 5000, "Zimna" to 6500)
