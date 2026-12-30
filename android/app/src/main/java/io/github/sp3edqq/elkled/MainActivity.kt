package io.github.sp3edqq.elkled

import android.bluetooth.BluetoothAdapter
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Lightbulb
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material.icons.outlined.Timer
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import io.github.sp3edqq.elkled.ui.ColorScreen
import io.github.sp3edqq.elkled.ui.DevicesScreen
import io.github.sp3edqq.elkled.ui.ElkTheme
import io.github.sp3edqq.elkled.ui.TimerScreen

class MainActivity : ComponentActivity() {
    private val model: AppModel by viewModels()
    private var afterBluetooth: (() -> Unit)? = null

    private val scanCode = registerForActivityResult(ScanContract()) { result ->
        val text = result.contents ?: return@registerForActivityResult
        if (model.import(text) && model.config.strip != null) withBluetooth {}
    }
    private val askPermission = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
        model.refreshPermission()
        if (granted.isNotEmpty() && granted.values.all { it }) {
            withBluetooth(afterBluetooth ?: {})
        } else if (granted.isNotEmpty() && model.bluetoothPermissions.none(::shouldShowRequestPermissionRationale)) {
            // Android nie pokaże już pytania; zgodę można nadać tylko w ustawieniach
            model.message = "Zezwól na urządzenia w pobliżu w ustawieniach aplikacji"
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
        }
    }
    private val enableBluetooth = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        if (it.resultCode == RESULT_OK) afterBluetooth?.invoke()
        afterBluetooth = null
    }

    private fun withBluetooth(action: () -> Unit) {
        model.refreshPermission()
        when {
            !model.hasBluetooth -> model.message = "Ten telefon nie ma Bluetooth"
            !model.hasBluetoothPermission -> {
                afterBluetooth = action
                askPermission.launch(model.bluetoothPermissions)
            }
            !model.bluetoothEnabled -> {
                afterBluetooth = action
                enableBluetooth.launch(Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE))
            }
            else -> {
                afterBluetooth = null
                action()
            }
        }
    }

    private fun openScanner() = try {
        scanCode.launch(
            ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE).setBeepEnabled(false).setOrientationLocked(false)
                .setPrompt("Skieruj aparat na kod w programie ELK LED na komputerze"),
        )
    } catch (e: ActivityNotFoundException) {
        model.message = "Nie można otworzyć aparatu"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { ElkTheme { Screen() } }
    }

    override fun onStart() {
        super.onStart()
        model.start()
    }

    override fun onStop() {
        super.onStop()
        model.stop()
    }

    @Composable
    private fun Screen() {
        var tab by rememberSaveable { mutableIntStateOf(0) }
        val snackbar = remember { SnackbarHostState() }
        val message = model.message
        LaunchedEffect(message) {
            if (message != null) {
                snackbar.showSnackbar(message)
                model.message = null
            }
        }
        val tabs = listOf("Kolor" to Icons.Outlined.Palette, "Urządzenia" to Icons.Outlined.Lightbulb, "Timer" to Icons.Outlined.Timer)
        Scaffold(
            snackbarHost = { SnackbarHost(snackbar) },
            bottomBar = {
                NavigationBar {
                    tabs.forEachIndexed { i, (name, icon) ->
                        NavigationBarItem(tab == i, { tab = i }, { Icon(icon, null) }, label = { Text(name) })
                    }
                }
            },
        ) { insets ->
            Box(Modifier.fillMaxSize().padding(insets), contentAlignment = Alignment.TopCenter) {
                key(tab) {
                    Column(
                        Modifier.verticalScroll(rememberScrollState()).widthIn(max = 600.dp).fillMaxWidth().padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(tabs[tab].first, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                        when (tab) {
                            0 -> ColorScreen(model) { tab = 1 }
                            1 -> DevicesScreen(model, ::openScanner, ::withBluetooth)
                            else -> TimerScreen(model)
                        }
                    }
                }
            }
        }
    }
}
