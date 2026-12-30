package io.github.sp3edqq.elkled.core

import java.util.Calendar

/** Ramki Bluetooth sterowników ELK-BLEDOM: 9 bajtów 0x7E ... 0xEF. Partie sterowników różnią się szczegółami. */
enum class StripVariant(
    val key: String,
    val label: String,
    private val on: IntArray,
    private val off: IntArray,
    private val color: IntArray,
    private val bright: IntArray,
) {
    STANDARD(
        "standard", "ELK-BLEDOM (standard)",
        intArrayOf(0x7E, 0x00, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x00, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x00, 0x05, 0x03, R, G, B, 0x00, 0xEF),
        intArrayOf(0x7E, 0x00, 0x01, V, 0xFF, 0x00, 0xFF, 0x00, 0xEF),
    ),
    H13(
        "h13", "ELK-BLEDOM (nowsza partia)",
        intArrayOf(0x7E, 0x04, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x04, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x07, 0x05, 0x03, R, G, B, 0x10, 0xEF),
        intArrayOf(0x7E, 0x04, 0x01, V, 0x01, 0xFF, 0x02, 0x01, 0xEF),
    ),
    BLEDOB(
        "bledob", "ELK-BLEDOB / ELK-BLEDOM0E",
        intArrayOf(0x7E, 0x07, 0x04, 0xFF, 0x00, 0x01, 0x02, 0x01, 0xEF),
        intArrayOf(0x7E, 0x07, 0x04, 0x00, 0x00, 0x00, 0x02, 0x01, 0xEF),
        intArrayOf(0x7E, 0x07, 0x05, 0x03, R, G, B, 0x0A, 0xEF),
        intArrayOf(0x7E, 0x04, 0x01, V, 0x01, 0xFF, 0x02, 0x01, 0xEF),
    ),
    BLEDDM(
        "bleddm", "ELK-BLEDDM",
        intArrayOf(0x7E, 0x04, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x04, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
        intArrayOf(0x7E, 0x00, 0x05, 0x03, R, G, B, 0x00, 0xEF),
        intArrayOf(0x7E, 0x04, 0x01, V, 0xFF, 0x00, 0xFF, 0x00, 0xEF),
    );

    fun power(isOn: Boolean): ByteArray = fill(if (isOn) on else off)
    fun color(c: Rgb): ByteArray = fill(color, c)
    fun brightness(percent: Int): ByteArray = fill(bright, value = percent.coerceIn(0, 100))

    private fun fill(frame: IntArray, c: Rgb = Rgb(0, 0, 0), value: Int = 0) = ByteArray(frame.size) {
        when (val x = frame[it]) {
            R -> c.r
            G -> c.g
            B -> c.b
            V -> value
            else -> x
        }.toByte()
    }

    companion object {
        fun byKey(key: String?): StripVariant? = entries.firstOrNull { it.key == key }

        /**
         * Wariant na podstawie nazwy i uchwytu charakterystyki. Android podaje uchwyt wartości,
         * czyli o jeden większy od uchwytu deklaracji (13), po którym poznaje go wersja na Windows.
         */
        fun detect(name: String?, handle: Int): StripVariant {
            val n = name.orEmpty().uppercase()
            return when {
                n.startsWith("ELK-BLEDOB") || n.startsWith("ELK-BLEDOM0E") -> BLEDOB
                n.startsWith("ELK-BLEDDM") -> BLEDDM
                handle == 13 || handle == 14 -> H13
                else -> STANDARD
            }
        }
    }
}

// miejsca na wartości w szablonach ramek
private const val R = -1
private const val G = -2
private const val B = -3
private const val V = -4

object ElkProtocol {
    val SERVICE_HINTS = listOf("0000fff3-0000-1000-8000-00805f9b34fb", "0000ffe1-0000-1000-8000-00805f9b34fb")
    private val NAMES = listOf("ELK-", "ELK_", "MELK", "LEDBLE", "BLEDOM", "DUOCO", "LED-", "ELK BLEDOM")

    fun isKnownName(name: String?): Boolean = name != null && NAMES.any { name.uppercase().startsWith(it) }

    /** Zegar sterownika; bez niego harmonogram nie wie, która jest godzina. Poniedziałek = 1. */
    fun syncTime(now: Calendar = Calendar.getInstance()): ByteArray {
        val day = (now.get(Calendar.DAY_OF_WEEK) + 5) % 7 + 1
        return bytes(
            0x7E, 0x00, 0x83, now.get(Calendar.HOUR_OF_DAY), now.get(Calendar.MINUTE), now.get(Calendar.SECOND), day, 0x00, 0xEF,
        )
    }

    /** days: bit 0 = poniedziałek ... bit 6 = niedziela. */
    fun schedule(turnOn: Boolean, hour: Int, minute: Int, days: Int, enabled: Boolean): ByteArray =
        bytes(
            0x7E, 0x00, 0x82, hour, minute, 0x00, if (turnOn) 0x00 else 0x01,
            (days and 0x7F) or (if (enabled) 0x80 else 0), 0xEF,
        )

    private fun bytes(vararg v: Int) = ByteArray(v.size) { v[it].toByte() }
}
