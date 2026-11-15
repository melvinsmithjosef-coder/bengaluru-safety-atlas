package app.safetyatlas

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp

@Composable
fun AnalyticsScreen(vm: AtlasViewModel, modifier: Modifier = Modifier) {
    val layer by vm.layer.collectAsState()
    val areas by vm.areas.collectAsState()
    Column(modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Analytics", style = MaterialTheme.typography.headlineSmall)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            vm.layers.forEach { (id, label) -> FilterChip(selected = layer == id, onClick = { vm.setLayer(id) }, label = { Text(label) }) }
        }
        when (val a = areas) {
            is Load.Loading -> CircularProgressIndicator()
            is Load.Failed -> Text("Couldn't load data. ${a.message}")
            is Load.Ready -> {
                val shapes = a.value.second.map { it.props }
                val total = shapes.size.coerceAtLeast(1)
                Text("Coverage: ${shapes.count { it.zone != "grey" }} of ${shapes.size} areas have enough data to classify." +
                    (a.value.first.latestDataDate?.let { " Latest data: $it." } ?: ""), style = MaterialTheme.typography.bodyMedium)
                listOf("red", "yellow", "green", "grey").forEach { z ->
                    val n = shapes.count { it.zone == z }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(Zone.label(z), Modifier.width(72.dp), style = MaterialTheme.typography.bodyMedium)
                        Box(Modifier.weight(1f).height(10.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceVariant)) {
                            Box(Modifier.fillMaxWidth(n / total.toFloat()).fillMaxHeight().background(Zone.color(z)))
                        }
                        Text("$n", Modifier.width(28.dp))
                    }
                }
                a.value.first.periods.takeIf { it.size > 1 }?.let { CompareSection(vm, it) }
                HorizontalDivider()
                Text("Areas by relative score", style = MaterialTheme.typography.titleSmall)
                LazyColumn {
                    items(shapes.filter { it.score != null }.sortedByDescending { it.score }) { p ->
                        ListItem(
                            headlineContent = { Text(p.name) },
                            supportingContent = { Text("Confidence ${p.confidence}") },
                            leadingContent = { Box(Modifier.size(12.dp).clip(CircleShape).background(Zone.color(p.zone))) },
                            trailingContent = { Text("%.0f".format(p.score)) },
                        )
                    }
                }
                Text("Score is a percentile rank among areas with data, not a probability of harm.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun SourcesScreen(vm: AtlasViewModel, modifier: Modifier = Modifier) {
    val sources by vm.sources.collectAsState()
    val areas by vm.areas.collectAsState()
    val ctx = LocalContext.current
    LazyColumn(modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text("Data sources", style = MaterialTheme.typography.headlineSmall) }
        when (val s = sources) {
            is Load.Loading -> item { CircularProgressIndicator() }
            is Load.Failed -> item { Text("Couldn't load sources. ${s.message}") }
            is Load.Ready -> items(s.value) { src ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(src.name, style = MaterialTheme.typography.titleSmall)
                        Text("${src.publisher} · resolution: ${src.resolution} · published ${src.published}", style = MaterialTheme.typography.bodySmall)
                        if (src.licence.isNotBlank()) Text("Licence: ${src.licence}", style = MaterialTheme.typography.bodySmall)
                        if (src.url.isNotBlank()) TextButton(onClick = { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(src.url))) }) { Text("Open source") }
                    }
                }
            }
        }
        item { HorizontalDivider() }
        item { Text("How areas are classified", style = MaterialTheme.typography.titleMedium) }
        item { Text("Registered incident counts are divided by population, shrunk toward the city rate so small areas don't swing wildly, then ranked. Top quarter is red, bottom third is green only when data confidence is not low, the rest is yellow. Areas without enough data at ward or police-station level are shown as unknown, never as safe.", style = MaterialTheme.typography.bodyMedium) }
        item { Text("Known limits", style = MaterialTheme.typography.titleMedium) }
        (areas as? Load.Ready)?.value?.first?.limitations?.let { ls -> items(ls) { Text("• $it", style = MaterialTheme.typography.bodyMedium) } }
    }
}

@Composable
fun SettingsScreen(modifier: Modifier = Modifier) {
    Column(modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Settings", style = MaterialTheme.typography.headlineSmall)
        Text("Version ${"0.1.0"}", style = MaterialTheme.typography.bodyMedium)
        Text("Server: ${BuildConfig.API_BASE_URL}", style = MaterialTheme.typography.bodyMedium)
        Text("Permissions", style = MaterialTheme.typography.titleSmall)
        Text("Internet: to load map data. Location: optional, only to show your position on the map; it is not sent to the server and not stored.", style = MaterialTheme.typography.bodyMedium)
        Text("The app collects no account or personal data.", style = MaterialTheme.typography.bodyMedium)
    }
}
