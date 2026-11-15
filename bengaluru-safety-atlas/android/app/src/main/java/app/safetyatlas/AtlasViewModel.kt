package app.safetyatlas

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

data class Overlays(val boundariesOnly: Boolean = false, val stations: Boolean = false, val hotspots: Boolean = false, val infra: Set<String> = emptySet())

sealed interface Load<out T> {
    data object Loading : Load<Nothing>
    data class Ready<T>(val value: T) : Load<T>
    data class Failed(val message: String) : Load<Nothing>
}

class AtlasViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = Repository(app)
    val layers = listOf("overall" to "Overall", "women" to "Women", "crime" to "Crime", "road" to "Road")

    private val _layer = MutableStateFlow("overall"); val layer: StateFlow<String> = _layer
    private val _year = MutableStateFlow<Int?>(null); val year: StateFlow<Int?> = _year
    private val _areas = MutableStateFlow<Load<Pair<Meta, List<AreaShape>>>>(Load.Loading); val areas: StateFlow<Load<Pair<Meta, List<AreaShape>>>> = _areas
    private val _detail = MutableStateFlow<Load<AreaDetail>?>(null); val detail: StateFlow<Load<AreaDetail>?> = _detail
    private val _sources = MutableStateFlow<Load<List<Source>>>(Load.Loading); val sources: StateFlow<Load<List<Source>>> = _sources

    private val _overlays = MutableStateFlow(Overlays()); val overlays: StateFlow<Overlays> = _overlays
    private val _stations = MutableStateFlow<List<List<Pair<Double, Double>>>>(emptyList()); val stations: StateFlow<List<List<Pair<Double, Double>>>> = _stations
    private val _hotspots = MutableStateFlow<List<Hotspot>>(emptyList()); val hotspots: StateFlow<List<Hotspot>> = _hotspots
    private val _infra = MutableStateFlow<List<InfraPoint>>(emptyList()); val infra: StateFlow<List<InfraPoint>> = _infra
    private val _offline = MutableStateFlow(false); val offline: StateFlow<Boolean> = _offline
    private val _compare = MutableStateFlow<Load<CompareResponse>?>(null); val compare: StateFlow<Load<CompareResponse>?> = _compare
    private var infraJob: kotlinx.coroutines.Job? = null

    init { loadAreas(); loadSources() }

    fun updateOverlays(f: Overlays.() -> Overlays) {
        _overlays.value = _overlays.value.f()
        if (_overlays.value.infra.isEmpty()) { infraJob?.cancel(); _infra.value = emptyList() }
    }
    fun compare(start: Int, end: Int) = viewModelScope.launch {
        _compare.value = Load.Loading
        _compare.value = runCatching { repo.compare(_layer.value, start, end) }.fold({ Load.Ready(it) }, { Load.Failed(it.message ?: "Could not compare") })
    }
    fun loadStations() = viewModelScope.launch { runCatching { repo.stations() }.onSuccess { _stations.value = it } }
    fun loadHotspots() = viewModelScope.launch { runCatching { repo.hotspots(_year.value) }.onSuccess { _hotspots.value = it } }
    /** Called when the map stops moving at a close zoom; replaces the points for the visible box. */
    fun loadInfra(north: Double, south: Double, east: Double, west: Double) {
        val kinds = _overlays.value.infra
        if (kinds.isEmpty()) return
        infraJob?.cancel()
        infraJob = viewModelScope.launch { runCatching { repo.infra(kinds, north, south, east, west) }.onSuccess { _infra.value = it } }
    }

    fun setLayer(l: String) { _layer.value = l; loadAreas() }
    fun setYear(y: Int?) { _year.value = y; loadAreas() }
    fun loadAreas() = viewModelScope.launch {
        _areas.value = Load.Loading
        _areas.value = runCatching { repo.areas(_layer.value, _year.value) }.fold({ Load.Ready(it) }, { Load.Failed(it.message ?: "Could not load areas") })
        _offline.value = repo.fromCache
        if (_overlays.value.hotspots) loadHotspots()
    }
    fun loadSources() = viewModelScope.launch {
        _sources.value = runCatching { repo.sources() }.fold({ Load.Ready(it) }, { Load.Failed(it.message ?: "Could not load sources") })
    }
    fun select(id: String) = viewModelScope.launch {
        _detail.value = Load.Loading
        _detail.value = runCatching { repo.detail(id) }.fold({ Load.Ready(it) }, { Load.Failed(it.message ?: "Could not load area") })
    }
    fun clearSelection() { _detail.value = null }
}
