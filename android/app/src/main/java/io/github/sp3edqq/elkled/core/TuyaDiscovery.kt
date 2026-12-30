package io.github.sp3edqq.elkled.core

import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.net.SocketTimeoutException
import java.util.concurrent.Callable
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors

/** Szuka adresów żarówek w sieci domowej: najpierw słucha ich rozgłoszeń, potem sprawdza port 6668. */
object TuyaDiscovery {
    private val PORTS = listOf(6666, 6667, 7000)

    fun run(bulbs: Collection<TuyaBulb>, listenMs: Long = 8000, onFound: (id: String, ip: String, version: String?) -> Unit) {
        val wanted = bulbs.associateBy { it.id }
        val found = ConcurrentHashMap.newKeySet<String>()
        val end = System.nanoTime() + listenMs * 1_000_000
        val listeners = PORTS.map { port ->
            Thread({ listen(port, end) { id, ip, version -> if (id in wanted && found.add(id)) onFound(id, ip, version) } }, "tuya-udp-$port")
                .apply { isDaemon = true; start() }
        }
        while (System.nanoTime() < end && found.size < wanted.size) {
            askDevices()
            for (i in 0 until 10) if (found.size < wanted.size && System.nanoTime() < end) Thread.sleep(300)
        }
        if (found.size == wanted.size) return
        listeners.forEach { it.join(1500) }
        scanPorts(wanted.filterKeys { it !in found }.values.filter { !it.online }, onFound)
    }

    private fun listen(port: Int, end: Long, onDevice: (String, String, String?) -> Unit) {
        try {
            DatagramSocket(null).use { socket ->
                socket.reuseAddress = true
                socket.bind(InetSocketAddress(port))
                socket.soTimeout = 500
                val packet = DatagramPacket(ByteArray(4096), 4096)
                while (System.nanoTime() < end) {
                    try {
                        packet.length = 4096
                        socket.receive(packet)
                    } catch (e: SocketTimeoutException) {
                        continue
                    }
                    val json = TuyaCodec.decodeBroadcast(packet.data.copyOf(packet.length)) ?: continue
                    val id = json.optString("gwId")
                    val ip = json.optString("ip").ifEmpty { packet.address.hostAddress.orEmpty() }
                    if (id.isNotEmpty() && ip.isNotEmpty()) onDevice(id, ip, json.optString("version").takeIf { it in VERSIONS })
                }
            }
        } catch (e: IOException) {
            // port zajęty albo brak sieci: zostają pozostałe sposoby
        }
    }

    /** Żarówki 3.5 przedstawiają się dopiero po zapytaniu. */
    private fun askDevices() {
        for ((address, broadcast) in localNetworks()) {
            try {
                val body = """{"from":"app","ip":"${address.hostAddress}"}""".toByteArray()
                val data = TuyaCodec.pack6699(TuyaCodec.FIND_DEVICES, body, TuyaCodec.UDP_KEY, 0)
                DatagramSocket().use {
                    it.broadcast = true
                    it.send(DatagramPacket(data, data.size, broadcast, 7000))
                }
            } catch (e: IOException) {
                // sieć bez rozgłoszeń
            }
        }
    }

    private fun scanPorts(missing: Collection<TuyaBulb>, onFound: (String, String, String?) -> Unit) {
        if (missing.isEmpty()) return
        val hosts = localNetworks().flatMap { (address, _) ->
            val b = address.address
            (1..254).map { InetAddress.getByAddress(byteArrayOf(b[0], b[1], b[2], it.toByte())) }.filter { it != address }
        }
        val pool = Executors.newFixedThreadPool(64)
        val open = try {
            pool.invokeAll(hosts.map { host ->
                Callable {
                    try {
                        Socket().use { it.connect(InetSocketAddress(host, TuyaSession.PORT), 500) }
                        host.hostAddress
                    } catch (e: IOException) {
                        null
                    }
                }
            }).mapNotNull { it.get() }.toMutableList()
        } finally {
            pool.shutdownNow()
        }
        for (bulb in missing) {
            for (host in open.toList()) {
                val version = bulb.probe(host) ?: continue
                open.remove(host)
                onFound(bulb.id, host, version)
                break
            }
        }
    }

    private fun localNetworks(): List<Pair<InetAddress, InetAddress>> = try {
        NetworkInterface.getNetworkInterfaces().toList().filter { it.isUp && !it.isLoopback }.flatMap { it.interfaceAddresses }
            .filter { it.address is Inet4Address && it.address.isSiteLocalAddress && it.broadcast != null }
            .map { it.address to it.broadcast }
    } catch (e: IOException) {
        emptyList()
    }

    private val VERSIONS = setOf("3.3", "3.4", "3.5")
}
