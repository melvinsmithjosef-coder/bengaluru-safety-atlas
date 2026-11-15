package app.safetyatlas

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.google.android.gms.maps.model.Dash
import com.google.android.gms.maps.model.Gap
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.Circle
import com.google.maps.android.compose.GoogleMapComposable
import com.google.maps.android.compose.Polygon
import kotlin.math.sqrt

val InfraKinds = listOf(
    "hospital" to "Hospitals", "police" to "Police stations", "bus_stop" to "Bus stops",
    "metro" to "Metro stations", "park" to "Parks", "street_lamp" to "Street lamps", "cctv" to "CCTV",
)

private fun infraColor(k: String) = when (k) {
    "hospital" -> Color(0xFF2F6F8F); "police" -> Color(0xFF2F4B6E); "bus_stop" -> Color(0xFF6B7280)
    "metro" -> Color(0xFF7A4E9C); "park" -> Color(0xFF3F7F7A); "street_lamp" -> Color(0xFFB08A2E); else -> Color(0xFF444B55)
}

/** Everything drawn on top of the zone polygons. Zone polygons keep zIndex 0. */
@Composable
@GoogleMapComposable
fun OverlayLayers(vm: AtlasViewModel) {
    val ov by vm.overlays.collectAsState()
    val stations by vm.stations.collectAsState()
    val hotspots by vm.hotspots.collectAsState()
    val infra by vm.infra.collectAsState()
    val layer by vm.layer.collectAsState()

    if (ov.stations) stations.forEach { ring ->
        Polygon(points = ring.map { LatLng(it.first, it.second) }, fillColor = Color.Transparent, strokeColor = Color.White,
            strokeWidth = 3f, strokePattern = listOf(Dash(24f), Gap(14f)), zIndex = 1f)
    }
    if (ov.hotspots && (layer == "road" || layer == "overall")) hotspots.forEach { h ->
        Circle(center = LatLng(h.lat, h.lng), radius = 50.0 + 35.0 * sqrt(h.weight), fillColor = Zone.red.copy(alpha = 0.25f),
            strokeColor = Zone.red, strokeWidth = 2f, zIndex = 2f)
    }
    infra.forEach { p ->
        Circle(center = LatLng(p.lat, p.lng), radius = 18.0, fillColor = infraColor(p.k), strokeColor = Color.White, strokeWidth = 1f, zIndex = 3f)
    }
}

@Composable
fun OverlaySheet(vm: AtlasViewModel) {
    val ov by vm.overlays.collectAsState()
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 32.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("Overlays", style = MaterialTheme.typography.titleLarge)
        ToggleRow("Ward outlines only", ov.boundariesOnly) { vm.updateOverlays { copy(boundariesOnly = it) } }
        ToggleRow("Police station boundaries", ov.stations) { vm.updateOverlays { copy(stations = it) }; if (it) vm.loadStations() }
        ToggleRow("Road accident hotspots", ov.hotspots) { vm.updateOverlays { copy(hotspots = it) }; if (it) vm.loadHotspots() }
        Text("Hotspots show where accidents were recorded in the source data, not who was at fault.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        HorizontalDivider(Modifier.padding(vertical = 8.dp))
        Text("Infrastructure (zoom in to see points)", style = MaterialTheme.typography.titleSmall)
        InfraKinds.forEach { (k, label) ->
            ToggleRow(label, k in ov.infra) { on -> vm.updateOverlays { copy(infra = if (on) infra + k else infra - k) } }
        }
        Text("From OpenStreetMap volunteers. A missing point is not proof that something doesn't exist, especially street lamps, CCTV and metro stations.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun ToggleRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
