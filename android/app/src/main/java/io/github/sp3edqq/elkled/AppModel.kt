package io.github.sp3edqq.elkled

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import io.github.sp3edqq.elkled.core.Config
import io.github.sp3edqq.elkled.core.ElkProtocol
import io.github.sp3edqq.elkled.core.Group
import io.github.sp3edqq.elkled.core.Rgb
import io.github.sp3edqq.elkled.core.STRIP
import io.github.sp3edqq.elkled.core.Schedule
import io.github.sp3edqq.elkled.core.Store
import io.github.sp3edqq.elkled.core.StripInfo
import io.github.sp3edqq.elkled.core.Transfer
import io.github.sp3edqq.elkled.core.TuyaBulb
import io.github.sp3edqq.elkled.core.TuyaDiscovery
import java.io.File
import java.io.IOException
import java.util.UUID
import kotlin.concurrent.thread

data class BulbState(val online: Boolean, val isOn: Boolean?, val problem: String?)

/** Stan aplikacji i wszystkie polecenia. Połączenia działają tylko wtedy, gdy aplikacja jest na ekranie. */
class AppModel(app: Application) : AndroidViewModel(app), TuyaBulb.Listener {
    private val store = Store(File(app.filesDir, "elkled.json"))
    private val main = Handler(Looper.getMainLooper())
    private val strip = LedStrip(app) { stripState = it }

    var config by mutableStateOf(store.load())
        private set
    var stripState by mutableStateOf(StripState.OFF)
        private set
    var stripOn by mutableStateOf(true)
        private set
    val bulbStates = mutableStateMapOf<String, BulbState>()
    var searchingBulbs by mutableStateOf(false)
        private set
    var message by mutableStateOf<String?>(null)
    val foundStrips = mutableStateListOf<FoundStrip>()

    private var bulbs = emptyMap<String, TuyaBulb>()
    private var running = false
    private var stopScan: (() -> Unit)? = null
    private var lastSearch = 0L

    val bluetoothPermissions: Array<String> =
        if (Build.VERSION.SDK_INT >= 31) arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        else arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)

    var hasBluetoothPermission by mutableStateOf(false)
        private set
    val hasBluetooth get() = strip.hasBluetooth
    val bluetoothEnabled get() = strip.isEnabled

    /** Czy świeci choć jedno z zaznaczonych świateł. */
    val isOn: Boolean
        get() = config.selected.any { if (it == STRIP) stripOn else bulbStates[it]?.isOn == true } ||
            (config.selected.isEmpty() && stripOn)

    // ------------------------------------------------------------ życie aplikacji
    fun start() {
        running = true
        useWifi()
        startBulbs()
        refreshPermission()
    }

    /** Zwalniamy taśmę i żarówki, żeby mógł się z nimi połączyć komputer. */
    fun stop() {
        running = false
        stopScanning()
        strip.disconnect()
        stopBulbs()
        connectivity.runCatching { unregisterNetworkCallback(wifi) }
        connectivity.bindProcessToNetwork(null)
        saveNow()
    }

    fun refreshPermission() {
        hasBluetoothPermission = bluetoothPermissions.all {
            getApplication<Application>().checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED
        }
        if (running && stripState == StripState.OFF) connectStrip()
    }

    private fun connectStrip() {
        val info = config.strip ?: return
        if (running && hasBluetoothPermission && strip.hasBluetooth) strip.connect(info.address, info.name, info.variant)
    }

    // Domowa sieć bez internetu nie jest dla Androida domyślna: bez tego polecenia poszłyby przez dane komórkowe.
    private val connectivity = app.getSystemService(ConnectivityManager::class.java)
    private val wifi = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            connectivity.bindProcessToNetwork(network)
        }

        override fun onLost(network: Network) {
            connectivity.bindProcessToNetwork(null)
        }
    }

    private fun useWifi() {
        val request = NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET).build()
        connectivity.runCatching { registerNetworkCallback(request, wifi) }
    }

    // ------------------------------------------------------------ żarówki
    private fun startBulbs() {
        stopBulbs()
        if (!running) return
        bulbs = config.bulbs.associate { it.id to TuyaBulb(it, this) }
        bulbStates.keys.retainAll(bulbs.keys)
        bulbs.values.forEach { it.start() }
    }

    private fun stopBulbs() {
        bulbs.values.forEach { it.stop() }
        bulbs = emptyMap()
        for ((id, state) in bulbStates.toMap()) bulbStates[id] = state.copy(online = false)
    }

    override fun onBulbState(id: String, online: Boolean, isOn: Boolean?, problem: String?) {
        main.post { if (id in bulbs) bulbStates[id] = BulbState(online, isOn, problem) }
    }

    override fun onAddressNeeded() {
        main.post { searchBulbs(force = false) }
    }

    fun searchBulbs(force: Boolean = true) {
        val now = System.nanoTime()
        if (searchingBulbs || bulbs.isEmpty() || (!force && now - lastSearch < 30_000_000_000)) return
        searchingBulbs = true
        lastSearch = now
        val wanted = bulbs.values.toList()
        thread(name = "tuya-search", isDaemon = true) {
            // część telefonów odrzuca rozgłoszenia, dopóki aplikacja o nie nie poprosi
            val lock = getApplication<Application>().getSystemService(WifiManager::class.java)?.createMulticastLock("elkled")
            lock?.acquire()
            try {
                TuyaDiscovery.run(wanted) { id, ip, version -> main.post { bulbFound(id, ip, version) } }
            } finally {
                lock?.release()
                main.post {
                    searchingBulbs = false
                    if (force) {
                        val missing = config.bulbs.filter { bulbStates[it.id]?.online != true }.map { it.name }
                        message = if (missing.isEmpty()) "Wszystkie żarówki są w sieci" else "Nie odpowiada: ${missing.joinToString()}"
                    }
                }
            }
        }
    }

    private fun bulbFound(id: String, ip: String, version: String?) {
        bulbs[id]?.setAddress(ip, version)
        update(config.copy(bulbs = config.bulbs.map { if (it.id == id) it.copy(ip = ip, version = version ?: it.version) else it }))
    }

    // ------------------------------------------------------------ sterowanie
    private val targets get() = config.selected.mapNotNull(bulbs::get)

    private fun toStrip(command: LedStrip.() -> Boolean) {
        if (config.lights.isEmpty()) message = "Najpierw dodaj światła w zakładce Urządzenia"
        else if (config.selected.isEmpty()) message = "Zaznacz światła u góry"
        else if (STRIP in config.selected && !strip.command() && config.selected.size == 1) message = "Taśma nie jest połączona"
    }

    private fun markOn(ids: Collection<String>, on: Boolean) {
        for (id in ids) if (id == STRIP) stripOn = on else bulbStates[id]?.let { bulbStates[id] = it.copy(isOn = on) }
    }

    fun setPower(on: Boolean) {
        toStrip { power(on) }
        targets.forEach { it.power(on) }
        markOn(config.selected, on)
    }

    fun switchLight(id: String, on: Boolean) {
        if (id == STRIP) {
            if (!strip.power(on)) {
                message = "Taśma nie jest połączona"
                return
            }
        } else {
            bulbs[id]?.power(on)
        }
        markOn(listOf(id), on)
    }

    fun setColor(color: Rgb) {
        update(config.copy(color = color, white = null))
        wakeStrip()
        toStrip { color(color) }
        applyToBulbs()
    }

    fun setWhite(kelvin: Int) {
        update(config.copy(white = kelvin, kelvin = kelvin))
        wakeStrip()
        toStrip { color(Rgb.kelvin(kelvin)) }
        applyToBulbs()
    }

    fun setBrightness(percent: Int) {
        update(config.copy(brightness = percent))
        toStrip { brightness(percent) }
        if (isOn) applyToBulbs()
    }

    private fun wakeStrip() {
        if (STRIP in config.selected && !stripOn && strip.power(true)) stripOn = true
    }

    private fun applyToBulbs() {
        val white = config.white
        for (bulb in targets) if (white != null) bulb.white(white, config.brightness) else bulb.colour(config.color, config.brightness)
        markOn(config.selected - STRIP, true)
    }

    // ------------------------------------------------------------ wybór świateł i grupy
    fun toggleLight(id: String) = update(
        config.copy(unselected = if (id in config.unselected) config.unselected - id else config.unselected + id),
    )

    fun selectAll() = update(config.copy(unselected = emptySet()))

    fun selectGroup(group: Group) = update(
        config.copy(unselected = config.lights.map { it.first }.toSet() - group.members),
    )

    fun saveGroup(id: String?, name: String, members: Set<String>) {
        val group = Group(id ?: UUID.randomUUID().toString().take(8), name, members)
        val groups = if (id == null) config.groups + group else config.groups.map { if (it.id == id) group else it }
        update(config.copy(groups = groups))
    }

    fun deleteGroup(id: String) = update(config.copy(groups = config.groups.filter { it.id != id }))

    fun addFavorite() {
        val color = config.white?.let(Rgb::kelvin) ?: config.color
        update(config.copy(favorites = (listOf(color) + (config.favorites - color)).take(12)))
    }

    fun removeFavorite(color: Rgb) = update(config.copy(favorites = config.favorites - color))

    // ------------------------------------------------------------ taśma
    fun startScanning() {
        stopScanning()
        foundStrips.clear()
        strip.disconnect() // połączona taśma się nie ogłasza
        stopScan = strip.scan { found ->
            if (!ElkProtocol.isKnownName(found.name)) return@scan
            val i = foundStrips.indexOfFirst { it.address == found.address }
            if (i < 0) foundStrips.add(found) else foundStrips[i] = found
        }
    }

    fun stopScanning() {
        stopScan?.invoke()
        stopScan = null
    }

    /** Zamknięcie listy bez wyboru: wracamy do zapisanej taśmy. */
    fun cancelScanning() {
        stopScanning()
        if (stripState == StripState.OFF) connectStrip()
    }

    fun chooseStrip(found: FoundStrip) {
        stopScanning()
        update(config.copy(strip = StripInfo(found.address, found.name)))
        connectStrip()
    }

    fun forgetStrip() {
        strip.disconnect()
        update(config.copy(strip = null))
    }

    fun setVariant(key: String) {
        val info = config.strip ?: return
        update(config.copy(strip = info.copy(variant = key)))
        strip.setVariant(key)
    }

    fun saveSchedule(on: Schedule, off: Schedule) {
        update(config.copy(turnOn = on, turnOff = off))
        if (!strip.isConnected) {
            message = "Zapisano w telefonie. Połącz taśmę i zapisz jeszcze raz."
            return
        }
        strip.syncTime()
        strip.schedule(true, on.hour, on.minute, on.days, on.enabled && on.days != 0)
        strip.schedule(false, off.hour, off.minute, off.days, off.enabled && off.days != 0)
        message = "Zapisano w sterowniku taśmy"
    }

    // ------------------------------------------------------------ przeniesienie z komputera
    fun import(text: String): Boolean {
        val new = Transfer.decode(text)
        if (new == null) {
            message = "To nie jest kod z programu ELK LED"
            return false
        }
        strip.disconnect()
        update(
            config.copy(
                strip = new.strip ?: config.strip, bulbs = new.bulbs, groups = new.groups, unselected = emptySet(),
                favorites = (new.favorites + config.favorites).distinct().take(12),
            ),
        )
        saveNow()
        startBulbs()
        connectStrip()
        message = "Przeniesiono światła: ${config.lights.size}"
        return true
    }

    fun removeBulbs() {
        update(config.copy(bulbs = emptyList()))
        saveNow()
        startBulbs()
    }

    // ------------------------------------------------------------ zapis
    private val save = Runnable { saveNow() }

    private fun update(new: Config) {
        config = new
        main.removeCallbacks(save)
        main.postDelayed(save, 800)
    }

    private fun saveNow() {
        main.removeCallbacks(save)
        try {
            store.save(config)
        } catch (e: IOException) {
            message = "Nie udało się zapisać ustawień"
        }
    }
}
