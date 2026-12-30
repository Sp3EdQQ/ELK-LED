package io.github.sp3edqq.elkled.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.PowerSettingsNew
import androidx.compose.material.icons.outlined.StarBorder
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.sp3edqq.elkled.AppModel
import io.github.sp3edqq.elkled.StripState
import io.github.sp3edqq.elkled.core.KELVIN_MAX
import io.github.sp3edqq.elkled.core.KELVIN_MIN
import io.github.sp3edqq.elkled.core.PALETTE
import io.github.sp3edqq.elkled.core.Rgb
import io.github.sp3edqq.elkled.core.STRIP
import io.github.sp3edqq.elkled.core.WHITES
import kotlin.math.roundToInt

@Composable
fun ColorScreen(model: AppModel, onAddLights: () -> Unit) {
    if (model.config.lights.isEmpty()) {
        Card(title = "Nie masz jeszcze świateł") {
            Hint("Połącz taśmę LED albo przenieś światła z programu ELK LED na komputerze.")
            Button(onAddLights, Modifier.padding(top = 12.dp)) { Text("Dodaj światła") }
        }
        return
    }
    PowerCard(model)
    ColorsCard(model)
    WheelCard(model)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PowerCard(model: AppModel) = Card {
    val config = model.config
    Row(verticalAlignment = Alignment.CenterVertically) {
        val on = model.isOn
        Surface(
            onClick = { model.setPower(!on) },
            shape = RoundedCornerShape(20.dp),
            color = if (on) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
            contentColor = if (on) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.size(68.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(Icons.Outlined.PowerSettingsNew, if (on) "Wyłącz światła" else "Włącz światła", Modifier.size(30.dp))
            }
        }
        Spacer(Modifier.width(16.dp))
        Column(Modifier.weight(1f)) {
            LabeledSlider("Jasność", "${config.brightness}%", config.brightness.toFloat(), 1f..100f) {
                val percent = it.roundToInt()
                if (percent != config.brightness) model.setBrightness(percent)
            }
        }
    }
    val selected = config.selected
    if (config.lights.size > 1) {
        FlowRow(
            Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Chip("Wszystkie", selected.size == config.lights.size) { model.selectAll() }
            for (group in config.groups) {
                val members = config.membersOf(group)
                Chip(group.name, members.isNotEmpty() && members == selected) { model.selectGroup(group) }
            }
        }
    }
    FlowRow(
        Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for ((id, name) in config.lights) Chip(name, id in selected, lightColor(model, id)) { model.toggleLight(id) }
    }
}

fun lightColor(model: AppModel, id: String): Color = if (id == STRIP) {
    when (model.stripState) {
        StripState.CONNECTED -> Online
        StripState.CONNECTING, StripState.RETRYING -> Waiting
        else -> Offline
    }
} else {
    if (model.bulbStates[id]?.online == true) Online else Offline
}

@Composable
private fun Chip(text: String, selected: Boolean, dot: Color? = null, onClick: () -> Unit) = Surface(
    selected = selected, onClick = onClick, shape = CircleShape,
    color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
    contentColor = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
) {
    Row(Modifier.heightIn(min = 40.dp).padding(horizontal = 16.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        if (dot != null) Dot(dot)
        Text(text, Modifier.widthIn(max = 220.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun ColorsCard(model: AppModel) = Card(title = "Kolory") {
    val config = model.config
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (row in PALETTE.chunked(3)) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((name, rgb) in row) Tile(name, rgb, config.white == null && config.color == rgb, Modifier.weight(1f)) { model.setColor(rgb) }
        }
        Text("Biel", Modifier.padding(top = 8.dp), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((name, kelvin) in WHITES) Tile(name, Rgb.kelvin(kelvin), config.white == kelvin, Modifier.weight(1f)) { model.setWhite(kelvin) }
        }
        Column {
            LabeledSlider(
                "Odcień bieli", "${config.kelvin} K", config.kelvin.toFloat(), KELVIN_MIN.toFloat()..KELVIN_MAX.toFloat(), Rgb.kelvin(config.kelvin).toColor(),
            ) {
                val kelvin = (it / 100).roundToInt() * 100
                if (kelvin != config.kelvin) model.setWhite(kelvin)
            }
        }
    }
}

@Composable
private fun Tile(name: String, rgb: Rgb, selected: Boolean, modifier: Modifier, onClick: () -> Unit) = Surface(
    selected = selected, onClick = onClick, modifier = modifier.height(48.dp), shape = RoundedCornerShape(14.dp), color = rgb.toColor(),
    border = if (selected) BorderStroke(3.dp, MaterialTheme.colorScheme.onSurface) else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
) {
    Box(contentAlignment = Alignment.Center) {
        // nazwa sama się zmniejsza, gdy w telefonie ustawiono duży tekst
        BasicText(
            name, Modifier.padding(horizontal = 4.dp), maxLines = 1, autoSize = TextAutoSize.StepBased(6.sp, 13.sp, 0.5.sp),
            style = LocalTextStyle.current.copy(color = if (rgb.isBright) Color(0xFF161616) else Color.White, fontWeight = FontWeight.SemiBold),
        )
    }
}

@OptIn(ExperimentalLayoutApi::class, ExperimentalFoundationApi::class)
@Composable
private fun WheelCard(model: AppModel) = Card(title = "Własny kolor") {
    val config = model.config
    val shown = config.white?.let(Rgb::kelvin) ?: config.color
    Box(Modifier.fillMaxWidth().padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
        ColorWheel(shown, Modifier.widthIn(max = 280.dp).fillMaxWidth()) { model.setColor(it) }
    }
    Row(Modifier.padding(top = 8.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        Box(Modifier.size(40.dp).background(shown.toColor(), RoundedCornerShape(12.dp)))
        Text(shown.hex, Modifier.weight(1f))
        FilledTonalButton(model::addFavorite) {
            Icon(Icons.Outlined.StarBorder, null, Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
            Text("Zapisz")
        }
    }
    if (config.favorites.isNotEmpty()) {
        Text("Ulubione", Modifier.padding(top = 16.dp), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        Hint("Przytrzymaj kolor, aby go usunąć.", Modifier.padding(bottom = 8.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            for (rgb in config.favorites) {
                val chosen = config.white == null && config.color == rgb
                Box(
                    Modifier.size(48.dp).clip(RoundedCornerShape(12.dp)).background(rgb.toColor())
                        .then(if (chosen) Modifier.border(3.dp, MaterialTheme.colorScheme.onSurface, RoundedCornerShape(12.dp)) else Modifier)
                        .combinedClickable(onLongClickLabel = "Usuń", onLongClick = { model.removeFavorite(rgb) }) { model.setColor(rgb) }
                        .semantics {
                            contentDescription = "Ulubiony ${rgb.hex}"
                            role = Role.Button
                            this.selected = chosen
                        },
                )
            }
        }
    }
}
