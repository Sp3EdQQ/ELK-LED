package io.github.sp3edqq.elkled

import com.google.zxing.BinaryBitmap
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import io.github.sp3edqq.elkled.core.*
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import java.io.File
import java.util.Calendar
import java.util.GregorianCalendar

/** Porównanie z wersją na Windows; wzorce tworzy android/testy/wzorce.py, folder wskazuje zmienna WZORCE. */
class WindowsParityTest {
    private val dir = System.getenv("WZORCE")?.let(::File)
    private val data by lazy { JSONObject(File(dir, "wzorce.json").readText()) }

    @Before fun needsReference() = assumeTrue(dir != null)

    private fun JSONArray.items(): List<Any> = (0 until length()).map(::get)
    private fun ByteArray.hex() = joinToString("") { "%02x".format(it) }

    @Test fun `ramki Bluetooth`() {
        val frames = data.getJSONObject("frames")
        assertEquals(StripVariant.entries.map { it.key }.toSet(), frames.keys().asSequence().toSet())
        for (v in StripVariant.entries) {
            val got = listOf(v.power(true), v.power(false), v.color(Rgb(1, 128, 255)), v.brightness(50)).map { it.hex() }
            assertEquals(v.key, frames.getJSONArray(v.key).items(), got)
        }
        assertEquals(data.getString("time"), ElkProtocol.syncTime(GregorianCalendar(2026, Calendar.DECEMBER, 27, 23, 5, 9)).hex())
        val schedule = listOf(ElkProtocol.schedule(true, 7, 30, 0b0011111, true), ElkProtocol.schedule(false, 23, 0, 0x7F, false))
        assertEquals(data.getJSONArray("schedule").items(), schedule.map { it.hex() })
    }

    @Test fun kolory() {
        val kelvin = data.getJSONObject("kelvin")
        for (k in kelvin.keys()) assertEquals(k, kelvin.getString(k), Rgb.kelvin(k.toInt()).hex)
        for (row in data.getJSONArray("hsv").items()) {
            row as JSONArray
            val mine = Rgb.hsv(row.getDouble(0), row.getDouble(1))
            val theirs = Rgb.parse(row.getString(2))!!
            // Python zaokrągla połówki do parzystej, stąd różnica o 1
            assertTrue("$row", listOf(mine.r - theirs.r, mine.g - theirs.g, mine.b - theirs.b).all { it in -1..1 })
        }
    }

    @Test fun `kod z ekranu komputera`() {
        val raw = File(dir, "kod.raw").readBytes()
        val pixels = IntArray(raw.size) { (raw[it].toInt() and 255) * 0x010101 }
        val text = QRCodeReader().decode(BinaryBitmap(HybridBinarizer(RGBLuminanceSource(420, 420, pixels)))).text
        assertEquals(data.getString("code"), text)
        val config = Transfer.decode(text)!!
        assertEquals(StripInfo("AA:BB:CC:DD:EE:07", "ELK-BLEDOM07"), config.strip)
        assertEquals(Config.parse(JSONObject(File("../testy/ustawienia.json").readText())).bulbs, config.bulbs)
        assertEquals(setOf(STRIP, config.bulbs[0].id, config.bulbs[1].id), config.groups.single().members)
        assertEquals(config, Config.parse(JSONObject(config.toJson().toString())))
    }

    @Test fun `obcy kod nie psuje ustawien`() {
        for (text in listOf("", "https://example.com", "ELKLED1:", "ELKLED1:%%%", "ELKLED1:AAAA")) assertNull(text, Transfer.decode(text))
    }
}
