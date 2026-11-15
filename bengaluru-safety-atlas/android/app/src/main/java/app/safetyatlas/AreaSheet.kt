package app.safetyatlas

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp

@Composable
fun AreaSheet(state: Load<AreaDetail>, layer: String) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 32.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(14.dp)) {
        when (state) {
            is Load.Loading -> CircularProgressIndicator()
            is Load.Failed -> Text("Couldn't load this area. ${state.message}")
            is Load.Ready -> {
                val d = state.value
                Text(d.name, style = MaterialTheme.typography.headlineSmall)
                Text(listOfNotNull(d.wardNo?.let { "Ward $it" }, d.population?.let { "Population ${"%,d".format(it)}" }).joinToString("  ·  "),
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                listOf("overall" to "Overall", "women" to "Women's safety", "crime" to "General crime", "road" to "Road safety").forEach { (id, title) ->
                    d.layers[id]?.let { LayerBlock(title, it, id == layer) }
                }
                val years = d.history.keys.sortedBy { it.toInt() }
                if (years.size > 1) {
                    HorizontalDivider()
                    Text("Change over time (${layer})", style = MaterialTheme.typography.titleMedium)
                    Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                        years.forEach { y ->
                            val z = d.history[y]?.get(layer)?.zone ?: "grey"
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Box(Modifier.size(14.dp).clip(CircleShape).background(Zone.color(z)))
                                Text(y, style = MaterialTheme.typography.labelSmall)
                            }
                        }
                    }
                    Text("Each year uses only data published up to that year. Changes show rank among areas, not incident totals.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (d.infrastructure.isNotEmpty()) {
                    HorizontalDivider()
                    Text("Infrastructure", style = MaterialTheme.typography.titleMedium)
                    d.infrastructure.forEach { (k, v) -> Row { Text(k.replace('_', ' ').replaceFirstChar { it.uppercase() }, Modifier.weight(1f)); Text("$v") } }
                    Text("Missing public records are not evidence that infrastructure is absent.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Text("Based on registered reports at the resolution shown, not convictions. See Sources for methodology and limits.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun LayerBlock(title: String, l: LayerDetail, emphasised: Boolean) {
    Surface(shape = MaterialTheme.shapes.medium, color = if (emphasised) MaterialTheme.colorScheme.surfaceVariant else MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outline)) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.size(12.dp).clip(CircleShape).background(Zone.color(l.zone)))
                Text(title, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Text(Zone.label(l.zone), style = MaterialTheme.typography.titleSmall)
            }
            Text(l.explanation, style = MaterialTheme.typography.bodyMedium)
            if (l.zone != "grey") {
                val bits = listOfNotNull("Confidence ${l.confidence}", "coverage ${(l.coverage * 100).toInt()}%",
                    l.stability?.let { "stable in ${(it * 100).toInt()}% of scenarios" }, l.latestData?.let { "data to $it" })
                Text(bits.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                l.indicators.forEach { i -> Row { Text(i.label.replace('_', ' '), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall); Text(i.value?.let { "%.1f".format(it) } ?: "–", style = MaterialTheme.typography.bodySmall) } }
            }
        }
    }
}
