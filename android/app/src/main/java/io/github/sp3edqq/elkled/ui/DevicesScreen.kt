package io.github.sp3edqq.elkled.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import io.github.sp3edqq.elkled.AppModel
import io.github.sp3edqq.elkled.StripState
import io.github.sp3edqq.elkled.core.Group
import io.github.sp3edqq.elkled.core.STRIP
import io.github.sp3edqq.elkled.core.StripVariant

@Composable
fun DevicesScreen(model: AppModel, onScanCode: () -> Unit, onBluetooth: (then: () -> Unit) -> Unit) {
    var searching by rememberSaveable { mutableStateOf(false) }
    var editing by remember { mutableStateOf<Group?>(null) }
    var creating by rememberSaveable { mutableStateOf(false) }

    StripCard(model, onBluetooth) { onBluetooth { searching = true } }
    BulbsCard(model, onScanCode)
    if (model.config.lights.isNotEmpty()) GroupsCard(model, { creating = true }) { editing = it }

    if (searching) SearchDialog(model) { searching = false }
    if (creating) GroupDialog(model, null) { creating = false }
    editing?.let { GroupDialog(model, it) { editing = null } }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun StripCard(model: AppModel, onBluetooth: (() -> Unit) -> Unit, onSearch: () -> Unit) = Card(title = "Taśma LED") {
    val strip = model.config.strip
    if (!model.hasBluetooth) {
        Hint("Ten telefon nie ma Bluetooth.")
        return@Card
    }
    if (strip == null) {
        Hint("Taśma ze sterownikiem ELK-BLEDOM. Zamknij jej program na komputerze: przyjmuje tylko jedno połączenie naraz.")
        Button(onSearch, Modifier.padding(top = 12.dp)) { Text("Szukaj taśmy") }
        return@Card
    }
    val status = when {
        !model.hasBluetoothPermission -> "brak zgody na Bluetooth"
        model.stripState == StripState.CONNECTED -> "połączona"
        model.stripState == StripState.CONNECTING -> "łączę…"
        model.stripState == StripState.RETRYING -> "nie odpowiada, próbuję ponownie"
        model.stripState == StripState.NO_BLUETOOTH -> "Bluetooth jest wyłączony"
        else -> "nie połączona"
    }
    LightRow(strip.name, status, lightColor(model, STRIP), model.stripOn, model.stripState == StripState.CONNECTED) { model.switchLight(STRIP, it) }
    if (!model.hasBluetoothPermission || model.stripState == StripState.NO_BLUETOOTH) {
        Button({ onBluetooth {} }, Modifier.padding(top = 8.dp)) { Text("Włącz Bluetooth") }
    } else if (model.stripState == StripState.RETRYING) {
        Hint("Sprawdź zasilanie taśmy i zamknij jej program na komputerze.", Modifier.padding(top = 4.dp))
    }
    var menu by remember { mutableStateOf(false) }
    FlowRow(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        FilledTonalButton(onSearch) { Text("Szukaj innej") }
        Box {
            TextButton({ menu = true }) { Text("Wariant: ${StripVariant.byKey(strip.variant)?.key ?: "automatyczny"}") }
            DropdownMenu(menu, { menu = false }) {
                for ((key, label) in listOf("auto" to "Automatycznie") + StripVariant.entries.map { it.key to it.label }) {
                    DropdownMenuItem({ Text(label) }, onClick = {
                        model.setVariant(key)
                        menu = false
                    })
                }
            }
        }
        TextButton(model::forgetStrip) { Text("Zapomnij") }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BulbsCard(model: AppModel, onScanCode: () -> Unit) = Card(title = "Żarówki Wi-Fi") {
    val bulbs = model.config.bulbs
    var removing by remember { mutableStateOf(false) }
    for (bulb in bulbs) {
        val state = model.bulbStates[bulb.id]
        val status = when {
            state == null -> "łączę…"
            state.online -> if (state.isOn == false) "wyłączona" else "włączona"
            else -> state.problem ?: "łączę…"
        }
        LightRow(bulb.name, status, lightColor(model, bulb.id), state?.isOn == true, state?.online == true) { model.switchLight(bulb.id, it) }
    }
    if (bulbs.isEmpty()) {
        Hint("Na komputerze otwórz ELK LED, wejdź w Ustawienia i kliknij „Pokaż kod dla telefonu”. Potem zeskanuj ten kod tutaj. Przeniosą się żarówki, taśma i grupy.")
        Button(onScanCode, Modifier.padding(top = 12.dp)) { Text("Skanuj kod z komputera") }
    } else {
        if (model.searchingBulbs) LinearProgressIndicator(Modifier.fillMaxWidth().padding(vertical = 8.dp))
        FlowRow(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilledTonalButton({ model.searchBulbs() }, enabled = !model.searchingBulbs) { Text(if (model.searchingBulbs) "Szukam…" else "Szukaj w sieci") }
            FilledTonalButton(onScanCode) { Text("Skanuj kod z komputera") }
            TextButton({ removing = true }) { Text("Usuń żarówki") }
        }
    }
    if (removing) {
        AlertDialog(
            onDismissRequest = { removing = false },
            title = { Text("Usunąć żarówki z telefonu?") },
            text = { Text("Żarówki i ich klucze znikną z tej aplikacji. Możesz je potem przenieść z komputera jeszcze raz.") },
            confirmButton = {
                TextButton({
                    model.removeBulbs()
                    removing = false
                }) { Text("Usuń") }
            },
            dismissButton = { TextButton({ removing = false }) { Text("Anuluj") } },
        )
    }
}

@Composable
private fun LightRow(
    name: String, status: String, dot: androidx.compose.ui.graphics.Color, on: Boolean, enabled: Boolean, onSwitch: (Boolean) -> Unit,
) = Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
    Dot(dot)
    Column(Modifier.weight(1f)) {
        Text(name)
        Hint(status)
    }
    Switch(on, onSwitch, enabled = enabled, modifier = Modifier.semantics { contentDescription = name })
}

@Composable
private fun GroupsCard(model: AppModel, onNew: () -> Unit, onEdit: (Group) -> Unit) = Card(title = "Grupy") {
    val names = model.config.lights.toMap()
    if (model.config.groups.isEmpty()) Hint("Grupa to kilka świateł, którym zmieniasz kolor razem, na przykład „Salon”.")
    for (group in model.config.groups) {
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(group.name)
                Hint(group.members.mapNotNull(names::get).joinToString().ifEmpty { "brak świateł" })
            }
            TextButton({ onEdit(group) }) { Text("Edytuj") }
        }
    }
    FilledTonalButton(onNew, Modifier.padding(top = 8.dp)) { Text("Nowa grupa") }
}

@Composable
private fun SearchDialog(model: AppModel, onClose: () -> Unit) {
    DisposableEffect(Unit) {
        model.startScanning()
        onDispose { model.cancelScanning() }
    }
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text("Taśmy w pobliżu") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                LinearProgressIndicator(Modifier.fillMaxWidth().padding(bottom = 12.dp))
                if (model.foundStrips.isEmpty()) Hint("Szukam… Jeśli taśmy nie widać, włącz jej zasilanie i zamknij jej program na komputerze.")
                for (found in model.foundStrips) {
                    Column(
                        Modifier.fillMaxWidth().clickable {
                            model.chooseStrip(found)
                            onClose()
                        }.padding(vertical = 12.dp),
                    ) {
                        Text(found.name)
                        Hint(if (found.rssi > -65) "blisko" else if (found.rssi > -80) "w pobliżu" else "daleko")
                    }
                }
            }
        },
        confirmButton = { TextButton(onClose) { Text("Zamknij") } },
    )
}

@Composable
private fun GroupDialog(model: AppModel, group: Group?, onClose: () -> Unit) {
    var name by rememberSaveable { mutableStateOf(group?.name.orEmpty()) }
    var members by remember { mutableStateOf(group?.members ?: model.config.selected) }
    val valid = name.isNotBlank() && members.isNotEmpty()
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(if (group == null) "Nowa grupa" else "Edytuj grupę") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                OutlinedTextField(name, { name = it.take(30) }, label = { Text("Nazwa") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                for ((id, light) in model.config.lights) {
                    val toggle = { members = if (id in members) members - id else members + id }
                    Row(Modifier.fillMaxWidth().clickable(onClick = toggle), verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(id in members, { toggle() })
                        Text(light)
                    }
                }
                if (group != null) {
                    TextButton({
                        model.deleteGroup(group.id)
                        onClose()
                    }) { Text("Usuń grupę", color = MaterialTheme.colorScheme.error) }
                }
            }
        },
        confirmButton = {
            TextButton({
                model.saveGroup(group?.id, name.trim(), members)
                onClose()
            }, enabled = valid) { Text("Zapisz") }
        },
        dismissButton = { TextButton(onClose) { Text("Anuluj") } },
    )
}
