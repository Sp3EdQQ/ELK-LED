package io.github.sp3edqq.elkled

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import io.github.sp3edqq.elkled.core.ElkProtocol
import io.github.sp3edqq.elkled.core.Rgb
import io.github.sp3edqq.elkled.core.StripVariant
import java.util.UUID

enum class StripState { OFF, NO_BLUETOOTH, CONNECTING, CONNECTED, RETRYING }

data class FoundStrip(val address: String, val name: String, val rssi: Int)

/**
 * Taśma na Bluetooth. Wszystko dzieje się w wątku głównym; wywołujący dba, by uprawnienia były już nadane.
 */
@SuppressLint("MissingPermission")
class LedStrip(private val context: Context, private val onState: (StripState) -> Unit) {
    private val main = Handler(Looper.getMainLooper())
    private val adapter: BluetoothAdapter? = context.getSystemService(BluetoothManager::class.java)?.adapter

    private var address: String? = null
    private var name: String? = null
    private var override: String = "auto"
    private var gatt: BluetoothGatt? = null
    private var channel: BluetoothGattCharacteristic? = null
    private var variant = StripVariant.STANDARD
    private var search: ScanCallback? = null
    private var delay = FIRST_DELAY
    private val pending = LinkedHashMap<String, ByteArray>()
    private var writing = false

    val hasBluetooth get() = adapter != null
    val isEnabled get() = adapter?.isEnabled == true
    val isConnected get() = channel != null

    // ------------------------------------------------------------ łączenie
    fun connect(address: String, name: String, variant: String) {
        disconnect()
        this.address = address
        this.name = name
        override = variant
        delay = FIRST_DELAY
        attempt()
    }

    fun disconnect() {
        address = null
        drop()
        onState(StripState.OFF)
    }

    fun setVariant(key: String) {
        override = key
        channel?.let { variant = pickVariant(it) }
    }

    private fun pickVariant(c: BluetoothGattCharacteristic) =
        StripVariant.byKey(override) ?: StripVariant.detect(name, c.instanceId)

    /** Najpierw szukamy sterownika w eterze: dopiero wtedy Android zna rodzaj jego adresu. */
    private fun attempt() {
        val target = address ?: return
        val scanner = adapter?.takeIf { it.isEnabled }?.bluetoothLeScanner
        if (scanner == null) {
            onState(StripState.NO_BLUETOOTH)
            main.postDelayed(retry, 3000)
            return
        }
        onState(StripState.CONNECTING)
        val callback = object : ScanCallback() {
            override fun onScanResult(type: Int, result: ScanResult) {
                if (search !== this) return
                stopSearch()
                open(result.device)
            }

            override fun onScanFailed(errorCode: Int) {
                if (search === this) failed()
            }
        }
        search = callback
        scanner.startScan(listOf(ScanFilter.Builder().setDeviceAddress(target).build()), FAST, callback)
        main.postDelayed(timeout, 12_000)
    }

    private fun open(device: BluetoothDevice) {
        main.removeCallbacks(timeout)
        main.postDelayed(timeout, 15_000)
        gatt = device.connectGatt(context, false, Callback(), BluetoothDevice.TRANSPORT_LE)
    }

    private val timeout = Runnable { failed() }
    private val retry = Runnable { attempt() }

    private fun failed() {
        drop()
        if (address == null) return
        onState(StripState.RETRYING)
        main.postDelayed(retry, delay)
        delay = (delay * 3 / 2).coerceAtMost(15_000)
    }

    private fun stopSearch() {
        val callback = search ?: return
        search = null
        if (isEnabled) adapter?.bluetoothLeScanner?.stopScan(callback)
    }

    private fun drop() {
        main.removeCallbacks(timeout)
        main.removeCallbacks(retry)
        main.removeCallbacks(next)
        stopSearch()
        channel = null
        writing = false
        pending.clear()
        gatt?.run {
            disconnect()
            close()
        }
        gatt = null
    }

    /** Zdarzenia przychodzą z wątku Bluetooth, więc przekazujemy je do głównego i pomijamy te ze starych połączeń. */
    private inner class Callback : BluetoothGattCallback() {
        private fun handle(g: BluetoothGatt, action: () -> Unit) {
            main.post { if (g === gatt) action() }
        }

        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) = handle(g) {
            if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                if (!g.discoverServices()) failed()
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                failed()
            }
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) = handle(g) {
            val all = g.services.flatMap { it.characteristics }
            val found = ElkProtocol.SERVICE_HINTS.firstNotNullOfOrNull { id -> all.firstOrNull { it.uuid == UUID.fromString(id) } }
            if (status != BluetoothGatt.GATT_SUCCESS || found == null) {
                failed()
                return@handle
            }
            main.removeCallbacks(timeout)
            found.writeType = if (found.properties and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE != 0) {
                BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
            } else {
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            }
            channel = found
            variant = pickVariant(found)
            delay = FIRST_DELAY
            onState(StripState.CONNECTED)
            send("time", ElkProtocol.syncTime())
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) = handle(g) {
            main.removeCallbacks(next)
            main.postDelayed(next, WRITE_GAP)
        }
    }

    // ------------------------------------------------------------ polecenia
    fun power(on: Boolean) = send("power", variant.power(on))
    fun color(c: Rgb) = send("color", variant.color(c))
    fun brightness(percent: Int) = send("brightness", variant.brightness(percent))
    fun syncTime() = send("time", ElkProtocol.syncTime())
    fun schedule(turnOn: Boolean, hour: Int, minute: Int, days: Int, enabled: Boolean) =
        send("schedule$turnOn", ElkProtocol.schedule(turnOn, hour, minute, days, enabled))

    /** Nowsze polecenie tego samego rodzaju zastępuje czekające, więc taśma nadąża za palcem. */
    private fun send(kind: String, data: ByteArray): Boolean {
        if (channel == null) return false
        pending.remove(kind)
        pending[kind] = data
        if (!writing) pump()
        return true
    }

    private val next = Runnable {
        writing = false
        pump()
    }

    private fun pump() {
        val g = gatt ?: return
        val c = channel ?: return
        val kind = pending.keys.firstOrNull() ?: return
        val data = pending.getValue(kind)
        val accepted = if (Build.VERSION.SDK_INT >= 33) {
            g.writeCharacteristic(c, data, c.writeType) == BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            c.value = data
            @Suppress("DEPRECATION")
            g.writeCharacteristic(c)
        }
        if (accepted) pending.remove(kind)
        writing = true
        main.postDelayed(next, if (accepted) 400 else WRITE_GAP) // 400 ms: na wypadek braku potwierdzenia
    }

    // ------------------------------------------------------------ szukanie nowych taśm
    /** Zwraca funkcję, która kończy szukanie, albo null, gdy Bluetooth jest wyłączony. */
    fun scan(onFound: (FoundStrip) -> Unit): (() -> Unit)? {
        val scanner = adapter?.takeIf { it.isEnabled }?.bluetoothLeScanner ?: return null
        val callback = object : ScanCallback() {
            override fun onScanResult(type: Int, result: ScanResult) {
                val found = result.scanRecord?.deviceName ?: result.device.name ?: return
                onFound(FoundStrip(result.device.address, found, result.rssi))
            }
        }
        scanner.startScan(null, FAST, callback)
        return { if (isEnabled) scanner.stopScan(callback) }
    }

    private companion object {
        const val FIRST_DELAY = 4000L // Android pozwala na 5 szukań w 30 s
        const val WRITE_GAP = 25L
        val FAST: ScanSettings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
    }
}
