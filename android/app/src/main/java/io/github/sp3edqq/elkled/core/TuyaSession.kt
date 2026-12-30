package io.github.sp3edqq.elkled.core

import org.json.JSONException
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.Closeable
import java.io.DataInputStream
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.security.GeneralSecurityException
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.zip.CRC32
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** Połączenie jest, ale żarówka nie przyjmuje klucza. */
class TuyaKeyException(message: String) : IOException(message)

internal class TuyaFrame(val cmd: Int, val payload: ByteArray)

/** Ramki protokołu Tuya 3.3 (AES-ECB i CRC), 3.4 (AES-ECB i HMAC) oraz 3.5 (AES-GCM). */
internal class TuyaCodec(private val version: String, var key: ByteArray) {
    private var seq = 1
    private val versionHeader = version.toByteArray() + ByteArray(12)

    fun encode(cmd: Int, body: ByteArray): ByteArray {
        val plain = if (cmd in BARE_COMMANDS) body else versionHeader + body
        return when (version) {
            "3.5" -> pack6699(cmd, plain, key, seq++)
            "3.4" -> {
                val data = ecb(Cipher.ENCRYPT_MODE, key, pad(plain))
                val head = ByteBuffer.allocate(16 + data.size)
                    .putInt(PREFIX_55AA).putInt(seq++).putInt(cmd).putInt(data.size + 36).put(data).array()
                head + hmac(key, head) + SUFFIX_55AA
            }
            else -> {
                val data = ecb(Cipher.ENCRYPT_MODE, key, pad(body)).let { if (cmd in BARE_COMMANDS) it else versionHeader + it }
                val head = ByteBuffer.allocate(16 + data.size)
                    .putInt(PREFIX_55AA).putInt(seq++).putInt(cmd).putInt(data.size + 8).put(data).array()
                val crc = CRC32().apply { update(head) }.value.toInt()
                head + ByteBuffer.allocate(4).putInt(crc).array() + SUFFIX_55AA
            }
        }
    }

    /** Czyta jedną ramkę i zwraca jej odszyfrowaną treść (bez kodu powrotu i nagłówka wersji). */
    fun read(input: DataInputStream): TuyaFrame {
        val prefix = input.readInt()
        if (prefix == PREFIX_6699) return read6699(input, key)
        if (prefix != PREFIX_55AA) throw IOException("nieznana odpowiedź żarówki")
        val seqNo = input.readInt()
        val cmd = input.readInt()
        val length = input.readInt()
        val tail = if (version == "3.4") 36 else 8
        if (length !in tail..MAX_LENGTH) throw IOException("uszkodzona odpowiedź żarówki")
        val body = ByteArray(length).also(input::readFully)
        val head = ByteBuffer.allocate(16).putInt(prefix).putInt(seqNo).putInt(cmd).putInt(length).array()
        var data = body.copyOf(length - tail)
        if (version == "3.4" && !MessageDigest.isEqual(hmac(key, head + data), body.copyOfRange(length - 36, length - 4))) {
            throw TuyaKeyException("zły klucz")
        }
        data = dropReturnCode(data)
        if (version != "3.4") data = dropVersion(data)
        if (data.isEmpty()) return TuyaFrame(cmd, data)
        val plain = try {
            unpad(ecb(Cipher.DECRYPT_MODE, key, data))
        } catch (e: GeneralSecurityException) {
            // 3.3 zgłasza błędy zwykłym tekstem
            if (data.all { it in 32..126 }) data else throw TuyaKeyException("zły klucz")
        }
        return TuyaFrame(cmd, dropVersion(plain))
    }

    private fun dropVersion(data: ByteArray): ByteArray =
        if (data.size >= 15 && String(data, 0, 3, Charsets.ISO_8859_1) == version) {
            data.copyOfRange(15, data.size)
        } else {
            data
        }

    private fun read6699(input: DataInputStream, key: ByteArray): TuyaFrame {
        val head = ByteArray(14).also(input::readFully)
        val length = ByteBuffer.wrap(head).getInt(10)
        if (length !in 28..MAX_LENGTH) throw IOException("uszkodzona odpowiedź żarówki")
        val body = ByteArray(length).also(input::readFully)
        input.readInt() // końcówka
        val plain = try {
            gcm(Cipher.DECRYPT_MODE, key, body.copyOf(12), head, body.copyOfRange(12, length))
        } catch (e: GeneralSecurityException) {
            throw TuyaKeyException("zły klucz")
        }
        return TuyaFrame(ByteBuffer.wrap(head).getInt(6), dropVersion(dropReturnCode(plain)))
    }

    companion object {
        const val PREFIX_55AA = 0x000055AA
        const val PREFIX_6699 = 0x00006699
        private val SUFFIX_55AA = byteArrayOf(0, 0, 0xAA.toByte(), 0x55)
        private val SUFFIX_6699 = byteArrayOf(0, 0, 0x99.toByte(), 0x66)
        private const val MAX_LENGTH = 16 * 1024
        private val random = SecureRandom()

        const val KEY_START = 3
        const val KEY_RESPONSE = 4
        const val KEY_FINISH = 5
        const val CONTROL = 7
        const val HEARTBEAT = 9
        const val QUERY = 10
        const val CONTROL_NEW = 13
        const val QUERY_NEW = 16
        const val FIND_DEVICES = 0x25
        private val BARE_COMMANDS = setOf(KEY_START, KEY_RESPONSE, KEY_FINISH, HEARTBEAT, QUERY, QUERY_NEW)

        fun pack6699(cmd: Int, plain: ByteArray, key: ByteArray, seq: Int): ByteArray {
            val iv = ByteArray(12).also(random::nextBytes)
            val head = ByteBuffer.allocate(14).putShort(0).putInt(seq).putInt(cmd).putInt(plain.size + 28).array()
            return ByteBuffer.allocate(4).putInt(PREFIX_6699).array() + head + iv +
                gcm(Cipher.ENCRYPT_MODE, key, iv, head, plain) + SUFFIX_6699
        }

        /** Odpowiedzi zaczynają się 4-bajtowym kodem powrotu; w samodzielnych zgłoszeniach może go nie być. */
        private fun dropReturnCode(d: ByteArray): ByteArray =
            if (d.size >= 4 && d[0] == 0.toByte() && d[1] == 0.toByte() && d[2] == 0.toByte()) d.copyOfRange(4, d.size) else d

        /** Rozgłoszenie UDP żarówki, szyfrowane kluczem wspólnym dla wszystkich urządzeń Tuya. */
        fun decodeBroadcast(packet: ByteArray): JSONObject? = try {
            val prefix = if (packet.size > 20) ByteBuffer.wrap(packet).getInt(0) else 0
            val plain = when (prefix) {
                PREFIX_6699 -> TuyaCodec("3.5", UDP_KEY).read(DataInputStream(packet.inputStream())).payload
                PREFIX_55AA -> {
                    val data = dropReturnCode(packet.copyOfRange(16, packet.size - 8))
                    if (data[0] == '{'.code.toByte()) data else unpad(ecb(Cipher.DECRYPT_MODE, UDP_KEY, data))
                }
                else -> unpad(ecb(Cipher.DECRYPT_MODE, UDP_KEY, packet))
            }
            JSONObject(String(plain).trimEnd('\u0000'))
        } catch (e: Exception) { // obcy pakiet na tym samym porcie
            null
        }

        val UDP_KEY: ByteArray = MessageDigest.getInstance("MD5").digest("yGAdlopoPVldABfn".toByteArray())

        fun hmac(key: ByteArray, data: ByteArray): ByteArray =
            Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")) }.doFinal(data)

        // ECB i stałe nagłówki narzuca protokół żarówek
        fun ecb(mode: Int, key: ByteArray, data: ByteArray): ByteArray =
            Cipher.getInstance("AES/ECB/NoPadding").apply { init(mode, SecretKeySpec(key, "AES")) }.doFinal(data)

        fun gcm(mode: Int, key: ByteArray, iv: ByteArray, aad: ByteArray?, data: ByteArray): ByteArray =
            Cipher.getInstance("AES/GCM/NoPadding").run {
                init(mode, SecretKeySpec(key, "AES"), GCMParameterSpec(128, iv))
                if (aad != null) updateAAD(aad)
                doFinal(data)
            }

        fun pad(d: ByteArray): ByteArray {
            val n = 16 - d.size % 16
            return d + ByteArray(n) { n.toByte() }
        }

        fun unpad(d: ByteArray): ByteArray {
            val n = if (d.isEmpty()) 0 else d.last().toInt()
            if (n !in 1..16 || d.takeLast(n).any { it.toInt() != n }) throw GeneralSecurityException("złe wypełnienie")
            return d.copyOf(d.size - n)
        }
    }
}

/**
 * Otwarte połączenie z jedną żarówką w sieci domowej. Odpowiedzi czyta osobny wątek i przekazuje do [onDps].
 */
class TuyaSession private constructor(
    private val socket: Socket,
    private val input: DataInputStream,
    private val codec: TuyaCodec,
    private val id: String,
    private val version: String,
    private val dpList: List<String>,
    private val onDps: (JSONObject) -> Unit,
    private val onClosed: () -> Unit,
) : Closeable {
    @Volatile var isOpen = true
        private set
    @Volatile var lastReply = System.nanoTime()
        private set
    private var listQuery = false // część żarówek 3.3 odpowiada dopiero na pytanie o konkretne punkty danych

    private val modern get() = version != "3.3"

    fun control(values: Map<String, Any>) {
        val dps = values.entries.joinToString(",", "{", "}") { (k, v) ->
            JSONObject.quote(k) + ":" + if (v is String) JSONObject.quote(v) else v.toString()
        }
        val t = System.currentTimeMillis() / 1000
        if (modern) {
            send(TuyaCodec.CONTROL_NEW, """{"protocol":5,"t":$t,"data":{"dps":$dps}}""")
        } else {
            send(TuyaCodec.CONTROL, """{"devId":"$id","uid":"$id","t":"$t","dps":$dps}""")
        }
    }

    fun query() {
        val t = System.currentTimeMillis() / 1000
        when {
            modern -> send(TuyaCodec.QUERY_NEW, "{}")
            listQuery -> {
                val dps = dpList.joinToString(",", "{", "}") { "\"$it\":null" }
                send(TuyaCodec.CONTROL_NEW, """{"devId":"$id","uid":"$id","t":"$t","dps":$dps}""")
            }
            else -> send(TuyaCodec.QUERY, """{"gwId":"$id","devId":"$id","uid":"$id","t":"$t"}""")
        }
    }

    fun heartbeat() = send(TuyaCodec.HEARTBEAT, """{"gwId":"$id","devId":"$id"}""")

    override fun close() {
        isOpen = false
        runCatching { socket.close() }
    }

    private fun send(cmd: Int, body: String) = write(codec.encode(cmd, body.toByteArray()))

    private fun write(data: ByteArray) = synchronized(this) {
        socket.getOutputStream().run {
            write(data)
            flush()
        }
    }

    /** Klucz sesji z dwóch losowych liczb; każde połączenie szyfruje się innym. */
    private fun negotiate() {
        val real = codec.key
        val mine = ByteArray(16).also(SecureRandom()::nextBytes)
        write(codec.encode(TuyaCodec.KEY_START, mine))
        val reply = codec.read(input)
        if (reply.cmd != TuyaCodec.KEY_RESPONSE || reply.payload.size < 48) throw IOException("żarówka przerwała łączenie")
        val data = reply.payload.copyOfRange(reply.payload.size - 48, reply.payload.size)
        val theirs = data.copyOf(16)
        if (!MessageDigest.isEqual(TuyaCodec.hmac(real, mine), data.copyOfRange(16, 48))) throw TuyaKeyException("zły klucz")
        write(codec.encode(TuyaCodec.KEY_FINISH, TuyaCodec.hmac(real, theirs)))
        val mixed = ByteArray(16) { (mine[it].toInt() xor theirs[it].toInt()).toByte() }
        codec.key = if (version == "3.4") {
            TuyaCodec.ecb(Cipher.ENCRYPT_MODE, real, mixed)
        } else {
            TuyaCodec.gcm(Cipher.ENCRYPT_MODE, real, mine.copyOf(12), null, mixed).copyOf(16)
        }
    }

    private fun readDps(): JSONObject? {
        val frame = codec.read(input)
        lastReply = System.nanoTime()
        val text = String(frame.payload)
        if (!modern && "data unvalid" in text && !listQuery) {
            listQuery = true
            query()
            return null
        }
        val json = try {
            JSONObject(text)
        } catch (e: JSONException) { // puste potwierdzenia
            return null
        }
        return json.optJSONObject("dps") ?: json.optJSONObject("data")?.optJSONObject("dps")
    }

    private fun startReader() {
        socket.soTimeout = 0
        Thread({
            try {
                while (isOpen) readDps()?.let(onDps)
            } catch (e: IOException) {
                // rozłączenie obsłuży pętla żarówki
            } finally {
                close()
                onClosed()
            }
        }, "tuya-read-${id.takeLast(4)}").apply { isDaemon = true }.start()
    }

    companion object {
        const val PORT = 6668

        /** Łączy, ustala klucz i czeka na pierwszy stan. Udane otwarcie znaczy, że klucz pasuje. */
        fun open(
            host: String, id: String, key: String, version: String, dpList: List<String>,
            connectTimeout: Int = 3000, onClosed: () -> Unit = {}, onDps: (JSONObject) -> Unit = {},
        ): TuyaSession {
            val socket = Socket()
            try {
                socket.tcpNoDelay = true
                socket.connect(InetSocketAddress(host, PORT), connectTimeout)
                socket.soTimeout = 3000
                val stream = DataInputStream(BufferedInputStream(socket.getInputStream()))
                val codec = TuyaCodec(version, key.toByteArray(Charsets.ISO_8859_1))
                val s = TuyaSession(socket, stream, codec, id, version, dpList, onDps, onClosed)
                if (s.modern) s.negotiate()
                s.query()
                var first: JSONObject? = null
                for (attempt in 0 until 4) {
                    first = s.readDps()
                    if (first != null) break
                }
                onDps(first ?: throw IOException("żarówka nie podała stanu"))
                s.startReader()
                return s
            } catch (e: Exception) {
                runCatching { socket.close() }
                throw e as? IOException ?: IOException(e)
            }
        }
    }
}
