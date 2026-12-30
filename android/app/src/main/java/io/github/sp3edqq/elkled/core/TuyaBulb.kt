package io.github.sp3edqq.elkled.core

import org.json.JSONObject
import java.io.IOException
import kotlin.math.roundToInt

data class BulbInfo(
    val id: String,
    val name: String,
    val key: String,
    val ip: String? = null,
    val version: String = "3.5",
    val dps: Map<String, String> = DEFAULT_DPS,
) {
    companion object {
        val DEFAULT_DPS = mapOf(
            "switch_led" to "20", "work_mode" to "21", "bright_value_v2" to "22",
            "temp_value_v2" to "23", "colour_data_v2" to "24",
        )
    }
}

/** Jedna żarówka: własny wątek, trwałe połączenie i kolejka, w której najnowsza wartość zastępuje czekającą. */
class TuyaBulb(info: BulbInfo, private val listener: Listener) {
    interface Listener {
        fun onBulbState(id: String, online: Boolean, isOn: Boolean?, problem: String?)
        fun onAddressNeeded()
    }

    val id = info.id
    private val key = info.key
    private val dps = info.dps
    private val dpSwitch = dps["switch_led"] ?: "20"
    private val dpMode = dps["work_mode"]
    private val dpBright = dps["bright_value_v2"] ?: dps["bright_value"]
    private val dpTemp = dps["temp_value_v2"] ?: dps["temp_value"]
    private val dpColour = dps["colour_data_v2"] ?: dps["colour_data"]

    @Volatile private var ip = info.ip
    @Volatile private var version = info.version
    @Volatile var online = false
        private set
    @Volatile private var isOn: Boolean? = null
    @Volatile private var stopped = false
    @Volatile private var moved = false

    private val lock = Object()
    private val pending = LinkedHashMap<String, Any>()

    private val thread = Thread(::loop, "bulb-${id.takeLast(4)}").apply { isDaemon = true }

    fun start() = apply { thread.start() }

    fun stop() {
        stopped = true
        synchronized(lock) { lock.notifyAll() }
        thread.interrupt()
    }

    fun power(on: Boolean) = send(mapOf(dpSwitch to on))

    fun colour(c: Rgb, brightness: Int) {
        val (h, s, v) = c.toHsv()
        val value = (v * brightness.coerceIn(0, 100) * 10).coerceIn(10.0, 1000.0)
        val data = "%04x%04x%04x".format((h * 360).roundToInt() % 360, (s * 1000).roundToInt(), value.roundToInt())
        send(mapOf(dpSwitch to true, dpMode to "colour", dpColour to data))
    }

    fun white(kelvin: Int, brightness: Int) {
        val temp = ((kelvin.coerceIn(KELVIN_MIN, KELVIN_MAX) - KELVIN_MIN) * 1000.0 / (KELVIN_MAX - KELVIN_MIN)).roundToInt()
        send(mapOf(dpSwitch to true, dpMode to "white", dpBright to (brightness * 10).coerceIn(10, 1000), dpTemp to temp))
    }

    fun setAddress(newIp: String, newVersion: String?) {
        val changed = newIp != ip || (newVersion != null && newVersion != version)
        ip = newIp
        if (newVersion != null) version = newVersion
        if (changed || !online) synchronized(lock) {
            moved = true
            lock.notifyAll()
        }
    }

    /** Wersja protokołu, w której pod tym adresem odpowiada właśnie ta żarówka (klucz pasuje), albo null. */
    fun probe(host: String): String? = listOf(version, "3.5", "3.4", "3.3").distinct().firstOrNull { v ->
        try {
            TuyaSession.open(host, id, key, v, dps.values.toList(), connectTimeout = 1500).close()
            true
        } catch (e: IOException) {
            false
        }
    }

    private fun send(values: Map<String?, Any>) = synchronized(lock) {
        for ((dp, value) in values) if (dp != null) pending[dp] = value
        lock.notifyAll()
    }

    private fun report(nowOnline: Boolean, on: Boolean?, problem: String? = null) {
        online = nowOnline
        if (on != null) isOn = on
        if (!stopped) listener.onBulbState(id, nowOnline, isOn, problem)
    }

    private fun onDps(values: JSONObject) {
        if (values.has(dpSwitch)) report(true, values.optBoolean(dpSwitch))
    }

    private fun loop() {
        var fails = 0
        while (!stopped) {
            try {
                synchronized(lock) { moved = false }
                val host = ip
                if (host == null) {
                    listener.onAddressNeeded()
                    pause(5000)
                    continue
                }
                val session = try {
                    TuyaSession.open(host, id, key, version, dps.values.toList(), onClosed = ::wake, onDps = ::onDps)
                } catch (e: IOException) {
                    fails++
                    report(false, null, if (e is TuyaKeyException) "zły klucz" else "brak połączenia")
                    if (fails >= 2) listener.onAddressNeeded()
                    pause(minOf(30, 3 * fails) * 1000L)
                    continue
                }
                fails = 0
                report(true, null)
                session.use(::serve)
                if (!stopped) report(false, null, "brak połączenia")
            } catch (e: InterruptedException) {
                // stop() przerywa czekanie
            }
        }
    }

    private fun serve(session: TuyaSession) {
        var lastSent = System.nanoTime()
        var lastQuery = lastSent
        while (!stopped && !moved && session.isOpen) {
            val values = synchronized(lock) {
                if (pending.isEmpty() && session.isOpen && !moved && !stopped) lock.wait(1000)
                LinkedHashMap(pending).also { pending.clear() }
            }
            val now = System.nanoTime()
            try {
                when {
                    values.isNotEmpty() -> {
                        session.control(values)
                        lastSent = now
                        Thread.sleep(SEND_INTERVAL)
                    }
                    now - lastQuery > 30 * SECOND -> {
                        session.query()
                        lastQuery = now
                        lastSent = now
                    }
                    now - lastSent > 10 * SECOND -> {
                        session.heartbeat()
                        lastSent = now
                    }
                }
            } catch (e: IOException) {
                synchronized(lock) { // polecenie nie ginie: pójdzie po ponownym połączeniu
                    for ((dp, value) in values) pending.putIfAbsent(dp, value)
                }
                return
            }
            if (now - session.lastReply > 40 * SECOND) return // żarówka zniknęła bez pożegnania
        }
    }

    private fun wake() = synchronized(lock) { lock.notifyAll() }

    private fun pause(ms: Long) = synchronized(lock) {
        val end = System.nanoTime() + ms * 1_000_000
        while (!stopped && !moved) {
            val left = (end - System.nanoTime()) / 1_000_000
            if (left <= 0) break
            lock.wait(left)
        }
    }

    private companion object {
        const val SECOND = 1_000_000_000L
        const val SEND_INTERVAL = 80L // najwyżej ok. 12 zmian na sekundę
    }
}
