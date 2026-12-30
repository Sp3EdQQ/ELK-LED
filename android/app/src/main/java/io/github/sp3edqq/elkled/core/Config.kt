package io.github.sp3edqq.elkled.core

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.Base64
import java.util.zip.DataFormatException
import java.util.zip.Inflater

const val STRIP = "strip"

data class StripInfo(val address: String, val name: String, val variant: String = "auto")
data class Group(val id: String, val name: String, val members: Set<String>)
data class Schedule(val enabled: Boolean, val hour: Int, val minute: Int, val days: Int = 0x7F)

data class Config(
    val strip: StripInfo? = null,
    val bulbs: List<BulbInfo> = emptyList(),
    val groups: List<Group> = emptyList(),
    /** Światła odznaczone na głównym ekranie; nowe są od razu zaznaczone. */
    val unselected: Set<String> = emptySet(),
    val favorites: List<Rgb> = emptyList(),
    val color: Rgb = Rgb(255, 0, 80),
    /** null = świeci kolor, liczba = biel o tej temperaturze. */
    val white: Int? = null,
    val kelvin: Int = 4000,
    val brightness: Int = 100,
    val turnOn: Schedule = Schedule(false, 7, 0),
    val turnOff: Schedule = Schedule(false, 23, 0),
) {
    /** Id i nazwa każdego światła. */
    val lights: List<Pair<String, String>>
        get() = listOfNotNull(strip?.let { STRIP to "Taśma LED" }) + bulbs.map { it.id to it.name }
    val selected: Set<String> get() = lights.map { it.first }.toSet() - unselected

    fun membersOf(group: Group): Set<String> = group.members intersect lights.map { it.first }.toSet()

    fun toJson(): JSONObject = JSONObject().apply {
        strip?.let { put("strip", JSONObject().put("address", it.address).put("name", it.name).put("variant", it.variant)) }
        put("bulbs", JSONArray(bulbs.map {
            JSONObject().put("id", it.id).put("name", it.name).put("key", it.key).put("ip", it.ip)
                .put("version", it.version).put("dps", JSONObject(it.dps))
        }))
        put("groups", JSONArray(groups.map {
            JSONObject().put("id", it.id).put("name", it.name).put("members", JSONArray(it.members.toList()))
        }))
        put("unselected", JSONArray(unselected.toList()))
        put("favorites", JSONArray(favorites.map { it.hex }))
        put("color", color.hex)
        put("white", white)
        put("kelvin", kelvin)
        put("brightness", brightness)
        put("turnOn", turnOn.toJson())
        put("turnOff", turnOff.toJson())
    }

    private fun Schedule.toJson() =
        JSONObject().put("enabled", enabled).put("hour", hour).put("minute", minute).put("days", days)

    companion object {
        fun parse(o: JSONObject): Config {
            val d = Config()
            return Config(
                strip = o.optJSONObject("strip")?.let {
                    StripInfo(it.getString("address"), it.optString("name", "Taśma LED"), it.optString("variant", "auto"))
                },
                bulbs = o.optJSONArray("bulbs").objects().map(::bulb),
                groups = o.optJSONArray("groups").objects().map {
                    Group(it.getString("id"), it.getString("name"), it.optJSONArray("members").strings().toSet())
                },
                unselected = o.optJSONArray("unselected").strings().toSet(),
                favorites = o.optJSONArray("favorites").strings().mapNotNull(Rgb::parse),
                color = Rgb.parse(o.optString("color")) ?: d.color,
                white = if (o.has("white") && !o.isNull("white")) o.getInt("white") else null,
                kelvin = o.optInt("kelvin", d.kelvin).coerceIn(KELVIN_MIN, KELVIN_MAX),
                brightness = o.optInt("brightness", d.brightness).coerceIn(0, 100),
                turnOn = schedule(o.optJSONObject("turnOn"), d.turnOn),
                turnOff = schedule(o.optJSONObject("turnOff"), d.turnOff),
            )
        }

        private fun schedule(o: JSONObject?, default: Schedule) = if (o == null) default else Schedule(
            o.optBoolean("enabled"), o.optInt("hour").coerceIn(0, 23), o.optInt("minute").coerceIn(0, 59), o.optInt("days", 0x7F),
        )

        private fun bulb(o: JSONObject): BulbInfo {
            val key = o.getString("key")
            if (key.length != 16) throw JSONException("klucz żarówki ma złą długość")
            val dps = o.optJSONObject("dps")
            return BulbInfo(
                id = o.getString("id"),
                name = o.optString("name").ifEmpty { "Żarówka" },
                key = key,
                ip = if (o.isNull("ip")) null else o.optString("ip").ifEmpty { null },
                version = o.optString("version").takeIf { it in setOf("3.3", "3.4", "3.5") } ?: "3.5",
                dps = dps?.keys()?.asSequence()?.associateWith { dps.get(it).toString() }?.ifEmpty { null } ?: BulbInfo.DEFAULT_DPS,
            )
        }

        private fun JSONArray?.objects(): List<JSONObject> = if (this == null) emptyList() else (0 until length()).map(::getJSONObject)
        private fun JSONArray?.strings(): List<String> = if (this == null) emptyList() else (0 until length()).map(::getString)
    }
}

/** Ustawienia w prywatnym pliku aplikacji. Są w nim klucze żarówek, dlatego plik nie trafia do kopii zapasowej. */
class Store(private val file: File) {
    fun load(): Config = try {
        Config.parse(JSONObject(file.readText()))
    } catch (e: IOException) {
        Config()
    } catch (e: JSONException) {
        Config()
    }

    fun save(config: Config) {
        val tmp = File(file.path + ".tmp")
        tmp.writeText(config.toJson().toString())
        if (!tmp.renameTo(file)) throw IOException("nie można zapisać ustawień")
    }
}

/** Kod QR z programu na Windows: "ELKLED1:" i skompresowany JSON z taśmą, żarówkami i grupami. */
object Transfer {
    private const val PREFIX = "ELKLED1:"
    private const val MAX_SIZE = 256 * 1024

    fun decode(text: String): Config? {
        if (!text.startsWith(PREFIX)) return null
        return try {
            Config.parse(JSONObject(String(inflate(Base64.getUrlDecoder().decode(text.removePrefix(PREFIX).trim())))))
        } catch (e: JSONException) {
            null
        } catch (e: IllegalArgumentException) {
            null
        } catch (e: DataFormatException) {
            null
        }
    }

    private fun inflate(data: ByteArray): ByteArray {
        val inflater = Inflater()
        try {
            inflater.setInput(data)
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(4096)
            while (!inflater.finished()) {
                val n = inflater.inflate(buffer)
                if (n == 0 || out.size() + n > MAX_SIZE) throw DataFormatException("uszkodzony kod")
                out.write(buffer, 0, n)
            }
            return out.toByteArray()
        } finally {
            inflater.end()
        }
    }
}
