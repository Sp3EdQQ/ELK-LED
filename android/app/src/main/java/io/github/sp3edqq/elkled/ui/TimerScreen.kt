package io.github.sp3edqq.elkled.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TimeInput
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.sp3edqq.elkled.AppModel
import io.github.sp3edqq.elkled.core.Schedule

private val DAYS = listOf(
    "Pn" to "poniedziałek", "Wt" to "wtorek", "Śr" to "środa", "Cz" to "czwartek", "Pt" to "piątek", "So" to "sobota", "Nd" to "niedziela",
)

@Composable
fun TimerScreen(model: AppModel) {
    var on by remember { mutableStateOf(model.config.turnOn) }
    var off by remember { mutableStateOf(model.config.turnOff) }
    Card(title = "Harmonogram taśmy") {
        Hint("Taśma sama włączy się i wyłączy o podanej godzinie, także gdy telefon jest daleko. Nie dotyczy żarówek.")
    }
    ScheduleCard("Włącz o", on) { on = it }
    ScheduleCard("Wyłącz o", off) { off = it }
    Button({ model.saveSchedule(on, off) }, Modifier.fillMaxWidth(), enabled = model.config.strip != null) { Text("Zapisz w sterowniku") }
    if (model.config.strip == null) Hint("Najpierw połącz taśmę w zakładce Urządzenia.")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ScheduleCard(title: String, value: Schedule, onChange: (Schedule) -> Unit) = Card {
    var picking by remember { mutableStateOf(false) }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Switch(value.enabled, { onChange(value.copy(enabled = it)) }, Modifier.semantics { contentDescription = title })
        Text(title, Modifier.weight(1f))
        FilledTonalButton({ picking = true }) { Text("%02d:%02d".format(value.hour, value.minute), fontSize = 18.sp) }
    }
    Row(Modifier.padding(top = 12.dp), Arrangement.spacedBy(4.dp)) {
        DAYS.forEachIndexed { i, (short, full) ->
            val bit = 1 shl i
            val chosen = value.days and bit != 0
            Surface(
                selected = chosen, onClick = { onChange(value.copy(days = value.days xor bit)) },
                modifier = Modifier.weight(1f).height(48.dp).semantics { contentDescription = full }, shape = RoundedCornerShape(12.dp),
                color = if (chosen) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                contentColor = if (chosen) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
            ) {
                Column(verticalArrangement = Arrangement.Center) { Text(short, Modifier.fillMaxWidth(), fontSize = 14.sp, textAlign = TextAlign.Center) }
            }
        }
    }
    if (picking) {
        val state = rememberTimePickerState(value.hour, value.minute, is24Hour = true)
        AlertDialog(
            onDismissRequest = { picking = false },
            title = { Text(title) },
            text = { TimeInput(state) },
            confirmButton = {
                TextButton({
                    onChange(value.copy(hour = state.hour, minute = state.minute, enabled = true))
                    picking = false
                }) { Text("Gotowe") }
            },
            dismissButton = { TextButton({ picking = false }) { Text("Anuluj") } },
        )
    }
}
