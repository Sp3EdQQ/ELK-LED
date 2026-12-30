package io.github.sp3edqq.elkled.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import io.github.sp3edqq.elkled.core.Rgb
import kotlin.math.PI
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.min
import kotlin.math.sin

fun Rgb.toColor() = Color(argb)

@Composable
fun Card(modifier: Modifier = Modifier, title: String? = null, content: @Composable ColumnScope.() -> Unit) {
    Surface(modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.padding(16.dp)) {
            if (title != null) {
                Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(bottom = 8.dp))
            }
            content()
        }
    }
}

@Composable
fun Hint(text: String, modifier: Modifier = Modifier) =
    Text(text, modifier, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)

@Composable
fun Dot(color: Color) = Box(Modifier.size(8.dp).background(color, CircleShape))

@Composable
fun LabeledSlider(label: String, text: String, value: Float, range: ClosedFloatingPointRange<Float>, thumb: Color? = null, onChange: (Float) -> Unit) {
    Row(Modifier.fillMaxWidth()) {
        Text(label, Modifier.weight(1f))
        Text(text, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    Slider(
        value, onChange, valueRange = range,
        modifier = Modifier.semantics { contentDescription = label },
        colors = SliderDefaults.colors(
            thumbColor = thumb ?: MaterialTheme.colorScheme.primary,
            inactiveTrackColor = MaterialTheme.colorScheme.surfaceVariant,
        ),
    )
}

/** Koło barw: kąt to odcień, odległość od środka to nasycenie. */
@Composable
fun ColorWheel(color: Rgb, modifier: Modifier = Modifier, onPick: (Rgb) -> Unit) {
    val pick by rememberUpdatedState(onPick)
    Canvas(
        modifier.aspectRatio(1f).semantics { contentDescription = "Koło barw" }.pointerInput(Unit) {
            fun choose(p: Offset) {
                val radius = min(size.width, size.height) / 2f
                val dx = p.x - size.width / 2f
                val dy = p.y - size.height / 2f
                val hue = atan2(-dy, dx) / (2 * PI)
                pick(Rgb.hsv(hue, (hypot(dx, dy) / radius).coerceAtMost(1f).toDouble()))
            }
            awaitEachGesture {
                val down = awaitFirstDown()
                val radius = min(size.width, size.height) / 2f
                if (hypot(down.position.x - size.width / 2f, down.position.y - size.height / 2f) > radius) return@awaitEachGesture
                down.consume()
                choose(down.position)
                while (true) {
                    val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                    if (!change.pressed) break
                    if (change.position != change.previousPosition) choose(change.position)
                    change.consume() // ekran nie przewija się pod palcem
                }
            }
        },
    ) {
        val radius = size.minDimension / 2
        // sweepGradient biegnie zgodnie z zegarem, a odcień przeciwnie, stąd odwrócona kolejność
        drawCircle(Brush.sweepGradient((0..12).map { Rgb.hsv(1 - it / 12.0, 1.0).toColor() }, center), radius)
        drawCircle(Brush.radialGradient(listOf(Color.White, Color.White.copy(alpha = 0f)), center, radius), radius)
        val (h, s, _) = color.toHsv()
        val a = h * 2 * PI
        val at = center + Offset((cos(a) * s * radius).toFloat(), (-sin(a) * s * radius).toFloat())
        drawCircle(Rgb.hsv(h, s).toColor(), 12.dp.toPx(), at)
        drawCircle(Color.Black, 14.dp.toPx(), at, style = Stroke(1.dp.toPx()))
        drawCircle(Color.White, 12.dp.toPx(), at, style = Stroke(3.dp.toPx()))
    }
}
