package app.safetyatlas

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp

/** Compare two reporting years for the selected layer: biggest changes in rank among areas. */
@Composable
fun CompareSection(vm: AtlasViewModel, periods: List<Int>) {
    var start by remember(periods) { mutableIntStateOf(periods.first()) }
    var end by remember(periods) { mutableIntStateOf(periods.last()) }
    val result by vm.compare.collectAsState()
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Compare years", style = MaterialTheme.typography.titleSmall)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("From", style = MaterialTheme.typography.labelMedium)
            periods.forEach { y -> FilterChip(selected = start == y, onClick = { start = y }, label = { Text("$y") }) }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("To     ", style = MaterialTheme.typography.labelMedium)
            periods.forEach { y -> FilterChip(selected = end == y, onClick = { end = y }, label = { Text("$y") }) }
        }
        FilledTonalButton(onClick = { vm.compare(start, end) }, enabled = start != end) { Text("Compare") }
        when (val r = result) {
            null -> {}
            is Load.Loading -> CircularProgressIndicator()
            is Load.Failed -> Text("Couldn't compare. ${r.message}")
            is Load.Ready -> {
                if (r.value.changes.isEmpty()) Text("No area has a classification in both years.", style = MaterialTheme.typography.bodyMedium)
                r.value.changes.take(6).forEach { c ->
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(c.name, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                        Box(Modifier.size(10.dp).clip(CircleShape).background(Zone.color(c.fromZone)))
                        Text("→", style = MaterialTheme.typography.bodyMedium)
                        Box(Modifier.size(10.dp).clip(CircleShape).background(Zone.color(c.toZone)))
                        Text("%+.0f".format(c.scoreChange), Modifier.width(40.dp), style = MaterialTheme.typography.bodyMedium)
                    }
                }
                Text(r.value.note, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
