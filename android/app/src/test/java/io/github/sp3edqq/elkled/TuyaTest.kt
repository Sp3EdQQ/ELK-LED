package io.github.sp3edqq.elkled

import io.github.sp3edqq.elkled.core.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.io.IOException
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

/** Rozmowa z udawanymi żarówkami z android/testy/zarowki.py. Dziennik żarówek wskazuje zmienna ZAROWKI. */
class TuyaTest {
    private val log = System.getenv("ZAROWKI")?.let(::File)
    private val bulbs = Config.parse(JSONObject(File("../testy/ustawienia.json").readText())).bulbs

    private fun received(id: String) = log!!.readLines().map(::JSONObject).filter { it.getString("id") == id }.map { it.getJSONObject("dps") }

    @Test fun `kazda wersja protokolu przyjmuje kolor, biel i wylaczenie`() {
        assumeTrue(log != null)
        for (info in bulbs) {
            val states = LinkedBlockingQueue<Triple<Boolean, Boolean?, String?>>()
            val bulb = TuyaBulb(info, object : TuyaBulb.Listener {
                override fun onBulbState(id: String, online: Boolean, isOn: Boolean?, problem: String?) { states.add(Triple(online, isOn, problem)) }
                override fun onAddressNeeded() = Unit
            }).start()
            fun waitFor(on: Boolean) {
                while (true) {
                    val s = states.poll(6, TimeUnit.SECONDS) ?: throw AssertionError("${info.version}: brak stanu $on")
                    assertNull("${info.version}: ${s.third}", s.third)
                    if (s.first && s.second == on) return
                }
            }
            waitFor(true)
            bulb.power(false)
            waitFor(false)
            bulb.colour(Rgb(0, 50, 255), 85)
            waitFor(true)
            bulb.white(4000, 50)
            Thread.sleep(600)
            bulb.stop()
            val got = received(info.id)
            assertTrue(info.version, got.any { it.optString("21") == "colour" && it.optString("24") == "00e403e80352" })
            assertTrue(info.version, got.any { it.optString("21") == "white" && it.optInt("22") == 500 && it.optInt("23") == 342 })
        }
    }

    @Test fun `zly klucz nie laczy`() {
        assumeTrue(log != null)
        for (info in bulbs) {
            assertThrows(IOException::class.java) {
                TuyaSession.open("127.0.0.1", info.id, "xxxxxxxxxxxxxxxx", info.version, listOf("20"))
            }
        }
    }

    @Test fun `sprawdzanie adresu znajduje wersje protokolu`() {
        assumeTrue(log != null)
        val none = object : TuyaBulb.Listener {
            override fun onBulbState(id: String, online: Boolean, isOn: Boolean?, problem: String?) = Unit
            override fun onAddressNeeded() = Unit
        }
        assertEquals("3.3", TuyaBulb(bulbs[0].copy(version = "3.5"), none).probe("127.0.0.1"))
        assertEquals("3.4", TuyaBulb(bulbs[1].copy(version = "3.5"), none).probe("127.0.0.1"))
        assertNull(TuyaBulb(bulbs[1].copy(key = "xxxxxxxxxxxxxxxx"), none).probe("127.0.0.1"))
    }
}
