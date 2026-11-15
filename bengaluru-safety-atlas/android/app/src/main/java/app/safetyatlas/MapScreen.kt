package app.safetyatlas

import android.Manifest
import android.annotation.SuppressLint
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationServices
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.CameraPosition
import kotlinx.coroutines.launch
import com.google.android.gms.maps.model.Dash
import com.google.android.gms.maps.model.Dot
import com.google.android.gms.maps.model.Gap
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.*

private val BENGALURU = LatLng(12.9716, 77.5946)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MapScreen(vm: AtlasViewModel, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    val layer by vm.layer.collectAsState()
    val year by vm.year.collectAsState()
    val overlays by vm.overlays.collectAsState()
    val offline by vm.offline.collectAsState()
    var showOverlays by remember { mutableStateOf(false) }
    var wantMe by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val areas by vm.areas.collectAsState()
    val detail by vm.detail.collectAsState()
    var satellite by remember { mutableStateOf(true) }
    var opacity by remember { mutableFloatStateOf(0.45f) }
    var query by remember { mutableStateOf("") }
    var hasLoc by remember { mutableStateOf(ContextCompat.checkSelfPermission(ctx, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) }
    val askLoc = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { hasLoc = it }
    val camera = rememberCameraPositionState { position = CameraPosition.fromLatLngZoom(BENGALURU, 11f) }
    LaunchedEffect(hasLoc, wantMe) {
        if (hasLoc && wantMe) {
            wantMe = false
            @SuppressLint("MissingPermission")
            fun go() = LocationServices.getFusedLocationProviderClient(ctx).lastLocation.addOnSuccessListener { l ->
                if (l != null) scope.launch { camera.animate(CameraUpdateFactory.newLatLngZoom(LatLng(l.latitude, l.longitude), 15f)) }
            }
            go()
        }
    }
    LaunchedEffect(camera.isMoving, overlays.infra) {
        if (!camera.isMoving && camera.position.zoom >= 14f && overlays.infra.isNotEmpty()) {
            camera.projection?.visibleRegion?.latLngBounds?.let { b -> vm.loadInfra(b.northeast.latitude, b.southwest.latitude, b.northeast.longitude, b.southwest.longitude) }
        }
    }

    Box(modifier.fillMaxSize()) {
        GoogleMap(
            modifier = Modifier.fillMaxSize(),
            cameraPositionState = camera,
            properties = MapProperties(mapType = if (satellite) MapType.HYBRID else MapType.NORMAL, isMyLocationEnabled = hasLoc),
            uiSettings = MapUiSettings(zoomControlsEnabled = false, myLocationButtonEnabled = false, mapToolbarEnabled = false),
        ) {
            OverlayLayers(vm)
            (areas as? Load.Ready)?.value?.second?.forEach { a ->
                val c = Zone.color(a.props.zone)
                val unknown = a.props.zone == "grey"
                a.rings.forEach { ring ->
                    Polygon(
                        points = ring.map { LatLng(it.first, it.second) },
                        fillColor = if (overlays.boundariesOnly) Color.Transparent else c.copy(alpha = if (unknown) opacity * 0.5f else opacity),
                        strokeColor = c,
                        // Outline style differs by zone so the map doesn't rely on colour alone.
                        strokeWidth = when (a.props.zone) { "red" -> 7f; "yellow" -> 4f; else -> 3f },
                        strokePattern = when (a.props.zone) { "grey" -> listOf(Dash(16f), Gap(10f)); "yellow" -> listOf(Dot(), Gap(8f)); else -> null },
                        clickable = true, onClick = { vm.select(a.props.areaId) },
                    )
                }
            }
        }

        Column(Modifier.align(Alignment.TopCenter).padding(12.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val shapes = (areas as? Load.Ready)?.value?.second.orEmpty()
            val matches = if (query.length >= 2) shapes.filter { it.props.name.contains(query, true) || it.props.wardNo?.toString() == query }.take(5) else emptyList()
            OutlinedTextField(
                value = query, onValueChange = { query = it }, singleLine = true,
                placeholder = { Text("Search area or ward number") },
                modifier = Modifier.fillMaxWidth(),
                colors = OutlinedTextFieldDefaults.colors(focusedContainerColor = MaterialTheme.colorScheme.surface, unfocusedContainerColor = MaterialTheme.colorScheme.surface),
            )
            if (matches.isNotEmpty()) Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp) {
                Column { matches.forEach { m ->
                    ListItem(headlineContent = { Text(m.props.name) }, supportingContent = { m.props.wardNo?.let { Text("Ward $it") } },
                        modifier = Modifier.clickableRow {
                            val r = m.rings.firstOrNull()?.firstOrNull()
                            if (r != null) camera.move(CameraUpdateFactory.newLatLngZoom(LatLng(r.first, r.second), 14f))
                            vm.select(m.props.areaId); query = ""
                        })
                } }
            }
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(vm.layers) { (id, label) ->
                    FilterChip(selected = layer == id, onClick = { vm.setLayer(id) }, label = { Text(label) },
                        colors = FilterChipDefaults.filterChipColors(containerColor = MaterialTheme.colorScheme.surface))
                }
            }
            (areas as? Load.Ready)?.value?.first?.takeIf { it.periods.size > 1 }?.let { meta ->
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(meta.periods) { y ->
                        FilterChip(selected = (year ?: meta.periods.last()) == y, onClick = { vm.setYear(if (y == meta.periods.last()) null else y) },
                            label = { Text(y.toString()) }, colors = FilterChipDefaults.filterChipColors(containerColor = MaterialTheme.colorScheme.surface))
                    }
                }
            }
            if (offline) Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.small) {
                Text("Can't reach the server. Showing the last saved data.", Modifier.padding(8.dp), style = MaterialTheme.typography.bodySmall)
            }
            if (overlays.infra.isNotEmpty() && camera.position.zoom < 14f) Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.small) {
                Text("Zoom in to see infrastructure points.", Modifier.padding(8.dp), style = MaterialTheme.typography.bodySmall)
            }
            (areas as? Load.Ready)?.value?.first?.let { meta ->
                if (meta.synthetic) Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.small) {
                    Text("Demo data only. These are not real incident figures.", Modifier.padding(8.dp), style = MaterialTheme.typography.bodySmall)
                }
            }
        }

        Column(Modifier.align(Alignment.BottomCenter).padding(12.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Bottom) {
                Legend()
                Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    SmallButton("Overlays") { showOverlays = true }
                    SmallButton(if (satellite) "Standard map" else "Satellite") { satellite = !satellite }
                    SmallButton("My location") {
                        wantMe = true
                        if (!hasLoc) askLoc.launch(Manifest.permission.ACCESS_FINE_LOCATION)
                    }
                }
            }
            Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp) {
                Row(Modifier.padding(horizontal = 12.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("Overlay", style = MaterialTheme.typography.labelMedium)
                    Slider(value = opacity, onValueChange = { opacity = it }, valueRange = 0.1f..0.8f, modifier = Modifier.weight(1f).padding(start = 12.dp))
                }
            }
        }

        when (val a = areas) {
            is Load.Loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
            is Load.Failed -> Surface(Modifier.align(Alignment.Center).padding(24.dp), shape = MaterialTheme.shapes.medium, tonalElevation = 3.dp) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Couldn't load the map data.", style = MaterialTheme.typography.titleSmall)
                    Text(a.message, style = MaterialTheme.typography.bodySmall)
                    Button(onClick = { vm.loadAreas() }) { Text("Try again") }
                }
            }
            else -> {}
        }
    }

    if (showOverlays) ModalBottomSheet(onDismissRequest = { showOverlays = false }, containerColor = MaterialTheme.colorScheme.surface) { OverlaySheet(vm) }

    detail?.let { d ->
        ModalBottomSheet(onDismissRequest = { vm.clearSelection() }, containerColor = MaterialTheme.colorScheme.surface) {
            AreaSheet(d, layer)
        }
    }
}

@Composable private fun SmallButton(text: String, onClick: () -> Unit) =
    FilledTonalButton(onClick = onClick, contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)) { Text(text, style = MaterialTheme.typography.labelMedium) }

@Composable private fun Legend() {
    Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp) {
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            listOf("red", "yellow", "green", "grey").forEach { z ->
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(Zone.color(z)))
                    Text(Zone.label(z), style = MaterialTheme.typography.labelMedium)
                }
            }
        }
    }
}

private fun Modifier.clickableRow(onClick: () -> Unit) = this.then(Modifier.clickable(onClick = onClick))
